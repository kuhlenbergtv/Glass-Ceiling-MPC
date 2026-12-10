//! Glass Ceiling — AC3 Technologies mastering limiter for MPC.
//! Original DSP throughout (see STUDY.md in the build record): one
//! broadband gain path, all frequency work in the detectors, so no
//! crossover and no tonal change when nothing is reducing.
//!
//! Architecture, fixed latency in every mode:
//!   input -> GAIN -> main lookahead stage (peak suppression +
//!   transient release + adaptive release + Bass Guard rider, all
//!   as gain-reduction envelopes in dB, combined with max()) ->
//!   optional 4x polyphase oversampled gain application (the off
//!   path is delayed by exactly the FIR delay) -> final lookahead
//!   catcher (sample peak, or true peak when TRUE PEAK is on) ->
//!   ceiling safety clamp -> out.
//!
//! The suppression envelope is a true lookahead law: the applied
//! gain reduction at sample t is the max over future required
//! reductions d[t+k] of d[t+k] * raised_cosine(k / W), with the
//! k=0 term always at full depth, so the required reduction is
//! met exactly at the peak whatever the smoothing. Releases are
//! exponential decays of the dB envelope held with max(), so no
//! stage can ever under-reduce a peak it has seen. The final
//! catcher re-proves the ceiling after oversampling ringing.
//!
//! Latency: 6.8 ms fixed (300 samples at 44.1 kHz, 326 at 48 kHz),
//! raised once from the study's 5.33 ms so 5 ms smoothing, the
//! oversampling FIRs and the final catcher all fit inside one
//! constant budget. Reported through "latency_samples".
//!
//! Contract: 44,100 Hz default (wrapper forwards the host rate as
//! "sample_rate"), interleaved int16 stereo at the FFI, string-key
//! params, options as index strings, merged `key=value;` state.
//! Readouts (meters + 48 scope columns) are read-only, never in
//! state, pushed to the host through display_rev. No allocation
//! in process() after construction (the integrated-LUFS block
//! store is preallocated and capped).

mod presets_gen;
use presets_gen::PRESETS;
use std::ffi::{CStr, CString};
use std::os::raw::{c_char, c_int, c_void};

pub const DET_LAG: i64 = 16; // true-peak FIR centring, samples
pub const CATCH: i64 = 36; // final catcher lookahead
pub const OS_DELAY: i64 = 16; // 4x FIR up+down delay, host samples
const RING: i64 = 8192;
const MASK: i64 = RING - 1;
const INT_BLOCKS_MAX: usize = 36_000; // 100 ms blocks = 1 hour

fn db2lin(db: f32) -> f32 {
    (db * (std::f32::consts::LN_10 / 20.0)).exp()
}
fn lin2db(x: f32) -> f32 {
    if x > 1e-9 {
        20.0 * x.log10()
    } else {
        -180.0
    }
}
fn one_pole_k(freq: f32, sr: f32) -> f32 {
    1.0 - (-std::f32::consts::TAU * freq / sr).exp()
}
fn tau_k(ms: f32, sr: f32) -> f32 {
    1.0 - (-1.0 / (ms * 0.001 * sr).max(1.0)).exp()
}
fn idle_db(v: f32) -> String {
    if v <= -59.95 { "--".to_string() } else { format!("{v:.1}") }
}
fn fmt_f32(v: f32) -> String {
    // round-trips f32 exactly (family law)
    format!("{v:.9}")
}

/// Blackman windowed-sinc 4x prototype. The oversampler uses
/// 65 taps at cutoff 0.46 of the host rate (anti-alias, 8 host
/// samples of delay each way); the true-peak detector uses
/// 129 taps at 0.50 (ideal interpolation: a 65-tap/0.46 detector
/// under-read full-band noise true peaks by ~0.9 dB, measured).
fn prototype<const N: usize>(fc: f64) -> [f32; N] {
    let mut h = [0.0f64; N];
    for (j, v) in h.iter_mut().enumerate() {
        let n = (j as f64 - (N - 1) as f64 / 2.0) / 4.0;
        let sinc = if n.abs() < 1e-12 {
            2.0 * fc
        } else {
            (std::f64::consts::TAU * fc * n).sin() / (std::f64::consts::PI * n)
        };
        let t = j as f64 / (N - 1) as f64;
        let w = 0.42 - 0.5 * (std::f64::consts::TAU * t).cos()
            + 0.08 * (2.0 * std::f64::consts::TAU * t).cos();
        *v = sinc * w;
    }
    let sum: f64 = h.iter().sum();
    let mut out = [0.0f32; N];
    for (o, v) in out.iter_mut().zip(h) {
        *o = (v * 4.0 / sum) as f32;
    }
    out
}

#[derive(Clone, Copy, Default)]
struct Biquad {
    b0: f32, b1: f32, b2: f32, a1: f32, a2: f32, x1: f32, x2: f32, y1: f32, y2: f32,
}
impl Biquad {
    fn run(&mut self, x: f32) -> f32 {
        let y = self.b0 * x + self.b1 * self.x1 + self.b2 * self.x2
            - self.a1 * self.y1 - self.a2 * self.y2;
        self.x2 = self.x1; self.x1 = x; self.y2 = self.y1; self.y1 = y;
        if y.is_finite() { y } else { self.x1 = 0.0; self.x2 = 0.0; self.y1 = 0.0; self.y2 = 0.0; 0.0 }
    }
    /// BS.1770 stage 1: high shelf (f0 1681.974 Hz, G 3.9998 dB,
    /// Q 0.707175), the spec's bilinear form (an RBJ shelf reads
    /// ~0.25 dB low at 997 Hz, measured).
    fn k_shelf(sr: f32) -> Self {
        let (f0, g, q) = (1681.974450955533f32, 3.999843853973347f32, 0.7071752369554196f32);
        let k = (std::f32::consts::PI * f0 / sr).tan();
        let vh = 10f32.powf(g / 20.0);
        let vb = vh.powf(0.4996667741545416);
        let a0 = 1.0 + k / q + k * k;
        Biquad {
            b0: (vh + vb * k / q + k * k) / a0,
            b1: 2.0 * (k * k - vh) / a0,
            b2: (vh - vb * k / q + k * k) / a0,
            a1: 2.0 * (k * k - 1.0) / a0,
            a2: (1.0 - k / q + k * k) / a0,
            ..Default::default()
        }
    }
    /// BS.1770 stage 2: high pass (f0 38.135 Hz, Q 0.500327).
    fn k_hp(sr: f32) -> Self {
        let (f0, q) = (38.13547087602444f32, 0.5003270373238773f32);
        let w = std::f32::consts::TAU * f0 / sr;
        let (sw, cw) = (w.sin(), w.cos());
        let alpha = sw / (2.0 * q);
        let a0 = 1.0 + alpha;
        Biquad {
            b0: (1.0 + cw) / 2.0 / a0, b1: -(1.0 + cw) / a0,
            b2: (1.0 + cw) / 2.0 / a0, a1: -2.0 * cw / a0,
            a2: (1.0 - alpha) / a0, ..Default::default()
        }
    }
}

