/* SPDX-License-Identifier: MIT. Offline motion-routing prototype, not flashed. */
#ifndef HY_MOTION_H
#define HY_MOTION_H
#include <stdint.h>
enum { HY_GYRO_OFF, HY_GYRO_MOUSE, HY_GYRO_LEFT, HY_GYRO_RIGHT };
enum { HY_INVERT_X = 1, HY_INVERT_Y = 2, HY_USE_ROLL = 4 };
typedef struct {
  uint8_t target, gain, noise, flags;
  int16_t bias_x, bias_y;
} hy_motion_config;
typedef struct {
  int32_t fraction[2];
  uint8_t initialized, layer, active;
} hy_motion_state;
typedef struct {
  int16_t mouse[2];
  uint8_t axes[4], reset;
} hy_motion_output;
int hy_motion_valid(const hy_motion_config *);
/* Input follows the community stock_get_imu frame: X=USB, Y=left, Z=up.
 * The assumed 16.384 gyro counts/(degree/second), bias calibration and axis
 * orientation still need physical qualification; host tests prove the math.
 * Caller chooses Normal/Quick config and clears queued mouse deltas on reset.
 * enabled must include link-ready and gyro availability, not just the hold. */
void hy_motion_update(hy_motion_state *, const hy_motion_config *, uint8_t layer,
                      uint8_t enabled, const int16_t gyro[3],
                      const uint8_t axes[4], uint16_t elapsed_ms,
                      hy_motion_output *);
#endif
