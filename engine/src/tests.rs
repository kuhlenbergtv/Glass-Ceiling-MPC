use super::*;

const SR: f32 = 44100.0;

fn eng(sets: &[(&str, &str)]) -> Engine {
    let mut e = Engine::new();
    for (k, v) in sets { e.set_key(k, v); }
    for _ in 0..6000 { e.process_f32([0.0, 0.0]); } // settle smoothers
    e.pre_clamp_peak = 0.0;
    e.clamp_hits = 0;
    e
}
fn render(e: &mut Engine, sig: &dyn Fn(i64) -> [f32; 2], n: i64) -> Vec<[f32; 2]> {
    (0..n).map(|i| e.process_f32(sig(i))).collect()
}
fn peak(v: &[[f32; 2]]) -> f32 {
    v.iter().flat_map(|s| [s[0].abs(), s[1].abs()]).fold(0.0, f32::max)
}
fn noise(seed: u64) -> impl Fn(i64) -> f32 {
    move |i| {
        let mut x = seed ^ (i as u64).wrapping_mul(0x9E3779B97F4A7C15);
        x ^= x >> 30; x = x.wrapping_mul(0xBF58476D1CE4E5B9); x ^= x >> 27;
        ((x >> 40) as f32 / (1u64 << 24) as f32) * 2.0 - 1.0
    }
}
/// Independent 8x true-peak meter (257-tap Blackman sinc, not the
/// engine's 4x/65-tap detector).
fn true_peak_8x(v: &[[f32; 2]]) -> f32 {
    let mut h = [0.0f64; 257];
    for (j, x) in h.iter_mut().enumerate() {
        let n = (j as f64 - 128.0) / 8.0;
        let sinc = if n.abs() < 1e-12 { 1.0 }
            else { (std::f64::consts::PI * n).sin() / (std::f64::consts::PI * n) };
        let t = j as f64 / 256.0;
        *x = sinc * (0.42 - 0.5 * (std::f64::consts::TAU * t).cos()
            + 0.08 * (2.0 * std::f64::consts::TAU * t).cos());
    }
    let mut pk = 0.0f64;
    for c in 0..2 {
        for m in 16..v.len() - 16 {
            for p in 0..8usize {
                let mut y = 0.0f64;
                let mut k = 0usize;
                while p + 8 * k < 257 {
                    y += h[p + 8 * k] * v[m + 16 - k][c] as f64;
                    k += 1;
                }
                pk = pk.max(y.abs());
            }
        }
    }
    pk as f32
}
fn thd(v: &[[f32; 2]], f0: f32) -> f32 {
    // Goertzel magnitudes, harmonics 2..=12 over fundamental
    let mag = |f: f32| -> f64 {
        let (mut re, mut im) = (0.0f64, 0.0f64);
        for (i, s) in v.iter().enumerate() {
            let p = std::f64::consts::TAU * f as f64 * i as f64 / SR as f64;
            re += s[0] as f64 * p.cos();
            im += s[0] as f64 * p.sin();
        }
        (re * re + im * im).sqrt()
    };
    let fund = mag(f0);
    let harm: f64 = (2..=12).map(|k| mag(f0 * k as f32).powi(2)).sum::<f64>().sqrt();
    (harm / fund * 100.0) as f32
}

#[test]
fn program0_defaults_exact() {
    let e = Engine::new();
    for (k, want) in [("preset", 0.0), ("gain", 4.0), ("ceiling", -1.0),
        ("method", 0.0), ("smoothing", 1.0), ("transient", 50.0),
        ("adaptive", 250.0), ("amount", 50.0), ("freq_adapt", 1.0),
        ("bass_guard", 1.0), ("true_peak", 1.0), ("gain_match", 0.0),
        ("delta", 0.0), ("bypass", 0.0), ("link", 75.0),
        ("bass_range", 120.0), ("bass_mode", 1.0), ("oversample", 1.0),
        ("lufs_mode", 1.0), ("scope", 1.0), ("reset_meters", 0.0)] {
        let got: f32 = e.get_key(k).unwrap().parse().unwrap();
        assert_eq!(got, want, "{k}");
    }
    assert_eq!(e.get_key("preset_display").unwrap(), "01  CLEAN MASTER");
    assert_eq!(e.get_key("meter_lufs_display").unwrap(), "--");
    assert_eq!(e.get_key("meter_peak_display").unwrap(), "--");
    assert_eq!(e.latency(), 300);
}