struct Ring(Vec<f32>, f32);
impl Ring {
    fn new() -> Self { Ring(vec![0.0; RING as usize], 0.0) }
    fn db() -> Self { Ring(vec![-180.0; RING as usize], -180.0) } // peak-dB rings: silence, not 0 dBFS
    #[inline(always)]
    fn get(&self, i: i64) -> f32 {
        if i < 0 { self.1 } else { self.0[(i & MASK) as usize] }
    }
    #[inline(always)]
    fn set(&mut self, i: i64, v: f32) {
        if i >= 0 { self.0[(i & MASK) as usize] = v; }
    }
}

#[derive(Default)]
struct Chan {
    // detector state
    bass_lp1: f32, bass_lp2: f32, split_lp: f32, lf_e: f32, hf_e: f32,
    // envelopes (dB of gain reduction)
    main_rel: f32, bass_rel: f32, slow: f32, duty: f32, catch_rel: f32,
    // distortion meter
    dist_lp: f32,
}

/// Coefficients and attack-shape tables, rebuilt only when a
/// parameter moves (per-sample exp()/divisions in the lookahead
/// loops measured 17% of a desk core at defaults, 48% worst case).
#[derive(Default)]
struct Coeffs {
    kb: f32, ks: f32, ke: f32, dec_tr: f32, dec_bass: f32, dec_catch: f32,
    k_duty: f32, k_slow: f32, k_smooth: f32, k_dist: f32, k_dist_hp: f32,
    main_tables: Vec<Vec<f32>>, bass_table: Vec<f32>, catch_table: Vec<f32>,
}

pub struct Engine {
    sr: f32,
    h: [f32; 65],
    tp_h: [f32; 129],
    cos_tab: [f32; 1025],
    cf: Coeffs, dirty: bool,
    // params
    preset: i32, gain: f32, ceiling: f32, method: i32, smoothing: f32,
    transient: f32, adaptive: f32, amount: f32, freq_adapt: i32,
    bass_guard: i32, true_peak: i32, gain_match: i32, delta: i32,
    bypass: i32, link: f32, bass_range: f32, bass_mode: i32,
    oversample: i32, lufs_mode: i32, scope: i32,
    // smoothed runtime
    gain_lin: f32, match_lin: f32, bypass_mix: f32, delta_mix: f32,
    n: i64, // input samples seen
    ch: [Chan; 2],
    // main-stage rings (absolute input index)
    xg: [Ring; 2], dry: [Ring; 2],
    pk_samp: [Ring; 2], pk_tp: [Ring; 2], pk_bass: [Ring; 2], lfdom: [Ring; 2],
    // oversampler stream (main-output index m = n - A, stored at m+OFF)
    os_x: [Ring; 2], os_g: [Ring; 2], os_z: [Ring; 2],
    os_gr: [Ring; 2], os_agr: [Ring; 2], os_bgr: [Ring; 2],
    // catcher stream
    c_x: [Ring; 2], c_samp: [Ring; 2], c_tp: [Ring; 2],
    c_gr: [Ring; 2], c_agr: [Ring; 2], c_bgr: [Ring; 2],
    wet_ring: [Ring; 2],
    // meters
    m_gr: f32, m_agr: f32, m_bgr: f32, hold_peak: f32, hold_tp: f32,
    dist_hf: f32, dist_out: f32,
    scope_cols: [f32; 48], scope_bucket: f32, scope_count: i64,
    k_in: [[Biquad; 2]; 2], k_out: [[Biquad; 2]; 2],
    blk_in: f64, blk_out: f64, blk_count: i64,
    blocks_in: [f64; 30], blocks_out: [f64; 30], n_blocks: usize,
    int_blocks: Vec<f64>,
    display_rev: u32, rev_count: i64, rev_sig: i64,
    /// test/diagnostic: worst |wet| before the safety clamp, and
    /// how often the clamp actually bit.
    pub pre_clamp_peak: f32, pub clamp_hits: u64,
}

// Stream indices for the OS/catcher stages are offset so early
// (pre-roll) samples still have non-negative ring indices.
const OFF: i64 = 4096;

