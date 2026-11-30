/* SPDX-License-Identifier: MIT
 * Transport-independent Hybrid prototype. No MMIO, allocation or flash writes.
 */
#ifndef U2_HYBRID_H
#define U2_HYBRID_H
#include <stdint.h>

#define HY_PROFILES 3u
#define HY_BUTTONS 4u /* Bit/index order: L4, R4, PL, PR. Adapter supplies physical state. */
#define HY_CONFIG_SIZE 58u
#define HY_KEYBOARD_ID 6u
#define HY_MOUSE_ID 7u

enum { HY_GAMEPAD, HY_KEY, HY_MOUSE, HY_DISABLED };
typedef struct { uint8_t kind, value, modifiers, reserved; } hy_binding;
typedef struct { uint8_t initial_profile; hy_binding bindings[3][4]; } hy_config;
typedef struct { uint8_t initialized, enabled, profile, blocked; } hy_state;
typedef struct {
    uint8_t keyboard[8]; /* Modifier, reserved zero, up to six deduplicated HID usages. */
    uint8_t mouse[4]; /* Buttons, relative X/Y/wheel. Motion remains zero in this milestone. */
    uint8_t consumed; /* Physical extras to suppress BEFORE stock gamepad remapping. */
    uint8_t release; /* Queue an all-up barrier before accepting a new profile/mode. */
} hy_output;
typedef struct {
    uint8_t keyboard[8], mouse[4], valid, releasing;
} hy_tx;
typedef struct { uint32_t since; uint8_t raw, stable, initialized; } hy_profile_button;

/* Notification payload excludes Report ID for BLE HOGP. Zero means queued. */
typedef int (*hy_notify)(void *ctx, uint8_t report_id, const uint8_t *data, unsigned size);
int hy_valid(const hy_config *config);
int hy_decode(hy_config *config, const uint8_t *record, unsigned size);
int hy_encode(const hy_config *config, uint8_t record[HY_CONFIG_SIZE]);
/* Use only a validated config, held immutable until state is reset to zero. */
void hy_step(hy_state *state, const hy_config *config, uint8_t profile,
             uint8_t physical_extras, uint8_t enabled, hy_output *output);
void hy_tx_reset(hy_tx *tx);
void hy_transmit(hy_tx *tx, const hy_output *output, hy_notify notify, void *ctx);
/* Caller samples the real button. Returns 1 once after a debounced rising edge. */
int hy_profile_pressed(hy_profile_button *button, uint8_t down, uint32_t milliseconds);

extern const uint8_t hy_report_map[];
extern const unsigned hy_report_map_size;
#endif
