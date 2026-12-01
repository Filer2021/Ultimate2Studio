/* SPDX-License-Identifier: MIT. Synthetic input only; no device access. */
#include "motion.h"
#include <assert.h>
#include <limits.h>
#include <stdio.h>
int main(void) {
  hy_motion_config off = {0}, mouse = {HY_GYRO_MOUSE, 16, 0, 0, 0, 0};
  hy_motion_state s = {0};
  hy_motion_output o;
  uint8_t axes[4] = {128, 128, 128, 128};
  int16_t gyro[3] = {0, 0, 1024};
  unsigned checks = 0;
#define CHECK(c) do { assert(c); checks++; } while (0)
  CHECK(hy_motion_valid(&off) && hy_motion_valid(&mouse));
  hy_motion_update(&s, &off, 0, 1, gyro, axes, 5, &o);
  CHECK(o.reset && !o.mouse[0]);
  /* Hold enters layer 3, release returns to layer 0. */
  hy_motion_update(&s, &mouse, 3, 1, gyro, axes, 5, &o);
  CHECK(o.reset && !o.mouse[0]);
  hy_motion_update(&s, &mouse, 3, 1, gyro, axes, 5, &o);
  CHECK(!o.reset && o.mouse[0] == 5 && !o.mouse[1]);
  hy_motion_update(&s, &off, 0, 1, gyro, axes, 5, &o);
  CHECK(o.reset && !o.mouse[0] && !s.fraction[0]);
  for (unsigned i = 0; i < 100; i++) {
    hy_motion_update(&s, &off, 0, 1, gyro, axes, 5, &o);
    CHECK(!o.reset && !o.mouse[0] && !o.mouse[1]);
  }
  /* Fractional samples integrate equally at 4/5/10 ms, without a catch-up jump. */
  for (unsigned step = 1; step <= 25; step++) {
    s = (hy_motion_state){0};
    int total = 0;
    hy_motion_update(&s, &mouse, 3, 1, gyro, axes, step, &o);
    for (unsigned t = 0; t < 1000; t += step) {
      unsigned dt = t + step > 1000 ? 1000 - t : step;
      hy_motion_update(&s, &mouse, 3, 1, gyro, axes, dt, &o);
      total += o.mouse[0];
    }
    CHECK(total == 1000);
  }
  hy_motion_update(&s, &mouse, 3, 0, gyro, axes, 5, &o);
  CHECK(o.reset && !o.mouse[0]);
  hy_motion_update(&s, &mouse, 3, 1, gyro, axes, 5, &o);
  CHECK(o.reset && !o.mouse[0]);
  mouse.flags = HY_INVERT_X;
  hy_motion_update(&s, &mouse, 3, 1, gyro, axes, 5, &o);
  CHECK(o.mouse[0] == -5);
  mouse.flags = 0;
  mouse.bias_x = 1024;
  hy_motion_update(&s, &mouse, 3, 1, gyro, axes, 5, &o);
  CHECK(!o.mouse[0]);
  mouse.bias_x = 0;
  mouse.noise = 100;
  gyro[2] = 99;
  hy_motion_update(&s, &mouse, 3, 1, gyro, axes, 5, &o);
  CHECK(!o.mouse[0]);
  /* Both stick targets blend with physical input and saturate independently. */
  for (unsigned target = HY_GYRO_LEFT; target <= HY_GYRO_RIGHT; target++) {
    hy_motion_config stick = {target, 255, 0, 0, 0, 0};
    gyro[2] = INT16_MAX;
    gyro[1] = INT16_MIN;
    s = (hy_motion_state){0};
    hy_motion_update(&s, &stick, 0, 1, gyro, axes, 5, &o);
    hy_motion_update(&s, &stick, 0, 1, gyro, axes, 5, &o);
    unsigned i = target == HY_GYRO_LEFT ? 0 : 2;
    CHECK(o.axes[i] == 255 && !o.axes[i + 1]);
    CHECK(o.axes[(i + 2) % 4] == 128 && o.axes[(i + 3) % 4] == 128);
    CHECK(!o.mouse[0] && !o.mouse[1]);
  }
  /* Worst signed bias, gain, noise, orientation and stalled timing: UBSan/ASan. */
  for (unsigned flags = 0; flags < 8; flags++)
    for (unsigned target = 1; target <= 3; target++)
      for (unsigned sign = 0; sign < 8; sign++) {
        mouse = (hy_motion_config){target, 255, 255, flags, INT16_MIN, INT16_MAX};
        for (unsigned a = 0; a < 3; a++)
          gyro[a] = sign & (1u << a) ? INT16_MIN : INT16_MAX;
        s = (hy_motion_state){0};
        hy_motion_update(&s, &mouse, 0, 1, gyro, axes, UINT16_MAX, &o);
        for (unsigned i = 0; i < 100; i++) {
          hy_motion_update(&s, &mouse, 0, 1, gyro, axes, UINT16_MAX, &o);
          CHECK(o.mouse[0] >= -2048 && o.mouse[0] <= 2048);
          CHECK(o.mouse[1] >= -2048 && o.mouse[1] <= 2048);
        }
      }
  mouse.gain = 0;
  CHECK(!hy_motion_valid(&mouse));
  mouse.target = 255;
  CHECK(!hy_motion_valid(&mouse));
  printf("Gyro prototype: %u checks passed; no firmware installation\n", checks);
  return 0;
}