impl Engine {
    pub fn new() -> Self {
        let mut cos_tab = [0.0f32; 1025];
        for (i, v) in cos_tab.iter_mut().enumerate() {
            *v = 0.5 * (1.0 + (std::f32::consts::PI * i as f32 / 1024.0).cos());
        }
        let sr = 44100.0;
        let mut e = Engine {
            sr, h: prototype(0.46), tp_h: prototype(0.50), cos_tab,
            cf: Coeffs::default(), dirty: true,
            preset: 0, gain: 4.0, ceiling: -1.0, method: 0, smoothing: 1.0,
            transient: 50.0, adaptive: 250.0, amount: 50.0, freq_adapt: 1,
            bass_guard: 1, true_peak: 1, gain_match: 0, delta: 0, bypass: 0,
            link: 75.0, bass_range: 120.0, bass_mode: 1, oversample: 1,
            lufs_mode: 1, scope: 1,
            gain_lin: db2lin(4.0), match_lin: 1.0, bypass_mix: 0.0, delta_mix: 0.0,
            n: 0, ch: [Chan::default(), Chan::default()],
            xg: [Ring::new(), Ring::new()], dry: [Ring::new(), Ring::new()],
            pk_samp: [Ring::db(), Ring::db()], pk_tp: [Ring::db(), Ring::db()],
            pk_bass: [Ring::db(), Ring::db()], lfdom: [Ring::new(), Ring::new()],
            os_x: [Ring::new(), Ring::new()], os_g: [Ring::new(), Ring::new()],
            os_z: [Ring::new(), Ring::new()], os_gr: [Ring::new(), Ring::new()],
            os_agr: [Ring::new(), Ring::new()], os_bgr: [Ring::new(), Ring::new()],
            c_x: [Ring::new(), Ring::new()], c_samp: [Ring::db(), Ring::db()],
            c_tp: [Ring::db(), Ring::db()], c_gr: [Ring::new(), Ring::new()],
            c_agr: [Ring::new(), Ring::new()], c_bgr: [Ring::new(), Ring::new()],
            wet_ring: [Ring::new(), Ring::new()],
            m_gr: 0.0, m_agr: 0.0, m_bgr: 0.0, hold_peak: -60.0, hold_tp: -60.0,
            dist_hf: 0.0, dist_out: 0.0,
            scope_cols: [0.0; 48], scope_bucket: 0.0, scope_count: 0,
            k_in: [[Biquad::k_shelf(sr), Biquad::k_hp(sr)]; 2],
            k_out: [[Biquad::k_shelf(sr), Biquad::k_hp(sr)]; 2],
            blk_in: 0.0, blk_out: 0.0, blk_count: 0,
            blocks_in: [0.0; 30], blocks_out: [0.0; 30], n_blocks: 0,
            int_blocks: Vec::with_capacity(INT_BLOCKS_MAX),
            display_rev: 0, rev_count: 0, rev_sig: -1,
            pre_clamp_peak: 0.0, clamp_hits: 0,
        };
        e.preset = -1;
        e.apply_program(0);
        e.gain_lin = db2lin(e.gain);
        e
    }

    pub fn latency(&self) -> i64 {
        (self.sr * 0.0068).round() as i64
    }
    fn main_delay(&self) -> i64 {
        self.latency() - OS_DELAY - CATCH
    }
    fn shape(&self, k: i64, w: f32) -> f32 {
        if k == 0 { return 1.0; }
        if w < 0.5 || k as f32 >= w { return 0.0; }
        let i = (k as f32 / w * 1024.0) as usize;
        self.cos_tab[i.min(1024)]
    }
    /// 4x true-peak magnitude at sample m of a ring (sample plus
    /// the three inter-sample points after it).
    fn tp_at(&self, ring: &Ring, m: i64) -> f32 {
        let mut peak = ring.get(m).abs();
        for p in 1..4usize {
            let mut y = 0.0f32;
            let mut k = 0usize;
            while p + 4 * k < 129 {
                y += self.tp_h[p + 4 * k] * ring.get(m + 16 - k as i64);
                k += 1;
            }
            peak = peak.max(y.abs());
        }
        peak
    }

    fn shape_table(&self, w: f32, kmax: i64, fast: bool) -> Vec<f32> {
        (0..=kmax).map(|k| {
            let v = self.shape(k, w);
            if fast { v * v.sqrt() } else { v }
        }).collect()
    }
    fn refresh(&mut self) {
        if !self.dirty { return; }
        self.dirty = false;
        let sr = self.sr;
        let avail = (self.main_delay() - DET_LAG).max(0);
        let w_smooth = self.smoothing * 0.001 * sr;
        let (w_base, w_max) = match self.method {
            2 => (w_smooth * 0.25, w_smooth * 0.25),
            1 => (w_smooth, w_smooth * 3.0),
            _ => (w_smooth, w_smooth),
        };
        let kmax = ((w_max.ceil() as i64).max(0)).min(avail);
        let w_base = w_base.min(avail as f32);
        // ADAPTIVE: 8 low-frequency-dominance buckets
        let main_tables: Vec<Vec<f32>> = if self.method == 1 {
            (0..8).map(|b| {
                let lf = (b as f32 + 0.5) / 8.0;
                self.shape_table(w_base * (0.35 + 2.65 * lf), kmax, false)
            }).collect()
        } else {
            vec![self.shape_table(w_base, kmax, self.method == 2)]
        };
        let w_bass = if self.bass_mode == 1 { avail as f32 } else { 0.0025 * sr };
        let k_bass = ((w_bass.ceil() as i64).max(0)).min(avail);
        let bass_table = self.shape_table(w_bass, k_bass, false);
        let avail_c = CATCH - DET_LAG;
        let catch_table = self.shape_table(avail_c as f32, avail_c, false);
        let bass_tau = if self.bass_mode == 1 { 280.0 } else { 70.0 };
        self.cf = Coeffs {
            kb: one_pole_k(self.bass_range, sr),
            ks: one_pole_k(200.0, sr),
            ke: tau_k(20.0, sr),
            dec_tr: (-1.0 / (self.transient * 0.001 * sr).max(1.0)).exp(),
            dec_bass: (-1.0 / (bass_tau * 0.001 * sr)).exp(),
            dec_catch: (-1.0 / (0.025 * sr)).exp(),
            k_duty: tau_k(200.0, sr),
            k_slow: tau_k(10.0, sr),
            k_smooth: tau_k(5.0, sr),
            k_dist: tau_k(100.0, sr),
            k_dist_hp: one_pole_k(2000.0, sr),
            main_tables, bass_table, catch_table,
        };
    }