#[test]
fn library_shape() {
    let e = Engine::new();
    let names: Vec<String> = (0..24).map(|i| e.get_key(&format!("preset:{i}")).unwrap()).collect();
    for (i, n) in names.iter().enumerate() {
        let cat = ["MASTER", "MIX", "TRACK"][i / 8];
        assert!(n.ends_with(cat), "{i} {n}");
        assert!(n.len() <= 24);
    }
    let mut s = names.clone(); s.sort(); s.dedup();
    assert_eq!(s.len(), 24);
    // every preset renders finite and inside its own ceiling
    let nz = noise(7);
    for p in 0..24 {
        let mut e = eng(&[("preset", &p.to_string())]);
        let ceil = db2lin(e.ceiling);
        let v = render(&mut e, &|i| {
            let t = i as f32 / SR;
            let x = 0.7 * (std::f32::consts::TAU * 55.0 * t).sin() + 0.4 * nz(i);
            [x, x * 0.9]
        }, 22050);
        assert!(v.iter().all(|s| s[0].is_finite() && s[1].is_finite()));
        assert!(peak(&v) <= ceil + 1e-5, "preset {p} peak {} ceil {ceil}", peak(&v));
        assert!(peak(&v) > 0.2, "preset {p} quiet");
    }
}

#[test]
fn ceiling_worst_case_all_modes() {
    let nz = noise(42);
    let sigs: Vec<(&str, Box<dyn Fn(i64) -> [f32; 2]>)> = vec![
        ("impulses", Box::new(|i| if i % 997 == 0 { [1.0, -1.0] } else { [0.0, 0.0] })),
        ("square", Box::new(|i| { let s = if (i / 110) % 2 == 0 { 0.95 } else { -0.95 }; [s, -s] })),
        ("noise", Box::new(move |i| [nz(i), nz(i + 99999)])),
        ("isp-sine", Box::new(|i| {
            let x = (std::f32::consts::TAU * 0.25 * i as f32 + std::f32::consts::FRAC_PI_4).sin();
            [x, -x]
        })),
        ("808+clicks", Box::new(|i| {
            let t = (i % 11025) as f32 / SR;
            let x = (std::f32::consts::TAU * 48.0 * t).sin() * (-t * 6.0).exp()
                + if i % 2756 == 0 { 1.0 } else { 0.0 };
            [x, x]
        })),
        ("dc-step", Box::new(|i| if i > 1000 { [0.9, -0.9] } else { [0.0, 0.0] })),
    ];
    let mut worst = 0.0f32;
    for method in 0..3 {
        for tp in 0..2 {
            for os in 0..2 {
                for smooth in ["0", "1", "5"] {
                    for (name, sig) in &sigs {
                        let mut e = eng(&[("gain", "18"), ("ceiling", "-1"),
                            ("method", &method.to_string()), ("true_peak", &tp.to_string()),
                            ("oversample", &os.to_string()), ("smoothing", smooth),
                            ("transient", "5"), ("amount", "0"), ("bass_guard", "0")]);
                        let v = render(&mut e, sig, 22050);
                        let ceil = db2lin(-1.0);
                        worst = worst.max(e.pre_clamp_peak / ceil);
                        assert!(e.pre_clamp_peak <= ceil * 1.0002,
                            "pre-clamp over: m{method} tp{tp} os{os} s{smooth} {name} {} vs {ceil}",
                            e.pre_clamp_peak);
                        assert!(peak(&v) <= ceil + 1e-6);
                    }
                }
            }
        }
    }
    println!("ceiling: worst pre-clamp/ceiling = {worst:.6} over 216 runs (gain +18, -1 dB)");
}

