/* Glass Ceiling — Open MPC engine shim. The plugin is a Rust static
 * library (engine/); this file adapts its C ABI to the mpc_engine()
 * contract in wrapper/engine.h. An effect: process(), not render(). */
#include "engine.h"
#include <stddef.h>

extern void *glce_create(const char *data_dir);
extern void glce_destroy(void *inst);
extern void glce_midi(void *inst, const uint8_t *msg, int len);
extern void glce_set_param(void *inst, const char *key, const char *val);
extern int glce_get_param(void *inst, const char *key, char *buf, int buf_len);
extern void glce_process(void *inst, const int16_t *in_lr, int16_t *out_lr, int frames);

static const mpc_engine_t GLASS_CEILING_ENGINE = {
    glce_create,
    glce_destroy,
    glce_midi, /* no-op: the wrapper calls midi unconditionally */
    glce_set_param,
    glce_get_param,
    NULL, /* render: an effect, not an instrument */
    glce_process,
    NULL, /* song_pos: not needed */
};

const mpc_engine_t *mpc_engine(void) { return &GLASS_CEILING_ENGINE; }