    fn detect(&mut self, m: i64) {
        // detectors for input sample m (m = n - DET_LAG)
        let (kb, ks, ke) = (self.cf.kb, self.cf.ks, self.cf.ke);
        for c in 0..2 {
            let x = self.xg[c].get(m);
            let tp = self.tp_at(&self.xg[c], m);
            self.pk_samp[c].set(m, lin2db(x.abs()));
            self.pk_tp[c].set(m, lin2db(tp));
            let ch = &mut self.ch[c];
            ch.bass_lp1 += kb * (x - ch.bass_lp1);
            ch.bass_lp2 += kb * (ch.bass_lp1 - ch.bass_lp2);
            // 1.06: the two one-poles sit ~0.5 dB under a sub sine
            // at typical ranges; the rider should own the bass peak
            self.pk_bass[c].set(m, lin2db(ch.bass_lp2.abs() * 1.06));
            ch.split_lp += ks * (x - ch.split_lp);
            let hf = x - ch.split_lp;
            ch.lf_e += ke * (ch.split_lp * ch.split_lp - ch.lf_e);
            ch.hf_e += ke * (hf * hf - ch.hf_e);
            let dom = ch.lf_e / (ch.lf_e + ch.hf_e + 1e-12);
            self.lfdom[c].set(m, dom);
        }
    }

    /// Lookahead attack envelope: max over k of required GR at
    /// t+k shaped by the raised cosine (precomputed tables; the
    /// ADAPTIVE method picks a table by the peak's LF dominance).
    fn attack(&self, pk: &Ring, lf: Option<&Ring>, t: i64,
              tables: &[Vec<f32>], stride: usize) -> f32 {
        // stride > 1 only where the detector/envelope is smooth
        // (Bass Guard low-pass, long smoothing): k=0 is always
        // exact, so the ceiling guarantee never depends on it, and
        // the release hold covers the samples between strides
        let mut g = 0.0f32;
        let ceil = self.ceiling;
        for k in (0..tables[0].len()).step_by(stride) {
            let d = pk.get(t + k as i64) - ceil;
            if d <= 0.0 { continue; }
            let table = match lf {
                Some(l) => &tables[((l.get(t + k as i64) * 8.0) as usize).min(7)],
                None => &tables[0],
            };
            g = g.max(d * table[k]);
        }
        g
    }

    fn main_stage(&mut self, t: i64) -> [(f32, f32, f32, f32, f32); 2] {
        // -> per channel (x, gain, total GR, adaptive GR, bass GR)
        let sr = self.sr;
        let (dec_tr, dec_bass) = (self.cf.dec_tr, self.cf.dec_bass);
        let mut main_rel = [0.0f32; 2];
        let mut bass_rel = [0.0f32; 2];
        let mut slow = [0.0f32; 2];
        for c in 0..2 {
            let pk = if self.true_peak == 1 { &self.pk_tp[c] } else { &self.pk_samp[c] };
            let lf = if self.method == 1 { Some(&self.lfdom[c]) } else { None };
            let stride = if self.cf.main_tables[0].len() > 80 { 2 } else { 1 };
            let atk = self.attack(pk, lf, t, &self.cf.main_tables, stride);
            let batk = self.attack(&self.pk_bass[c], None, t,
                                   std::slice::from_ref(&self.cf.bass_table), 4);
            let ch = &mut self.ch[c];
            ch.main_rel = atk.max(ch.main_rel * dec_tr);
            ch.bass_rel = batk.max(ch.bass_rel * dec_bass);
            // adaptive release: charges in ~10 ms (a lone transient
            // barely moves it), recovers at the set time scaled by
            // how sustained the reduction has been and, with FREQ
            // ADAPT, by low-frequency dominance (up to 4x longer)
            ch.duty += self.cf.k_duty * ((ch.main_rel / 6.0).clamp(0.0, 1.0) - ch.duty);
            if ch.main_rel > ch.slow {
                ch.slow += self.cf.k_slow * (ch.main_rel - ch.slow);
            } else {
                let mut tau = self.adaptive * (0.25 + 1.75 * ch.duty);
                if self.freq_adapt == 1 {
                    tau *= 1.0 + 3.0 * self.lfdom[c].get(t);
                }
                ch.slow *= (-1.0 / (tau * 0.001 * sr).max(1.0)).exp();
            }
            main_rel[c] = ch.main_rel;
            bass_rel[c] = ch.bass_rel;
            slow[c] = ch.slow;
        }
        // LINK gangs the slow envelopes only; suppression unlinked
        let l = self.link / 100.0;
        let slow_max = slow[0].max(slow[1]);
        let bass_max = bass_rel[0].max(bass_rel[1]);
        let mut out = [(0.0, 1.0, 0.0, 0.0, 0.0); 2];
        for c in 0..2 {
            let agr = self.amount / 100.0 * ((1.0 - l) * slow[c] + l * slow_max);
            let bgr = if self.bass_guard == 1 {
                (1.0 - l) * bass_rel[c] + l * bass_max
            } else { 0.0 };
            let gr = main_rel[c].max(agr).max(bgr);
            out[c] = (self.xg[c].get(t), db2lin(-gr), gr, agr, bgr);
        }
        out
    }

    fn os_subsamples(&mut self, c: usize, m: i64) {
        // 4 sub-samples for time m-8, gain interpolated across them
        let g0 = self.os_g[c].get(m - 8 + OFF);
        let g1 = self.os_g[c].get(m - 7 + OFF);
        for p in 0..4usize {
            let mut y = 0.0f32;
            let mut k = 0usize;
            while p + 4 * k < 65 {
                y += self.h[p + 4 * k] * self.os_x[c].get(m - k as i64 + OFF);
                k += 1;
            }
            let g = g0 + (g1 - g0) * (p as f32 / 4.0);
            self.os_z[c].set(4 * (m - 8) + p as i64 + 4 * OFF, y * g);
        }
    }