#[test]
fn true_peak_overshoot_measured() {
    let nz = noise(3);
    for (name, sig) in [
        ("isp-sine", Box::new(|i: i64| {
            let x = 0.9 * (std::f32::consts::TAU * 0.25 * i as f32
                + std::f32::consts::FRAC_PI_4).sin(); [x, x]
        }) as Box<dyn Fn(i64) -> [f32; 2]>),
        ("noise+808", Box::new(move |i: i64| {
            let t = i as f32 / SR;
            let x = 0.6 * (std::f32::consts::TAU * 50.0 * t).sin() + 0.5 * nz(i);
            [x, x * 0.95]
        })),
    ] {
        for tp in 0..2 {
            for os in 0..2 {
                let mut e = eng(&[("gain", "10"), ("ceiling", "-1"),
                    ("true_peak", &tp.to_string()), ("oversample", &os.to_string())]);
                let v = render(&mut e, &sig, 22050);
                let over = lin2db(true_peak_8x(&v)) + 1.0;
                println!("TP {name} true_peak={tp} os={os}: 8x overshoot {over:+.3} dB over -1.0 ceiling");
                if tp == 1 {
                    assert!(over < 0.35, "{name} os{os} overshoot {over}");
                }
            }
        }
    }
}

#[test]
fn thd_steady_vs_fast_and_bass_guard() {
    for f0 in [40.0f32, 60.0] {
        let mut row = format!("THD {f0} Hz sine, +8 dB into -1, smoothing 2 ms, transient 10 ms, amount 0:");
        let mut vals = [0.0f32; 4];
        for (j, (label, sets)) in [
            ("STEADY", vec![("method", "0"), ("bass_guard", "0")]),
            ("ADAPTIVE", vec![("method", "1"), ("bass_guard", "0")]),
            ("FAST", vec![("method", "2"), ("bass_guard", "0")]),
            ("STEADY+GUARD", vec![("method", "0"), ("bass_guard", "1")]),
        ].iter().enumerate() {
            let mut all = vec![("gain", "8"), ("ceiling", "-1"), ("smoothing", "2"),
                               ("transient", "10"), ("amount", "0"), ("oversample", "0")];
            all.extend(sets.iter().cloned());
            let mut e = eng(&all);
            let v = render(&mut e, &|i| {
                let x = 0.8 * (std::f32::consts::TAU * f0 * i as f32 / SR).sin(); [x, x]
            }, 44100);
            // steady tail, whole seconds = whole cycles at 40/60 Hz
            vals[j] = thd(&v[22050..], f0);
            row += &format!(" {label} {:.3}%", vals[j]);
        }
        println!("{row}");
        assert!(vals[0] < vals[2], "steady should beat fast at {f0}: {vals:?}");
    }
    // 808-style burst, Bass Guard on/off
    for guard in 0..2 {
        let mut e = eng(&[("gain", "10"), ("ceiling", "-1"), ("smoothing", "0.5"),
            ("transient", "20"), ("amount", "0"), ("bass_guard", &guard.to_string()),
            ("oversample", "0")]);
        let v = render(&mut e, &|i| {
            let t = i as f32 / SR;
            let x = 0.95 * (std::f32::consts::TAU * 50.0 * t).sin() * (-t * 3.0).exp();
            [x, x]
        }, 22050);
        println!("808 burst guard={guard}: THD(50 Hz, first 0.5 s) {:.3}% peak {:.4} bassGR {}",
            thd(&v, 50.0), peak(&v), e.get_key("meter_bass_gr").unwrap());
    }
}

#[test]
fn lufs_reference() {
    // -23 dBFS 997 Hz sine, both channels, no gain, no reduction
    let amp = db2lin(-23.0);
    let mut e = eng(&[("gain", "0"), ("ceiling", "0"), ("oversample", "0"),
                      ("bass_guard", "0")]);
    render(&mut e, &|i| {
        let x = amp * (std::f32::consts::TAU * 997.0 * i as f32 / SR).sin(); [x, x]
    }, SR as i64 * 5);
    let mut got = [0.0f32; 3];
    for m in 0..3 {
        e.set_key("lufs_mode", &m.to_string());
        got[m] = e.get_key("meter_lufs").unwrap().parse().unwrap();
    }
    println!("LUFS -23 dBFS 997 Hz stereo: MOM {:.2} SHORT {:.2} INT {:.2} (BS.1770 expectation -23.0)",
        got[0], got[1], got[2]);
    for g in got { assert!((g + 23.0).abs() < 0.6, "{g}"); }
    // silence reads the floor; reset clears holds and INT
    e.set_key("reset_meters", "1");
    assert_eq!(e.get_key("meter_peak").unwrap().parse::<f32>().unwrap(), -60.0);
    assert_eq!(e.get_key("reset_meters").unwrap(), "0");
}

