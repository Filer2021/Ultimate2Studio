/* SPDX-License-Identifier: MIT. Generalized Bluetooth Hybrid mapper.
 */
#ifndef HY_ALPHA_H
#define HY_ALPHA_H
#include <stddef.h>
#include <stdint.h>
#define HA_BUTTONS 30u
#define HA_PROFILES 3u
#define HA_PROFILE_SIZE 128u
#define HA_LEGACY_WIRE_SIZE 394u
#define HA_WIRE_SIZE 781u
#define HA_LIGHT_WIRE_SIZE 1165u
#define HA_TRIGGER_OFFSET 776u
#define HA_RECORD_SIZE (108u + HA_LIGHT_WIRE_SIZE)
#define HA_MARKER 0x48u
#define HA_RAM_ADDRESS 0x00847da0u
#define HA_RAM_RESERVE 448u
#define HA_INIT_MAGIC 0x314159a1u
enum { HA_ORIGINAL, HA_PAD, HA_KEY, HA_MOUSE, HA_OFF, HA_INHERIT };
/* A B X Y LB RB LT RT L3 R3 Minus Plus Star Home Up Down Left Right PR PL L4
 * R4, left stick Up Down Left Right, right stick Up Down Left Right. */
typedef struct {
  uint8_t kind, value, modifiers, reserved;
} ha_binding;
typedef struct {
  /* mode: 0 pad, 1 always mouse, 2 mouse while a physical button is held.
   * 3 inherits Normal (Quick Layer only), 4 vertical scroll wheel.
   * activation: source index + 1; high bit keeps its assigned host output. */
  uint8_t mode, speed, deadzone, activation;
} ha_stick;
typedef struct {
  ha_binding button[30];
  ha_stick stick[2];
} ha_profile;
typedef char
    ha_profile_size_check[sizeof(ha_profile) == HA_PROFILE_SIZE ? 1 : -1];
typedef struct {
  uint32_t blocked;
  uint8_t initialized, profile, enabled, mouse_mask;
} ha_state;
typedef struct {
  uint8_t keyboard[8], buttons, release, axes_off, trigger_force, mouse_mask,
      motion_reset, triggers_off;
  uint32_t pad;
} ha_output;
typedef struct {
  uint8_t keyboard[8], buttons, valid, releasing, available;
  union {
    struct { int16_t pending_x, pending_y, pending_wheel; };
    int16_t pending[3];
  };
} ha_tx;
/* Read-only Bluetooth diagnostics; no keyboard data or bonds. */
typedef struct {
  uint32_t loops, captures, attempts, queued, physical, tick;
  uint8_t ll_state, encryption, app_connected, control, protocol, subscriptions,
      last_result, last_length;
} ha_diagnostics;
typedef struct {
  ha_state mapper;
  ha_tx tx;
  uint8_t legacy_motion_space[4]; /* Plus ABI padding: preserve GATT addresses. */
  uint32_t tick, rumble_tick, magic;
  uint16_t staging_crc;
  uint8_t cccd_pad[2], cccd_key[2], cccd_mouse[2], cccd_bat[2], cccd_service[2];
  uint8_t control, battery, last_battery, active, staging_slot,
      staging_valid;
  uint8_t rumbling, link_ready;
  uint8_t uploaded[16]; /* One bit for each staged profile byte. */
  uint8_t usb_packet[64];
  volatile uint8_t usb_pending;
  uint8_t quick_activation, quick_blocked, quick_dirty;
  uint8_t rumble_left, rumble_right;
  uint8_t light_bank, light_applied, light_theme, light_current;
  uint8_t shared_loaded;
  ha_profile profile;
  /* USB staging and Bluetooth Quick Layer are mutually exclusive. */
  union {
    ha_profile staging;
    ha_profile quick;
  };
  int32_t motion[3]; /* Pointer X/Y and fractional vertical wheel motion. */
} ha_runtime;
typedef char ha_gatt_offsets[(offsetof(ha_runtime, cccd_pad) == 46 &&
                             offsetof(ha_runtime, control) == 56) ? 1 : -1];
typedef char ha_ram_fits[sizeof(ha_runtime) <= HA_RAM_RESERVE ? 1 : -1];
#ifdef HOST_TEST
extern ha_runtime ha_host_runtime;
#define HA (&ha_host_runtime)
#else
#define HA ((ha_runtime *)HA_RAM_ADDRESS)
#endif
typedef int (*ha_notify)(void *, uint8_t, const uint8_t *, unsigned);
void ha_zero(void *, unsigned);
void ha_copy(void *, const void *, unsigned);
uint16_t ha_crc(const uint8_t *, unsigned);
uint16_t ha_crc_step(uint16_t, const uint8_t *, unsigned);
int ha_profile_valid(const ha_profile *);
int ha_quick_valid(const ha_profile *);
int ha_light_valid(const ha_profile *);
void ha_lighting_loop(void);
int ha_active(void);
uint8_t ha_native_transport(void);
int ha_compare(const void *, const void *, unsigned);
void ha_apply_shared(void);
void ha_profile_packet(uint8_t, uint8_t *, uint16_t, void *, uint16_t);
void ha_effective(ha_profile *, const ha_profile *, const ha_profile *, uint8_t,
                  uint8_t);
int ha_profile_for_schema(const ha_profile *, unsigned);
int ha_wire_valid(const uint8_t *);
void ha_wire_default(uint8_t *);
void ha_step(ha_state *, const ha_profile *, uint8_t, uint32_t, uint8_t,
             ha_output *);
void ha_transmit(ha_tx *, const ha_output *, uint8_t, ha_notify, void *);
void ha_motion(ha_runtime *, const ha_profile *, const uint8_t axes[4],
               uint16_t ms, uint8_t mask);
uint32_t ha_physical(uint32_t raw, const uint8_t axes[4],
                     const uint8_t triggers[2]);
void ha_pack(uint8_t report[33], const ha_output *, const uint8_t stock[33],
             const ha_profile *);
void ha_init(void);
void ha_ensure(void);
void ha_reload(void);
void ha_profile_cycle(void);
uint8_t ha_profile_led(void);
int ha_capture(const uint8_t *, unsigned);
int ha_link_ready(uint8_t, uint8_t);
void ha_loop(void);
void ha_usb_service(void);
void ha_usb_detached(void);
int ha_rumble(void *);
int ha_management(const uint8_t *, uint32_t, uint8_t *);
/* Journal functions: zero writes on reads. Save uses old CRC as a
 * compare-and-swap. */
uint16_t ha_get_profile(unsigned, ha_profile *);
uint16_t ha_current_crc(void);
int ha_save_profile(unsigned, uint16_t, const ha_profile *);
int ha_save_initial(unsigned, uint16_t);
uint8_t ha_initial(void);
uint8_t ha_get_quick(unsigned);
int ha_save_quick(unsigned, uint16_t, uint8_t);
#define HA_REPORT_MAP_SIZE 113u
#define HA_AUX_MAP_SIZE 98u
extern const uint8_t ha_aux_map[HA_AUX_MAP_SIZE];
extern const uint8_t ha_report_map[HA_REPORT_MAP_SIZE];
#define HA_PAD_HANDLE 0x1bu
#define HA_KEY_HANDLE 0x29u
#define HA_MOUSE_HANDLE 0x2du
#endif