    fn os_stage(&mut self, m: i64, inp: [(f32, f32, f32, f32, f32); 2])
        -> [(f32, f32, f32, f32); 2]
    {
        let mut out = [(0.0, 0.0, 0.0, 0.0); 2];
        for c in 0..2 {
            self.os_x[c].set(m + OFF, inp[c].0);
            self.os_g[c].set(m + OFF, inp[c].1);
            self.os_gr[c].set(m + OFF, inp[c].2);
            self.os_agr[c].set(m + OFF, inp[c].3);
            self.os_bgr[c].set(m + OFF, inp[c].4);
            let q = m - OS_DELAY;
            let x = if self.oversample == 1 {
                self.os_subsamples(c, m);
                // down FIR centred on 4q (prototype/4, sum 1)
                let mut y = 0.0f32;
                for j in 0..65i64 {
                    y += self.h[j as usize] * 0.25
                        * self.os_z[c].get(4 * q + 32 - j + 4 * OFF);
                }
                y
            } else {
                self.os_x[c].get(q + OFF) * self.os_g[c].get(q + OFF)
            };
            out[c] = (x, self.os_gr[c].get(q + OFF),
                      self.os_agr[c].get(q + OFF), self.os_bgr[c].get(q + OFF));
        }
        out
    }

    fn catcher(&mut self, m: i64, inp: [(f32, f32, f32, f32); 2])
        -> [(f32, f32, f32, f32); 2]
    {
        let sr = self.sr;
        for c in 0..2 {
            self.c_x[c].set(m + OFF, inp[c].0);
            self.c_gr[c].set(m + OFF, inp[c].1);
            self.c_agr[c].set(m + OFF, inp[c].2);
            self.c_bgr[c].set(m + OFF, inp[c].3);
            let d = m - DET_LAG;
            self.c_samp[c].set(d + OFF, lin2db(self.c_x[c].get(d + OFF).abs()));
            let tp = self.tp_at(&self.c_x[c], d + OFF);
            self.c_tp[c].set(d + OFF, lin2db(tp));
        }
        let t = m - CATCH;
        let _ = sr;
        let dec = self.cf.dec_catch;
        let ceil_lin = db2lin(self.ceiling);
        let mut out = [(0.0, 0.0, 0.0, 0.0); 2];
        for c in 0..2 {
            let pk = if self.true_peak == 1 { &self.c_tp[c] } else { &self.c_samp[c] };
            let atk = self.attack(pk, None, t + OFF,
                                  std::slice::from_ref(&self.cf.catch_table), 1);
            let ch = &mut self.ch[c];
            ch.catch_rel = atk.max(ch.catch_rel * dec);
            let y = self.c_x[c].get(t + OFF) * db2lin(-ch.catch_rel);
            self.pre_clamp_peak = self.pre_clamp_peak.max(y.abs());
            let y = if y.abs() > ceil_lin {
                self.clamp_hits += 1;
                y.clamp(-ceil_lin, ceil_lin)
            } else { y };
            out[c] = (y, self.c_gr[c].get(t + OFF) + ch.catch_rel,
                      self.c_agr[c].get(t + OFF), self.c_bgr[c].get(t + OFF));
        }
        out
    }

    pub fn process_f32(&mut self, inp: [f32; 2]) -> [f32; 2] {
        self.refresh();
        let sr = self.sr;
        let n = self.n;
        // smoothed gain (5 ms); detector and audio share the gained
        // signal, so the ceiling holds through gain moves
        let gt = db2lin(self.gain);
        self.gain_lin += self.cf.k_smooth * (gt - self.gain_lin);
        if (gt - self.gain_lin).abs() < 3e-5 { self.gain_lin = gt; } // one-pole stall
        let match_tgt = if self.gain_match == 1 { db2lin(-self.gain) } else { 1.0 };
        self.match_lin += self.cf.k_smooth * (match_tgt - self.match_lin);
        if (match_tgt - self.match_lin).abs() < 3e-5 { self.match_lin = match_tgt; }
        let step = 1.0 / (0.010 * sr); // 10 ms clickless crossfades
        let bt = self.bypass as f32;
        self.bypass_mix += (bt - self.bypass_mix).clamp(-step, step);
        let dt = self.delta as f32;
        self.delta_mix += (dt - self.delta_mix).clamp(-step, step);

        for c in 0..2 {
            let x = if inp[c].is_finite() { inp[c].clamp(-4.0, 4.0) } else { 0.0 };
            self.dry[c].set(n, x);
            self.xg[c].set(n, x * self.gain_lin);
        }
        self.detect(n - DET_LAG);
        let t = n - self.main_delay();
        let main = self.main_stage(t);
        let os = self.os_stage(t, main);
        let wet = self.catcher(t - OS_DELAY, os);
        self.n += 1;

        let lat = self.latency();
        let mut out = [0.0f32; 2];
        let mut dry_d = [0.0f32; 2];
        let mut wet_x = [0.0f32; 2];
        for c in 0..2 {
            dry_d[c] = self.dry[c].get(n - lat);
            let gained_d = self.xg[c].get(n - lat);
            wet_x[c] = wet[c].0;
            self.wet_ring[c].set(n, wet[c].0);
            let delta = gained_d - wet[c].0;
            let mon = wet[c].0 * self.match_lin * (1.0 - self.delta_mix)
                + delta * self.delta_mix;
            out[c] = mon * (1.0 - self.bypass_mix) + dry_d[c] * self.bypass_mix;
        }
        self.meters(n, dry_d, wet_x, wet);
        out
    }