#[test]
fn latency_constant_all_toggles() {
    for tp in 0..2 { for os in 0..2 { for method in 0..3 {
        for guard in 0..2 { for bypass in 0..2 {
            let mut e = eng(&[("gain", "0"), ("ceiling", "0"),
                ("true_peak", &tp.to_string()), ("oversample", &os.to_string()),
                ("method", &method.to_string()), ("bass_guard", &guard.to_string()),
                ("bypass", &bypass.to_string()), ("smoothing", "5")]);
            let v = render(&mut e, &|i| if i == 0 { [0.5, 0.5] } else { [0.0, 0.0] }, 1000);
            let (idx, _) = v.iter().enumerate()
                .max_by(|a, b| a.1[0].abs().partial_cmp(&b.1[0].abs()).unwrap()).unwrap();
            assert_eq!(idx as i64, e.latency(),
                "tp{tp} os{os} m{method} g{guard} by{bypass}: peak at {idx}");
        }}
    }}}
    println!("latency: impulse peak at 300 = reported, 48 toggle combinations (OS FIR pre-ring is linear-phase, peak exact)");
}

#[test]
fn nulls() {
    let nz = noise(11);
    let sig = |i: i64| [0.6 * nz(i), 0.6 * nz(i + 5000)];
    // bypass = delayed dry, exact
    let mut e = eng(&[("gain", "12"), ("bypass", "1")]);
    let lat = e.latency();
    let v = render(&mut e, &sig, 8000);
    for i in lat..8000 {
        assert_eq!(v[i as usize], sig(i - lat), "bypass at {i}");
    }
    // no reduction, OS off = delayed gained, exact (bit-clean)
    let mut e = eng(&[("gain", "0"), ("ceiling", "0"), ("oversample", "0"),
                      ("bass_guard", "0"), ("true_peak", "0")]);
    let small = |i: i64| [0.3 * nz(i), 0.3 * nz(i + 5000)];
    let v = render(&mut e, &small, 8000);
    for i in lat..8000 { assert_eq!(v[i as usize], small(i - lat)); }
    // delta + wet = gained dry
    let sets = [("gain", "10"), ("ceiling", "-2"), ("oversample", "0")];
    let mut a = eng(&sets);
    let wet = render(&mut a, &sig, 8000);
    let mut b = eng(&sets);
    b.set_key("delta", "1");
    for _ in 0..6000 { b.process_f32([0.0, 0.0]); }
    // a also needs the same pre-roll length for identical state
    let mut a = eng(&sets);
    for _ in 0..6000 { a.process_f32([0.0, 0.0]); }
    let wet = render(&mut a, &sig, 8000);
    let _ = wet;
    let del = render(&mut b, &sig, 8000);
    let mut a = eng(&sets);
    for _ in 0..6000 { a.process_f32([0.0, 0.0]); }
    let wet = render(&mut a, &sig, 8000);
    let g = db2lin(10.0);
    let mut worst = 0.0f32;
    for i in lat..8000 {
        for c in 0..2 {
            worst = worst.max((wet[i as usize][c] + del[i as usize][c]
                - sig(i - lat)[c] * g).abs());
        }
    }
    println!("nulls: bypass exact, no-GR exact, delta+wet-gained worst {worst:.2e}");
    assert!(worst < 1e-5);
    // gain match: unreduced signal comes back at dry level
    let mut e = eng(&[("gain", "6"), ("ceiling", "0"), ("oversample", "0"),
                      ("bass_guard", "0"), ("true_peak", "0"), ("gain_match", "1")]);
    let v = render(&mut e, &small, 8000);
    let mut worst = 0.0f32;
    for i in lat..8000 {
        worst = worst.max((v[i as usize][0] - small(i - lat)[0]).abs());
    }
    println!("gain match worst error {worst:.2e}");
    assert!(worst < 1e-5);
}

