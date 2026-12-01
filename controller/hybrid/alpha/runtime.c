/* SPDX-License-Identifier: MIT */
#include "alpha.h"
#include "s2_state.h"
extern int stock_input_report(void);
extern int stock_gatt_notify(uint16_t, uint16_t, const uint8_t *, int);
extern void stock_set_rumble(uint8_t, uint8_t, uint8_t);
extern int elite_decode_rumble(const uint8_t *, uint8_t *);
extern uint8_t stock_get_battery_pct(void), stock_profile_led_slot(void);
extern void stock_profile_cycle(void);
extern uint8_t stock_is_non_ble(void);
#ifdef HOST_TEST
extern uint32_t ha_host_raw, ha_host_tick;
extern uint8_t ha_host_ll_state, ha_host_encryption, ha_host_usb;
extern uint32_t ha_host_connected;
#define RAW ha_host_raw
#define TICK ha_host_tick
#define LL_STATE ha_host_ll_state
#define ENCRYPTION ha_host_encryption
#define APP_CONNECTED ha_host_connected
#define USB_ACTIVE ha_host_usb
#else
#define RAW (*(volatile uint32_t *)0x00845fe8u)
#define TICK (*(volatile uint32_t *)0x00800740u)
/* Stock blc_ll_getCurrentState at 0x15744 loads 0x844954 + 13.
 * 0x84495f is NOT that field. BLS_LINK_STATE_CONN is bit 3. */