    fn meters(&mut self, n: i64, dry: [f32; 2], wet: [f32; 2],
              grs: [(f32, f32, f32, f32); 2]) {
        let sr = self.sr;
        let fall = 18.0 / sr;
        let gr = grs[0].1.max(grs[1].1);
        self.m_gr = gr.max(self.m_gr - fall).max(0.0);
        self.m_agr = grs[0].2.max(grs[1].2).max(self.m_agr - fall).max(0.0);
        self.m_bgr = grs[0].3.max(grs[1].3).max(self.m_bgr - fall).max(0.0);
        for c in 0..2 {
            if wet[c].abs() > db2lin(self.hold_peak) {
                self.hold_peak = lin2db(wet[c].abs());
            }
            // TP FIR only when the interval could beat the hold
            let m = n - DET_LAG;
            let near = self.wet_ring[c].get(m).abs()
                .max(self.wet_ring[c].get(m + 1).abs());
            if near > db2lin(self.hold_tp) * 0.55 {
                let tp = self.tp_at(&self.wet_ring[c], m);
                self.hold_tp = self.hold_tp.max(lin2db(tp));
            }
        }
        // scope: max GR per ~125 ms bucket, 48 columns, ~6 s
        self.scope_bucket = self.scope_bucket.max(gr);
        self.scope_count += 1;
        if self.scope_count >= (sr / 8.0) as i64 {
            self.scope_count = 0;
            self.scope_cols.rotate_left(1);
            self.scope_cols[47] = self.scope_bucket;
            self.scope_bucket = 0.0;
            self.display_rev = self.display_rev.wrapping_add(1);
        }
        // distortion heuristic: HF energy of the removed signal
        // relative to output (a warning light, not a THD meter)
        let k = self.cf.k_dist;
        let khp = self.cf.k_dist_hp;
        let mut hf = 0.0f32;
        let mut o = 0.0f32;
        for c in 0..2 {
            let delta = self.xg[c].get(n - self.latency()) - wet[c];
            self.ch[c].dist_lp += khp * (delta - self.ch[c].dist_lp);
            let h = delta - self.ch[c].dist_lp;
            hf += h * h;
            o += wet[c] * wet[c];
        }
        self.dist_hf += k * (hf - self.dist_hf);
        self.dist_out += k * (o - self.dist_out);
        // K-weighted 100 ms energy blocks (in = delayed dry)
        let mut ein = 0.0f64;
        let mut eout = 0.0f64;
        for c in 0..2 {
            let a = self.k_in[c][0].run(dry[c]);
            let a = self.k_in[c][1].run(a);
            let b = self.k_out[c][0].run(wet[c]);
            let b = self.k_out[c][1].run(b);
            ein += (a as f64) * (a as f64);
            eout += (b as f64) * (b as f64);
        }
        self.blk_in += ein;
        self.blk_out += eout;
        self.blk_count += 1;
        if self.blk_count >= (sr / 10.0) as i64 {
            let cnt = self.blk_count as f64;
            self.blocks_in.rotate_left(1);
            self.blocks_out.rotate_left(1);
            self.blocks_in[29] = self.blk_in / cnt;
            self.blocks_out[29] = self.blk_out / cnt;
            self.n_blocks = (self.n_blocks + 1).min(30);
            if self.int_blocks.len() < INT_BLOCKS_MAX {
                self.int_blocks.push(self.blk_out / cnt);
            }
            self.blk_in = 0.0; self.blk_out = 0.0; self.blk_count = 0;
        }
        // display_rev: at most ~20x/s, only when a readout moved
        self.rev_count += 1;
        if self.rev_count >= (sr / 20.0) as i64 {
            self.rev_count = 0;
            let sig = (self.m_gr * 10.0) as i64
                + 1000 * (self.hold_peak * 10.0) as i64
                + 100_000 * (self.lufs_out() * 10.0) as i64
                + 10_000_000 * (self.dist() as i64);
            if sig != self.rev_sig {
                self.rev_sig = sig;
                self.display_rev = self.display_rev.wrapping_add(1);
            }
        }
    }

    fn block_lufs(blocks: &[f64], count: usize) -> f32 {
        if count == 0 { return -60.0; }
        let e: f64 = blocks[30 - count..].iter().sum::<f64>() / count as f64;
        if e <= 1e-12 { -60.0 } else { (-0.691 + 10.0 * e.log10()) as f32 }
    }
    pub fn lufs_out(&self) -> f32 {
        match self.lufs_mode {
            0 => Self::block_lufs(&self.blocks_out, self.n_blocks.min(4)),
            2 => self.lufs_int(),
            _ => Self::block_lufs(&self.blocks_out, self.n_blocks),
        }
        .clamp(-60.0, 0.0)
    }
    fn lufs_int(&self) -> f32 {
        // BS.1770 gating over 400 ms blocks (100 ms hop): absolute
        // -70 LUFS, then relative -10 LU
        let b = &self.int_blocks;
        if b.len() < 4 {
            return Self::block_lufs(&self.blocks_out, self.n_blocks);
        }
        let mut blocks: Vec<f64> = Vec::with_capacity(b.len());
        for i in 0..=b.len() - 4 {
            blocks.push(b[i..i + 4].iter().sum::<f64>() / 4.0);
        }
        let abs = 10f64.powf((-70.0 + 0.691) / 10.0);
        let kept: Vec<f64> = blocks.into_iter().filter(|e| *e > abs).collect();
        if kept.is_empty() { return -60.0; }
        let mean = kept.iter().sum::<f64>() / kept.len() as f64;
        let rel = mean / 10.0;
        let kept2: Vec<f64> = kept.into_iter().filter(|e| *e > rel).collect();
        if kept2.is_empty() { return -60.0; }
        let e = kept2.iter().sum::<f64>() / kept2.len() as f64;
        (-0.691 + 10.0 * e.log10()) as f32
    }
    fn loss(&self) -> f32 {
        let i = Self::block_lufs(&self.blocks_in, self.n_blocks);
        let o = Self::block_lufs(&self.blocks_out, self.n_blocks);
        if i <= -59.0 { 0.0 } else { (self.gain - (o - i)).clamp(0.0, 12.0) }
    }
    fn dist(&self) -> f32 {
        if self.dist_out <= 1e-10 { 0.0 }
        else { (200.0 * (self.dist_hf / self.dist_out).sqrt()).clamp(0.0, 100.0) }
    }
    fn reset_meters(&mut self) {
        self.hold_peak = -60.0;
        self.hold_tp = -60.0;
        self.m_gr = 0.0; self.m_agr = 0.0; self.m_bgr = 0.0;
        self.scope_cols = [0.0; 48];
        self.scope_bucket = 0.0;
        self.int_blocks.clear();
        self.blocks_in = [0.0; 30];
        self.blocks_out = [0.0; 30];
        self.n_blocks = 0;
        self.dist_hf = 0.0; self.dist_out = 0.0;
        self.display_rev = self.display_rev.wrapping_add(1);
    }