#[test]
fn chunk_nan_odd_blocks_scope() {
    let mut e = eng(&[("preset", "17"), ("gain", "7.25"), ("smoothing", "3.5"),
                      ("link", "33"), ("scope", "2")]);
    let s = e.get_key("state").unwrap();
    let mut f = Engine::new();
    f.set_key("state", &s);
    assert_eq!(f.get_key("state").unwrap(), s);
    assert_eq!(f.get_key("preset_display").unwrap(), "18  KICK TRACK");
    // NaN/Inf in, finite out, recovers
    let nz = noise(5);
    let v = render(&mut e, &|i| match i % 1000 {
        0 => [f32::NAN, f32::INFINITY],
        1 => [f32::NEG_INFINITY, f32::NAN],
        _ => [0.8 * nz(i), 0.8 * nz(i + 9)],
    }, 22050);
    assert!(v.iter().all(|s| s[0].is_finite() && s[1].is_finite()));
    assert!(peak(&v[11025..]) > 0.3);
    // odd blocks through the FFI = one block
    let input: Vec<i16> = (0..2 * 5000).map(|i| (nz(i) * 20000.0) as i16).collect();
    let run = |chunks: &[usize]| -> Vec<i16> {
        let p = glce_create(std::ptr::null());
        let mut out = vec![0i16; input.len()];
        let (mut at, mut j) = (0usize, 0usize);
        while at < 5000 {
            let n = chunks[j % chunks.len()].min(5000 - at);
            glce_process(p, unsafe { input.as_ptr().add(2 * at) },
                         unsafe { out.as_mut_ptr().add(2 * at) }, n as c_int);
            at += n; j += 1;
        }
        glce_destroy(p);
        out
    };
    assert_eq!(run(&[5000]), run(&[1, 7, 128, 333, 64, 1023]));
    // scope: silence flat, loud signal fills newest columns, 8/s
    let mut e = eng(&[("gain", "14"), ("ceiling", "-1"), ("scope", "1")]);
    assert_eq!(e.get_key("scope_47").unwrap().parse::<f32>().unwrap(), 0.0);
    render(&mut e, &|i| { let x = 0.9 * nz(i); [x, x] }, SR as i64);
    let newest: f32 = e.get_key("scope_47").unwrap().parse().unwrap();
    let oldest: f32 = e.get_key("scope_00").unwrap().parse().unwrap();
    println!("scope after 1 s loud: oldest {oldest:.3} newest {newest:.3} GR {} loss {} dist {}",
        e.get_key("meter_gr").unwrap(), e.get_key("meter_loss").unwrap(),
        e.get_key("meter_dist").unwrap());
    assert!(newest > 0.3 && oldest == 0.0);
}

#[test]
#[ignore]
fn cpu_desk() {
    let nz = noise(21);
    for (label, sets) in [
        ("default OS on", vec![]),
        ("OS off", vec![("oversample", "0")]),
        ("worst: OS+TP+guard+smoothing5+adaptive", vec![
            ("smoothing", "5"), ("method", "1"), ("gain", "18")]),
    ] {
        let mut e = eng(&sets);
        let sig: Vec<[f32; 2]> = (0..44100).map(|i| {
            let t = i as f32 / SR;
            let x = 0.6 * (std::f32::consts::TAU * 50.0 * t).sin() + 0.5 * nz(i);
            [x, x * 0.9]
        }).collect();
        // process CPU time, not wall: the shared VM runs many
        // parallel jobs (load >10 on 1.5 cores when this was written)
        let cpu = || -> f32 {
            let s = std::fs::read_to_string("/proc/self/stat").unwrap();
            let f: Vec<&str> = s.rsplit(") ").next().unwrap().split_whitespace().collect();
            (f[11].parse::<f32>().unwrap() + f[12].parse::<f32>().unwrap()) / 100.0
        };
        let t0 = cpu();
        let mut acc = 0.0f32;
        for _ in 0..20 {
            for s in &sig { acc += e.process_f32(*s)[0]; }
        }
        let used = cpu() - t0;
        println!("CPU {label}: {used:.3} cpu-s for 20 s audio ({:.2}% of one desk core) acc {acc:.1}",
            used / 20.0 * 100.0);
    }
}