#define LL_STATE (*(volatile uint8_t *)0x00844961u)
#define ENCRYPTION (*(volatile uint8_t *)0x00844c3du)
#define APP_CONNECTED (*(volatile uint32_t *)0x0084445cu)
#define USB_ACTIVE (*(volatile uint8_t *)0x00846524u)
#endif
int ha_link_ready(uint8_t state, uint8_t encryption) {
  return (state & 8u) != 0 && encryption == 5u;
}
#define READY ha_link_ready(LL_STATE, ENCRYPTION)
static void diagnostic_snapshot(void) {
  ha_diagnostics *d = &HA->diagnostics;
  d->ll_state = LL_STATE;
  d->encryption = ENCRYPTION;
  d->app_connected = APP_CONNECTED != 0;
  d->control = HA->control;
  d->protocol = HA->protocol;
  d->subscriptions = (HA->cccd_pad[0] & 1u) | ((HA->cccd_key[0] & 1u) << 1) |
                     ((HA->cccd_mouse[0] & 1u) << 2);
  d->tick = TICK;
}
static int send(uint16_t handle, const uint8_t *data, int n) {
  HA->diagnostics.attempts++;
  int rc = stock_gatt_notify(0x40, handle, data, n);
  HA->diagnostics.last_result = (uint8_t)rc;
  if (rc == 0)
    HA->diagnostics.queued++;
  return rc;
}
void ha_reload(void) {
  ha_get_profile(HA->active, &HA->profile);
  ha_get_profile(HA->active + 3, &HA->quick);
  HA->quick_activation = ha_get_quick(HA->active);
  HA->quick_blocked = 1;
  HA->quick_dirty = 0;
  ha_zero(&HA->mapper, sizeof(HA->mapper));
  ha_zero(&HA->tx, sizeof(HA->tx));
  HA->motion[0] = HA->motion[1] = 0;
  HA->tick = TICK;
}
void ha_init(void) {
  ha_zero(HA, sizeof(*HA));
  HA->magic = HA_INIT_MAGIC;
  HA->control = 1;
  HA->protocol = 1;
  HA->active = ha_initial();
  HA->battery = stock_get_battery_pct();
  HA->last_battery = 255;
  ha_reload();
}
void ha_ensure(void) {
  if (HA->magic != HA_INIT_MAGIC)
    ha_init();
}
static int active(void) {
  return !S2_STOCK_BT && !stock_is_non_ble() && !USB_ACTIVE;
}
void ha_profile_cycle(void) {
  if (active()) {
    HA->active = (HA->active + 1) % 3;
    ha_reload();
  } else
    stock_profile_cycle();
}
uint8_t ha_profile_led(void) {
  return active() ? HA->active : stock_profile_led_slot();
}
static int notify(void *ctx, uint8_t id, const uint8_t *data, unsigned n) {
  (void)ctx;
  if (id == 6) {
    uint8_t wire[9];
    wire[1] = wire[2] = 0;
    wire[0] = data[0];
    ha_copy(wire + 3, data + 2, 6);
    return send(HA_KEY_HANDLE, wire, 9);
  }
  return send(HA_MOUSE_HANDLE, data, (int)n);
}
int ha_capture(const uint8_t *stock, unsigned n) {
  HA->diagnostics.captures++;
  HA->diagnostics.last_length = (uint8_t)n;
  diagnostic_snapshot();
  if (n != 33)
    return 0;
  if (HA->quick_dirty)
    ha_reload();
  uint8_t ready = READY && HA->control == 1 && HA->protocol == 1;
  if (ready != HA->link_ready) {
    HA->link_ready = ready;
    ha_reload();
  }
  uint8_t axes[4], tr[2] = {stock[6], stock[5]};
  ha_copy(axes, stock + 1, 4);
  ha_output out;
  HA->diagnostics.physical = ha_physical(RAW, axes, tr);
  unsigned source = HA->quick_activation & 0x7f;
  uint32_t trigger = source ? 1u << (source - 1) : 0;
  if (!(HA->diagnostics.physical & trigger))
    HA->quick_blocked = 0;
  uint8_t quick =
      ready && !HA->quick_blocked && (HA->diagnostics.physical & trigger) != 0;
  ha_profile effective;
  ha_effective(&effective, &HA->profile, &HA->quick, HA->quick_activation,
               quick);
  ha_step(&HA->mapper, &effective, HA->active + (quick ? 3 : 0),
          HA->diagnostics.physical, ready, &out);
  if (quick)
    HA->mapper.blocked &= ~trigger;
  if (out.motion_reset || out.release) {
    HA->motion[0] = HA->motion[1] = 0;
    HA->tx.pending_x = HA->tx.pending_y = 0;
  }
  uint32_t now = TICK;
  uint32_t elapsed = (now - HA->tick) / 16000u;
  if (elapsed) {
    HA->tick += elapsed * 16000u; /* Retain fractional milliseconds. */
    if (ready && !out.release && !out.motion_reset)
      ha_motion(HA, &effective, axes, elapsed > 25 ? 25 : (uint16_t)elapsed,
                out.mouse_mask);
  }
  if (!ready)
    return 0;
  uint8_t available =
      ((HA->cccd_key[0] & 1) ? 1 : 0) | ((HA->cccd_mouse[0] & 1) ? 2 : 0);
  int result = 0;
  if (HA->cccd_pad[0] & 1) {
    uint8_t report[33];
    ha_pack(report, &out, stock, &effective);
    report[13] = (stock[13] & 0x80) | HA->battery;
    result = send(HA_PAD_HANDLE, report, 33);
  }
  /* SDL probes the first packet for native capabilities. Send the native
   * gamepad first; keyboard Report 6 is padded to avoid its legacy 9B path. */
  ha_transmit(&HA->tx, &out, available, notify, 0);
  return result;
}
int sw1_send_input_report(void) { return stock_input_report(); }
void sw1_flush_pending_replies(void) {
} /* No console response protocol in Hybrid. */
void sw1_on_ble_connect(void) { ha_init(); }
void sw1_on_ble_disconnect(void) {
  stock_set_rumble(0, 0, 0);
  ha_init();
}
void sw1_notify_battery(void) {
  HA->battery = stock_get_battery_pct();
  if (HA->battery > 100)
    HA->battery = 100;
  if (READY && (HA->cccd_bat[0] & 1) && HA->battery != HA->last_battery &&
      !send(0x11, &HA->battery, 1))
    HA->last_battery = HA->battery;
}
int ha_rumble(void *packet) {
  const uint8_t *p = packet;
  uint8_t motors[2];
  if (HA->magic != HA_INIT_MAGIC || !READY)
    return 0;
  if (S2_STOCK_BT >= S2_BT_ELITE_LATCH) {
    if (!elite_decode_rumble(p, motors))
      return 0;
  } else {
    if (p[2] != 7 || p[3])
      return 0;
    motors[0] = p[9];
    motors[1] = p[10];
  }
  HA->rumble_left = motors[0];
  HA->rumble_right = motors[1];
  HA->rumbling =
      2; /* ATT callback queues; motor work happens in the main loop. */
  return 0;
}
void ha_loop(void) {
  HA->diagnostics.loops++;
  diagnostic_snapshot();
  if (HA->rumbling == 2) {
    stock_set_rumble(HA->rumble_left, HA->rumble_right, 0);
    HA->rumbling = 1;
    HA->rumble_tick = TICK;
  }
  if (HA->rumbling && (uint32_t)(TICK - HA->rumble_tick) > 16000000u) {
    stock_set_rumble(0, 0, 0);
    HA->rumbling = 0;
  }
}
int s2_l2cap_rx_tap(uint16_t conn, uint8_t *raw) {
  extern int stock_l2cap_rx(uint16_t, uint8_t *);
  return stock_l2cap_rx(conn, raw);
}