    pub fn apply_program(&mut self, n: i32) {
        let n = n.clamp(0, 23);
        if n == self.preset { return; } // same index keeps edits (family law)
        self.preset = n;
        let p = &PRESETS[n as usize];
        self.gain = p.gain; self.ceiling = p.ceiling; self.method = p.method;
        self.smoothing = p.smoothing; self.transient = p.transient;
        self.adaptive = p.adaptive; self.amount = p.amount;
        self.freq_adapt = p.freq_adapt; self.bass_guard = p.bass_guard;
        self.true_peak = p.true_peak; self.gain_match = 0; self.delta = 0;
        self.bypass = 0; self.link = p.link; self.bass_range = p.bass_range;
        self.bass_mode = p.bass_mode; self.lufs_mode = p.lufs_mode;
        self.scope = p.scope;
        self.set_oversample(p.oversample);
        self.dirty = true;
        self.display_rev = self.display_rev.wrapping_add(1);
    }
    fn set_oversample(&mut self, v: i32) {
        let v = v.clamp(0, 1);
        if v == 1 && self.oversample == 0 {
            // prime the 4x stream from the rings so switching on
            // does not play 16 samples of stale history
            let t = self.n - self.main_delay();
            for c in 0..2 {
                for m in (t - 40)..t {
                    self.os_subsamples(c, m);
                }
            }
        }
        self.oversample = v;
    }

    pub fn set_key(&mut self, key: &str, val: &str) {
        let f = |s: &str| s.parse::<f32>().unwrap_or(0.0);
        let i = |s: &str| s.parse::<f32>().unwrap_or(0.0).round() as i32;
        match key {
            "preset" => { self.apply_program(i(val)); return; }
            "gain" => self.gain = f(val).clamp(0.0, 18.0),
            "ceiling" => self.ceiling = f(val).clamp(-12.0, 0.0),
            "method" => self.method = i(val).clamp(0, 2),
            "smoothing" => self.smoothing = f(val).clamp(0.0, 5.0),
            "transient" => self.transient = f(val).clamp(5.0, 500.0),
            "adaptive" => self.adaptive = f(val).clamp(20.0, 2000.0),
            "amount" => self.amount = f(val).clamp(0.0, 100.0),
            "freq_adapt" => self.freq_adapt = i(val).clamp(0, 1),
            "bass_guard" => self.bass_guard = i(val).clamp(0, 1),
            "true_peak" => self.true_peak = i(val).clamp(0, 1),
            "gain_match" => self.gain_match = i(val).clamp(0, 1),
            "delta" => self.delta = i(val).clamp(0, 1),
            "bypass" => self.bypass = i(val).clamp(0, 1),
            "link" => self.link = f(val).clamp(0.0, 100.0),
            "bass_range" => self.bass_range = f(val).clamp(40.0, 250.0),
            "bass_mode" => self.bass_mode = i(val).clamp(0, 1),
            "oversample" => self.set_oversample(i(val)),
            "lufs_mode" => self.lufs_mode = i(val).clamp(0, 2),
            "scope" => self.scope = i(val).clamp(0, 2),
            "reset_meters" => {
                if i(val) == 1 { self.reset_meters(); }
                return; // momentary: never latched, wrapper springs it back
            }
            "sample_rate" => {
                let r = f(val);
                if r.is_finite() && (8000.0..=192000.0).contains(&r) && r != self.sr {
                    self.sr = r;
                    self.k_in = [[Biquad::k_shelf(r), Biquad::k_hp(r)]; 2];
                    self.k_out = [[Biquad::k_shelf(r), Biquad::k_hp(r)]; 2];
                    self.dirty = true;
                }
                return;
            }
            "state" => { self.apply_state(val); return; }
            _ => return, // readouts and unknowns: not settable
        }
        self.dirty = true;
        self.display_rev = self.display_rev.wrapping_add(1);
    }

