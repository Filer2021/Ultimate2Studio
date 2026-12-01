/* SPDX-License-Identifier: MIT. Integer-only, bounded relative gyro routing. */
#include "motion.h"
int hy_motion_valid(const hy_motion_config *c) {
  return c->target <= HY_GYRO_RIGHT && !(c->flags & ~7u) &&
         (!c->target || c->gain);
}
void hy_motion_update(hy_motion_state *s, const hy_motion_config *c,
                      uint8_t layer, uint8_t enabled, const int16_t gyro[3],
                      const uint8_t axes[4], uint16_t ms, hy_motion_output *o) {
  for (unsigned i = 0; i < 4; i++)
    o->axes[i] = axes[i];
  o->mouse[0] = o->mouse[1] = o->reset = 0;
  uint8_t active = enabled && hy_motion_valid(c) ? c->target : 0;
  if (!s->initialized || s->layer != layer || s->active != active) {
    s->initialized = 1;
    s->layer = layer;
    s->active = active;
    s->fraction[0] = s->fraction[1] = 0;
    o->reset = 1;
    return; /* Transition barrier: no old-layer or reconnect motion. */
  }
  if (!active)
    return;
  if (ms > 25)
    ms = 25;
  for (unsigned a = 0; a < 2; a++) {
    int32_t value = (int32_t)gyro[a ? 1 : (c->flags & HY_USE_ROLL ? 0 : 2)] -
                    (a ? c->bias_y : c->bias_x);
    int sign = value < 0 ? -1 : 1;
    if (value < 0)
      value = -value;
    value = value <= c->noise ? 0 : value - c->noise;
    if (c->flags & (1u << a))
      sign = -sign;
    value *= sign * (int)c->gain;
    if (c->target == HY_GYRO_MOUSE) {
      s->fraction[a] += value * ms;
      int32_t delta = s->fraction[a] / 16384;
      s->fraction[a] -= delta * 16384;
      o->mouse[a] = delta > 2048 ? 2048 : delta < -2048 ? -2048 : (int16_t)delta;
    } else {
      unsigned index = (c->target == HY_GYRO_LEFT ? 0 : 2) + a;
      int32_t result = (int32_t)axes[index] + value / 512;
      o->axes[index] = result < 0 ? 0 : result > 255 ? 255 : (uint8_t)result;
    }
  }
}