    pub fn get_key(&self, key: &str) -> Option<String> {
        let scope_db = [6.0f32, 12.0, 24.0][self.scope.clamp(0, 2) as usize];
        Some(match key {
            "preset" => self.preset.to_string(),
            "preset_display" => {
                let n = self.preset.clamp(0, 23);
                format!("{:02}  {}", n + 1, PRESETS[n as usize].name)
            }
            // dynamic_display for 22/23/24: "--" at idle/floor, as
            // the approved face shows, else one decimal
            "meter_lufs_display" => idle_db(self.lufs_out()),
            "meter_true_peak_display" => idle_db(self.hold_tp),
            "meter_peak_display" => idle_db(self.hold_peak),
            "gain" => fmt_f32(self.gain),
            "ceiling" => fmt_f32(self.ceiling),
            "method" => self.method.to_string(),
            "smoothing" => fmt_f32(self.smoothing),
            "transient" => fmt_f32(self.transient),
            "adaptive" => fmt_f32(self.adaptive),
            "amount" => fmt_f32(self.amount),
            "freq_adapt" => self.freq_adapt.to_string(),
            "bass_guard" => self.bass_guard.to_string(),
            "true_peak" => self.true_peak.to_string(),
            "gain_match" => self.gain_match.to_string(),
            "delta" => self.delta.to_string(),
            "bypass" => self.bypass.to_string(),
            "link" => fmt_f32(self.link),
            "bass_range" => fmt_f32(self.bass_range),
            "bass_mode" => self.bass_mode.to_string(),
            "oversample" => self.oversample.to_string(),
            "lufs_mode" => self.lufs_mode.to_string(),
            "scope" => self.scope.to_string(),
            "reset_meters" => "0".to_string(),
            "meter_gr" => fmt_f32(self.m_gr.clamp(0.0, 24.0)),
            "meter_lufs" => fmt_f32(self.lufs_out()),
            "meter_true_peak" => fmt_f32(self.hold_tp.clamp(-60.0, 3.0)),
            "meter_peak" => fmt_f32(self.hold_peak.clamp(-60.0, 3.0)),
            "meter_loss" => fmt_f32(self.loss()),
            "meter_dist" => fmt_f32(self.dist()),
            "meter_adaptive_gr" => fmt_f32(self.m_agr.clamp(0.0, 24.0)),
            "meter_bass_gr" => fmt_f32(self.m_bgr.clamp(0.0, 24.0)),
            "latency_samples" => self.latency().to_string(),
            "sample_rate" => fmt_f32(self.sr),
            "display_rev" => self.display_rev.to_string(),
            "state" => self.state_string(),
            _ => {
                if let Some(n) = key.strip_prefix("preset:") {
                    return n.parse::<usize>().ok()
                        .and_then(|n| PRESETS.get(n))
                        .map(|p| p.name.to_string());
                }
                if let Some(n) = key.strip_prefix("scope_") {
                    let i: usize = n.parse().ok()?;
                    if i < 48 {
                        return Some(fmt_f32((self.scope_cols[i] / scope_db).clamp(0.0, 1.0)));
                    }
                }
                return None;
            }
        })
    }

    fn state_string(&self) -> String {
        format!(
            "preset={};gain={};ceiling={};method={};smoothing={};transient={};\
             adaptive={};amount={};freq_adapt={};bass_guard={};true_peak={};\
             gain_match={};delta={};bypass={};link={};bass_range={};bass_mode={};\
             oversample={};lufs_mode={};scope={};",
            self.preset, fmt_f32(self.gain), fmt_f32(self.ceiling), self.method,
            fmt_f32(self.smoothing), fmt_f32(self.transient), fmt_f32(self.adaptive),
            fmt_f32(self.amount), self.freq_adapt, self.bass_guard, self.true_peak,
            self.gain_match, self.delta, self.bypass, fmt_f32(self.link),
            fmt_f32(self.bass_range), self.bass_mode, self.oversample,
            self.lufs_mode, self.scope)
    }
    fn apply_state(&mut self, s: &str) {
        let pairs: Vec<(&str, &str)> = s.split(';')
            .filter_map(|p| p.split_once('=')).collect();
        // preset first (it loads the whole program), then the edits;
        // force the load even when the index matches
        if let Some((_, v)) = pairs.iter().find(|(k, _)| *k == "preset") {
            self.preset = -1;
            self.apply_program(v.parse::<f32>().unwrap_or(0.0).round() as i32);
        }
        for (k, v) in pairs {
            if k != "preset" && k != "state" {
                self.set_key(k, v);
            }
        }
        self.display_rev = self.display_rev.wrapping_add(1);
    }
}

impl Default for Engine {
    fn default() -> Self { Self::new() }
}

// ------------------------------------------------------------ FFI
#[no_mangle]
pub extern "C" fn glce_create(_data_dir: *const c_char) -> *mut c_void {
    Box::into_raw(Box::new(Engine::new())) as *mut c_void
}
#[no_mangle]
pub extern "C" fn glce_destroy(p: *mut c_void) {
    if !p.is_null() {
        unsafe { drop(Box::from_raw(p as *mut Engine)) };
    }
}
#[no_mangle]
pub extern "C" fn glce_midi(_p: *mut c_void, _msg: *const u8, _len: c_int) {}
#[no_mangle]
pub extern "C" fn glce_set_param(p: *mut c_void, key: *const c_char, val: *const c_char) {
    if p.is_null() || key.is_null() || val.is_null() { return; }
    let e = unsafe { &mut *(p as *mut Engine) };
    let k = unsafe { CStr::from_ptr(key) }.to_string_lossy();
    let v = unsafe { CStr::from_ptr(val) }.to_string_lossy();
    e.set_key(&k, &v);
}
#[no_mangle]
pub extern "C" fn glce_get_param(p: *mut c_void, key: *const c_char,
                                 buf: *mut c_char, buf_len: c_int) -> c_int {
    if p.is_null() || key.is_null() || buf.is_null() || buf_len <= 0 { return 0; }
    let e = unsafe { &*(p as *const Engine) };
    let k = unsafe { CStr::from_ptr(key) }.to_string_lossy();
    match e.get_key(&k) {
        Some(s) => {
            let cs = match CString::new(s) { Ok(c) => c, Err(_) => return 0 };
            let bytes = cs.as_bytes_with_nul();
            let n = bytes.len().min(buf_len as usize);
            unsafe {
                std::ptr::copy_nonoverlapping(bytes.as_ptr() as *const c_char, buf, n);
                *buf.add(n - 1) = 0;
            }
            1
        }
        None => 0,
    }
}
#[no_mangle]
pub extern "C" fn glce_process(p: *mut c_void, inp: *const i16,
                               out: *mut i16, frames: c_int) {
    if p.is_null() || inp.is_null() || out.is_null() || frames <= 0 { return; }
    let e = unsafe { &mut *(p as *mut Engine) };
    for i in 0..frames as isize {
        let l = unsafe { *inp.offset(2 * i) } as f32 / 32768.0;
        let r = unsafe { *inp.offset(2 * i + 1) } as f32 / 32768.0;
        let y = e.process_f32([l, r]);
        for (c, v) in y.iter().enumerate() {
            let v = if v.is_finite() { *v } else { 0.0 };
            unsafe {
                *out.offset(2 * i + c as isize) =
                    (v * 32768.0).round().clamp(-32768.0, 32767.0) as i16;
            }
        }
    }
}

#[cfg(test)]
mod tests;
