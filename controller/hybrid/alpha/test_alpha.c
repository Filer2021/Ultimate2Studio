/* SPDX-License-Identifier: MIT. Real mapper, GATT, transport and journal,
 * simulated IO. */
#include "alpha.h"
#include "management.h"
#include "s2_state.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
/* Include the actual prepared journal so tests can also verify its v6 prefix.
 */
#include "sw1_proto.c"
ha_runtime ha_host_runtime;
uint8_t ha_host_shared_record[1592] __attribute__((aligned(4)));
uint8_t ha_host_shared_runtime[344] __attribute__((aligned(4)));
static uint8_t saved_windows[1592] __attribute__((aligned(4)));
static unsigned model_tuning, windows_reads;
void stock_profile_apply(void);
void stock_windows_read(void *p, unsigned n) {
  assert(p == ha_host_shared_record && n == 1592);
  windows_reads++;
  if (model_tuning) memcpy(p, saved_windows, n);
}
uint32_t ha_host_raw, ha_host_tick;
uint8_t ha_host_ll_state, ha_host_encryption, ha_host_usb, ha_host_latch,
    host_usb_dinput;
uint32_t ha_host_connected;
uint8_t ha_host_cabled;
uint16_t ha_host_stock_bank;
uint8_t ha_host_usb_state;
uint8_t ha_host_uart_busy;
uint16_t ha_host_stock_slot = 3;
static uint8_t lighting_packet[164], lighting_theme;
static unsigned lighting_packets, lighting_themes;
static unsigned profile_loads;
static uint8_t flash[2][HA_RECORD_SIZE];
static int budget = -1, writes, erases;
static unsigned programmed, checks, notifies, motor_calls;
static uint16_t last_handle, first_handle;
static uint8_t pad_body[38];
static uint8_t last_body[64], motors[2], battery_pct = 81;
static int fail_report;
static int usb_busy;
#define CHECK(x)                                                               \
  do {                                                                         \
    assert(x);                                                                 \
    checks++;                                                                  \
  } while (0)
static uint8_t *record(uint32_t addr, unsigned n) {
  unsigned slot = addr >= 0x2c000u;
  uint32_t base = slot ? 0x2c000u : 0x2b000u;
  CHECK(addr >= base && addr + n <= base + HA_RECORD_SIZE);
  return flash[slot] + addr - base;
}
void host_flash_read(uint32_t a, uint32_t n, uint8_t *p) {
  memcpy(p, record(a, n), n);
}
void host_flash_erase(uint32_t a) {
  CHECK(a == 0x2b000u || a == 0x2c000u);
  memset(record(a, HA_RECORD_SIZE), 255, HA_RECORD_SIZE);
  erases++;
  programmed = 0;
}
void host_flash_write(uint32_t a, uint32_t n, const uint8_t *p) {
  CHECK(n <= 128 && ((a & 255) + n) <= 256);
  if (n && (a & 4095) == 0)
    CHECK(programmed >= (flash[a >= 0x2c000u][112] == 5 ? HA_LIGHT_WIRE_SIZE
                         : flash[a >= 0x2c000u][112] == 4
                             ? HA_WIRE_SIZE
                             : HA_LEGACY_WIRE_SIZE));
  unsigned actual = n;
  if (budget >= 0 && (unsigned)budget < actual)
    actual = (unsigned)budget;
  if (budget >= 0)
    budget -= (int)actual;
  uint8_t *dest = record(a, n);
  for (unsigned i = 0; i < actual; i++)
    dest[i] &= p[i];
  programmed += n;
  writes++;
}
uint8_t stock_is_non_ble(void) { return ha_host_usb; }
extern uint8_t ha_profile_transport(void);
void stock_profile_load(void) {
  ha_host_stock_bank = ha_profile_transport() ? 3 : 1;
  profile_loads++;
  if (model_tuning && ha_host_stock_bank == 3) {
    stock_windows_read(ha_host_shared_record, 1592);
    stock_profile_apply();
  }
}
uint8_t stock_profile_led_slot(void) {
  if (model_tuning) {
    uint16_t slot;
    memcpy(&slot, ha_host_shared_record + 18, 2);
    return slot < 3 ? slot : 6;
  }
  return ha_host_stock_slot < 3 ? ha_host_stock_slot : 6;
}
void stock_profile_cycle(void) { checks++; }
int stock_input_report(void) { return 0; }
int stock_l2cap_rx(uint16_t c, uint8_t *p) {
  (void)c;
  (void)p;
  return 0;
}
uint8_t stock_get_battery_pct(void) { return battery_pct; }
void stock_set_rumble(uint8_t l, uint8_t r, uint8_t d) {
  (void)d;
  motors[0] = l;
  motors[1] = r;
  motor_calls++;
}
int stock_gatt_notify(uint16_t c, uint16_t h, const uint8_t *p, int n) {
  CHECK(c == 0x40 && n <= 64);
  if (fail_report > 0) {
    fail_report--;
    return 0x81;
  }
  if (!notifies)
    first_handle = h;
  if (h == HA_PAD_HANDLE) {
    CHECK(n == 38);
    memcpy(pad_body, p, 38);
  }
  if (h == HA_KEY_HANDLE)
    CHECK(n == 9 && !p[1] && !p[2]);
  last_handle = h;
  memcpy(last_body, p, (size_t)n);
  notifies++;
  return 0;
}
static int queue(void *ctx, uint8_t report, const uint8_t *p, unsigned n) {
  (void)ctx;
  return stock_gatt_notify(0x40, report, p, (int)n);
}
static uint8_t usb_report[64];
int stock_usb_config_send(const uint8_t *p, uint32_t n, uint8_t id) {
  CHECK(n == 63 && id == 2);
  if (usb_busy)
    return 0;
  usb_report[0] = id;
  memcpy(usb_report + 1, p, n);
  return 1;
}
int stock_usb_ep4_send(const uint8_t *p, uint32_t n, uint8_t id) {
  return stock_usb_config_send(p, n, id);
}
void stock_usb_aux_out(const uint8_t *p, uint32_t n) {
  (void)p;
  (void)n;
}
int studio_usb_out(const uint8_t *, uint32_t);
void stock_noop(void) {}
void stock_uart_command(uint8_t cmd, const uint8_t *p, uint16_t n,
                        void *callback, uint16_t wait) {
  (void)callback;
  (void)wait;
  ha_host_uart_busy = cmd;
  if (cmd == 16) {
    CHECK(n == 164);
    memcpy(lighting_packet, p, n);
    lighting_packets++;
  } else if (cmd == 27) {
    CHECK(n == 0 && callback);
    uint8_t current = lighting_theme ? lighting_theme : 2;
    ((void (*)(const uint8_t *))callback)(&current);
    ha_host_uart_busy = 0;
  } else {
    CHECK(cmd == 25 && n == 1);
    lighting_theme = *p;
    lighting_themes++;
  }
}
void stock_profile_apply(void) {
  uint8_t p[164];
  memset(p, 0xa5, sizeof(p));
  if (model_tuning) {
    unsigned s = stock_profile_led_slot();
    CHECK(s < 3);
    memcpy(ha_host_shared_runtime, ha_host_shared_record + 224 + 92 * s, 92);
    memcpy(ha_host_shared_runtime + 92, ha_host_shared_record + 152 + 8 * s, 8);
    memcpy(ha_host_shared_runtime + 100, ha_host_shared_record + 176 + 8 * s, 8);
    memcpy(ha_host_shared_runtime + 108, ha_host_shared_record + 116 + 12 * s, 12);
    memcpy(ha_host_shared_runtime + 120, ha_host_shared_record + 200 + 8 * s, 8);
    memcpy(ha_host_shared_runtime + 128, ha_host_shared_record + 500 + 216 * s, 216);
    memcpy(p, ha_host_shared_runtime + 92, 16);
    memcpy(p + 16, ha_host_shared_runtime + 120, 8);
    memcpy(p + 24, ha_host_shared_record + 1172 + 12 * s, 12);
  }
  ha_profile_packet(16, p, sizeof(p), 0, 400);
}

static void journal_tests(void) {
  memset(flash, 255, sizeof(flash));
  ha_profile base, quick;
  uint16_t crc = ha_get_profile(0, &base);
  CHECK(!writes && ha_profile_valid(&base) && base.button[20].value == 0x29);
  ha_get_profile(3, &quick);
  CHECK(ha_quick_valid(&quick) && quick.button[20].kind == HA_INHERIT);
  CHECK(!ha_get_quick(0) && ha_initial() == 0);
  base.button[0] = (ha_binding){HA_KEY, 4, 0, 0};
  CHECK(ha_save_profile(0, crc, &base) == 1);
  uint8_t rec[HA_RECORD_SIZE];
  uint32_t latest = s2_bond_latest(rec);
  CHECK(latest && ha_flash_valid(latest, rec));
  host_flash_read(latest, HA_RECORD_SIZE, rec);
  CHECK(rec[112] == 5 && ha_flash_valid(latest, rec));
  /* Exact schema-3 source, all bonds/MAC generations nonzero. */
  uint8_t legacy[HA_RECORD_SIZE];
  ha_copy(legacy, rec, sizeof(legacy));
  for (unsigned i = 4; i < 26; i++)
    legacy[i] = (uint8_t)(i + 9);
  for (unsigned i = 32; i < 38; i++)
    legacy[i] = (uint8_t)(i + 2);
  for (unsigned i = 42; i < 108; i++)
    legacy[i] = (uint8_t)(i + 11);
  legacy[39] = 15;
  legacy[112] = 3;
  uint16_t c = s2_bond_crc(legacy);
  legacy[28] = (uint8_t)c;
  legacy[29] = (uint8_t)(c >> 8);
  c = ha_crc(legacy + 108, 392);
  legacy[500] = (uint8_t)c;
  legacy[501] = (uint8_t)(c >> 8);
  ha_zero(legacy + 502, sizeof(legacy) - 502);
  memset(flash, 255, sizeof(flash));
  ha_copy(flash[0], legacy, 502);
  int before = writes;
  CHECK(ha_get_profile(0, &base) == c && base.button[0].value == 4 &&
        writes == before);
  ha_get_profile(3, &quick);
  CHECK(quick.button[20].kind == HA_INHERIT && !ha_get_quick(0));
  CHECK(ha_save_profile(0, c, &base) == 1 && writes == before);
  quick.button[20] = (ha_binding){HA_MOUSE, 1, 0, 0};
  quick.button[21] = (ha_binding){HA_MOUSE, 2, 0, 0};
  quick.stick[0] = (ha_stick){1, 50, 5, 0};
  CHECK(ha_save_profile(3, c, &quick) == 1);
  latest = s2_bond_latest(rec);
  host_flash_read(latest, HA_RECORD_SIZE, rec);
  CHECK(rec[112] == 5 && !memcmp(rec + 4, legacy + 4, 22) &&
        !memcmp(rec + 32, legacy + 32, 6) &&
        !memcmp(rec + 42, legacy + 42, 66));
  crc = ha_get_profile(3, &base);
  CHECK(!memcmp(&base, &quick, 128));
  CHECK(ha_save_quick(0, crc, 20) == 1 && ha_get_quick(0) == 20);
  CHECK(ha_save_quick(0, crc, 21) == -1);
  CHECK(ha_save_quick(0, 0, 128) == 0 && ha_save_quick(3, 0, 20) == 0);
  s2_bt_boot_t boot;
  s2_cfg_load_bt(&boot);
  boot.cfg ^= 2;
  CHECK(s2_cfg_save_bt(&boot, 0) == 1);
  ha_get_profile(3, &base);
  CHECK(!memcmp(&base, &quick, 128) && ha_get_quick(0) == 20);
  /* Each interruption in streamed schema-3 -> schema-4 programming. */
  for (int cut = 0; cut <= (int)HA_RECORD_SIZE; cut++) {
    memset(flash, 255, sizeof(flash));
    ha_copy(flash[0], legacy, 502);
    budget = cut;
    int ok = ha_save_profile(3, c, &quick);
    budget = -1;
    ha_profile actual;
    ha_get_profile(3, &actual);
    CHECK(ok == (cut == HA_RECORD_SIZE));
    CHECK(cut == HA_RECORD_SIZE ? !memcmp(&actual, &quick, 128)
                                : actual.button[20].kind == HA_INHERIT);
    CHECK(!memcmp(flash[0], legacy, 502));
  }
  crc = ha_get_profile(0, &base);
  CHECK(ha_save_quick(0, crc, 20) == 1);
  for (unsigned i = 0; i < 260; i++) {
    crc = ha_get_profile(0, &base);
    unsigned initial = (ha_initial() + 1) % 3;
    CHECK(ha_save_initial(initial, crc) == 1 && ha_initial() == initial &&
          ha_get_quick(0) == 20);
  }
}
static void mapper_tests(void) {
  uint8_t wire[HA_WIRE_SIZE];
  ha_wire_default(wire);
  CHECK(ha_wire_valid(wire));
  ha_profile p;
  memcpy(&p, wire + 8, 128);
  ha_state s = {0};
  ha_output o;
  ha_step(&s, &p, 0, 0, 1, &o);
  for (unsigned i = 0; i < 30; i++) {
    ha_profile q = p;
    q.button[i] = (ha_binding){HA_KEY, 0x29, 0, 0};
    ha_step(&s, &q, 0, 1u << i, 1, &o);
    CHECK(o.keyboard[2] == 0x29 && !(o.pad & (1u << i)));
    ha_step(&s, &q, 0, 0, 1, &o);
    CHECK(o.keyboard[2] == 0);
  }
  for (unsigned i = 0; i < 7; i++)
    p.button[i] = (ha_binding){HA_KEY, (uint8_t)(4 + i), 0, 0};
  ha_step(&s, &p, 0, 127, 1, &o);
  for (unsigned i = 2; i < 8; i++)
    CHECK(o.keyboard[i] == 1);
  p.button[6] = (ha_binding){HA_KEY, 4, 0, 0};
  ha_step(&s, &p, 0, 127, 1, &o);
  CHECK(o.keyboard[2] == 4 && o.keyboard[7] == 9);
  p.button[0] = (ha_binding){HA_KEY, 0xe1, 0, 0};
  ha_step(&s, &p, 0, 1, 1, &o);
  CHECK(o.keyboard[0] == 2 && o.keyboard[2] == 0);
  memcpy(&p, wire + 8, 128);
  p.button[0] = (ha_binding){HA_PAD, 1, 0, 0};
  ha_step(&s, &p, 0, 1, 1, &o);
  CHECK(o.pad == 2);
  uint8_t stock[33] = {0};
  memset(stock + 1, 128, 4);
  stock[5] = 100;
  stock[6] = 200;
  uint8_t report[38];
  ha_pack(report, &o, stock, &p);
  CHECK(report[7] == 2 && report[6] == 200);
  p.button[20] = (ha_binding){HA_KEY, 0x29, 0, 0};
  ha_step(&s, &p, 0, (1u << 20) | 1, 1, &o);
  CHECK(o.keyboard[2] == 0x29 &&
        o.pad == 2); /* Physical A survives L4 keyboard-only. */
  ha_step(&s, &p, 1, (1u << 20) | 1, 1, &o);
  CHECK(o.release && o.pad == 0 && !o.keyboard[2]);
  ha_step(&s, &p, 1, (1u << 20) | 1, 1, &o);
  CHECK(!o.keyboard[2]);
  ha_step(&s, &p, 1, 0, 1, &o);
  ha_step(&s, &p, 1, 1u << 20, 1, &o);
  CHECK(o.keyboard[2] == 0x29);
  uint8_t axes[4] = {128, 128, 128, 128}, tr[2] = {0, 0};
  CHECK(ha_physical(1u << 13, axes, tr) == 1);
  axes[1] = 0;
  CHECK(ha_physical(0, axes, tr) == (1u << 22));
  p.stick[1].mode = 1;
  ha_step(&s, &p, 1, 0, 1, &o);
  CHECK((o.axes_off & 12) == 12);
  ha_pack(report, &o, stock, &p);
  CHECK(report[3] == 128 && report[4] == 128);
  ha_tx tx = {0};
  ha_zero(&o, sizeof(o));
  o.keyboard[2] = 0x29;
  ha_transmit(&tx, &o, 1, queue, 0);
  CHECK(tx.releasing == 0); /* Mouse not subscribed does not block keys. */
  ha_transmit(&tx, &o, 1, queue, 0);
  CHECK(last_handle == 6 && last_body[2] == 0x29);
  o.release = 1;
  fail_report = 2;
  ha_transmit(&tx, &o, 1, queue, 0);
  CHECK(tx.releasing == 1);
  o.release = 0;
  o.keyboard[2] = 4;
  ha_transmit(&tx, &o, 1, queue, 0);
  CHECK(tx.releasing == 1);
  ha_transmit(&tx, &o, 1, queue, 0);
  CHECK(last_body[2] == 0 && tx.releasing == 0);
  ha_transmit(&tx, &o, 1, queue, 0);
  CHECK(last_body[2] == 4);
  ha_transmit(&tx, &o, 3, queue, 0);
  tx.pending_x = 10;
  fail_report = 1;
  ha_transmit(&tx, &o, 3, queue, 0);
  CHECK(tx.pending_x == 10);
  ha_transmit(&tx, &o, 3, queue, 0);
  CHECK(tx.pending_x == 0 && last_handle == 7 && last_body[1] == 10);
  tx.pending_x = 10;
  ha_transmit(&tx, &o, 3, queue, 0);
  CHECK(last_body[1] == 10 && tx.pending_x == 0);
  ha_zero(HA, sizeof(*HA));
  HA->profile = p;
  axes[2] = 255;
  ha_motion(HA, &HA->profile, axes, 25, 2);
  CHECK(HA->tx.pending_x > 0);
}
static void conditional_mouse_tests(void) {
  uint8_t wire[HA_WIRE_SIZE], stock[33] = {0}, report[38];
  ha_wire_default(wire);
  ha_profile p;
  memcpy(&p, wire + 8, 128);
  CHECK(ha_profile_for_schema(&p, 2) && ha_profile_for_schema(&p, 3));
  wire[4] = 2;
  uint16_t crc = ha_crc(wire, 392);
  wire[392] = (uint8_t)crc;
  wire[393] = (uint8_t)(crc >> 8);
  CHECK(ha_wire_valid(wire));
  for (unsigned side = 0; side < 2; side++) {
    for (unsigned button = 0; button < 22; button++) {
      ha_profile q = p;
      q.stick[side] = (ha_stick){2, 255, 15, (uint8_t)(button + 1)};
      CHECK(ha_profile_valid(&q) && !ha_profile_for_schema(&q, 2));
      ha_state s = {0};
      ha_output o;
      ha_step(&s, &q, 0, 0, 1, &o);
      CHECK(!o.mouse_mask && !(o.axes_off & (3u << (side * 2))));
      ha_step(&s, &q, 0, 1u << button, 1, &o);
      CHECK(o.mouse_mask == (1u << side) && o.motion_reset && !o.pad &&
            !o.keyboard[2]);
      CHECK((o.axes_off & (3u << (side * 2))) == (3u << (side * 2)));
      memset(stock + 1, 255, 4);
      stock[5] = stock[6] = 255;
      ha_pack(report, &o, stock, &q);
      CHECK(report[1 + side * 2] == 128 && report[2 + side * 2] == 128);
      if (button == 6 || button == 7)
        CHECK(report[6 - (button - 6)] == 0);
      ha_step(&s, &q, 0, 0, 1, &o);
      CHECK(!o.mouse_mask && o.motion_reset && !o.axes_off);
      ha_pack(report, &o, stock, &q);
      CHECK(report[1 + side * 2] == 255 && report[2 + side * 2] == 255);
      q.stick[side].activation |= 0x80;
      ha_step(&s, &q, 0, 1u << button, 1, &o);
      CHECK(o.mouse_mask == (1u << side));
      if (button == 20)
        CHECK(o.keyboard[2] == 0x29);
      else
        CHECK(o.pad & (1u << button));
      /* A modifier held during reconnect/profile change must be released. */
      ha_step(&s, &q, 1, 1u << button, 1, &o);
      CHECK(o.release && !o.mouse_mask);
      ha_step(&s, &q, 1, 1u << button, 1, &o);
      CHECK(!o.mouse_mask);
      ha_step(&s, &q, 1, 0, 1, &o);
      ha_step(&s, &q, 1, 1u << button, 1, &o);
      CHECK(o.mouse_mask == (1u << side));
    }
  }
  /* Stick-direction keys turn off while that stick drives the mouse. */
  p.stick[0] = (ha_stick){2, 255, 0, 21};
  p.button[22] = (ha_binding){HA_KEY, 0x1a, 0, 0};
  ha_state s = {0};
  ha_output o;
  ha_step(&s, &p, 0, 0, 1, &o);
  ha_step(&s, &p, 0, 1u << 22, 1, &o);
  CHECK(o.keyboard[2] == 0x1a);
  ha_step(&s, &p, 0, (1u << 22) | (1u << 20), 1, &o);
  CHECK(!o.keyboard[2] && o.mouse_mask == 1);
  ha_step(&s, &p, 0, 1u << 22, 1, &o);
  CHECK(o.keyboard[2] == 0x1a && !o.mouse_mask);
  p.stick[1] =
      (ha_stick){2, 100, 15, 0x95}; /* Same L4; explicit passthrough. */
  ha_step(&s, &p, 0, 1u << 20, 1, &o);
  CHECK(o.mouse_mask == 3 && o.keyboard[2] == 0x29);
  p.stick[1].mode = p.stick[1].activation = 0;
  p.stick[0].activation = 0;
  CHECK(!ha_profile_valid(&p));
  p.stick[0].activation = 23;
  CHECK(!ha_profile_valid(&p));
  p.stick[0].activation = 0x80;
  CHECK(!ha_profile_valid(&p));
  /* Speed is time based. Each axis reaches 5,100 counts/s at full tilt. */
  ha_zero(HA, sizeof(*HA));
  HA->profile.stick[0] = (ha_stick){1, 255, 15, 0};
  uint8_t axes[4] = {255, 128, 128, 128};
  int total = 0;
  for (unsigned i = 0; i < 40; i++) {
    ha_motion(HA, &HA->profile, axes, 25, 1);
    total += HA->tx.pending_x;
    HA->tx.pending_x = 0;
  }
  CHECK(total == 5100);
  axes[0] = 128;
  ha_motion(HA, &HA->profile, axes, 25, 1);
  CHECK(!HA->tx.pending_x);
  axes[0] = 255;
  ha_motion(HA, &HA->profile, axes, 25, 0);
  CHECK(!HA->tx.pending_x);
}
static void runtime_tests(void) {
  ha_host_cabled = 0;
  ha_host_usb = 0;
  ha_host_latch = 0;
  ha_host_ll_state = ha_host_encryption = 0;
  ha_init();
  uint8_t stock[33] = {0};
  memset(stock + 1, 128, 4);
  notifies = 0;
  HA->cccd_pad[0] = HA->cccd_key[0] = HA->cccd_mouse[0] = 1;
  ha_capture(stock, 33);
  CHECK(!notifies);
  /* Exercise actual link-state bits instead of mocking a single ready bool.
   * Connected (8), not Scan (2), plus completed encryption (5). */
  for (unsigned state = 0; state < 16; state++)
    for (unsigned encryption = 0; encryption < 10; encryption++)
      CHECK(ha_link_ready(state, encryption) ==
            ((state & 8) != 0 && encryption == 5));
  ha_host_ll_state = 8;
  ha_host_encryption = 5;
  ha_host_connected = 1;
  ha_capture(stock, 33);
  CHECK(HA->battery == 81);
  CHECK(notifies >= 3 && first_handle == HA_PAD_HANDLE);
  ha_host_raw = 1u << 3; /* Raw Minus / View -> HID Button 11, not Start. */
  ha_capture(stock, 33);
  CHECK((pad_body[14] & 12) == 4);
  ha_host_raw = 0;
  ha_capture(stock, 33);
  ha_host_raw = 1u << 0; /* Raw Plus / Menu -> HID Button 12. */
  ha_capture(stock, 33);
  CHECK((pad_body[14] & 12) == 8);
  ha_host_raw = 0;
  ha_capture(stock, 33);
  CHECK(!(pad_body[14] & 12));
  fail_report = 1;
  unsigned before_notifies = notifies;
  ha_capture(stock, 33);
  CHECK(notifies >= before_notifies);
  ha_loop();
  unsigned old = HA->active;
  ha_profile_cycle();
  CHECK(HA->active == (old + 1) % 3 && ha_profile_led() == HA->active);
  ha_host_usb = 1;
  old = HA->active;
  ha_profile_cycle();
  CHECK(HA->active == old && ha_profile_led() == 6);
  ha_host_usb = 0;
  CHECK(sw1_gatt_table[0].attNum == 0x2f &&
        sw1_gatt_table[0x17].attrLen == HA_REPORT_MAP_SIZE &&
        sw1_gatt_table[0x25].attrLen == HA_AUX_MAP_SIZE);
  const uint8_t *pnp = sw1_gatt_table[0x0e].pAttrValue;
  CHECK(pnp[0] == 2 && pnp[1] == 0x5e && pnp[2] == 4 && pnp[3] == 5 &&
        pnp[4] == 0x0b);
  CHECK(sw1_gatt_table[0x13].attNum == 14 && sw1_gatt_table[0x21].attNum == 15);
  CHECK(sw1_gatt_table[3].attrLen == 13 &&
        !memcmp(sw1_gatt_table[3].pAttrValue, "8BitDo Hybrid", 13));
  CHECK(sw1_gatt_table[0x0c].attrLen == 6 &&
        !memcmp(sw1_gatt_table[0x0c].pAttrValue, "8BitDo", 6));
  CHECK(sw1_gatt_table[0x1d].pAttrValue[0] == 1 &&
        sw1_gatt_table[0x2b].pAttrValue[0] == 6 &&
        sw1_gatt_table[0x2f].pAttrValue[0] == 7);
  CHECK(sw1_gatt_table[0x1f].pAttrValue == HA->usb_packet &&
        sw1_gatt_table[0x1f].attrLen == 8 &&
        sw1_gatt_table[0x20].pAttrValue[0] == 3);
  for (unsigned i = 0; i < 9; i++)
    CHECK(!sw1_gatt_table[0x29].pAttrValue[i]);
  for (unsigned i = 0; i < 4; i++)
    CHECK(!sw1_gatt_table[0x2d].pAttrValue[i]);
  uint8_t rumble[17] = {0};
  rumble[2] = 11;
  rumble[10] = 50;
  rumble[16] = 1;
  unsigned calls = motor_calls;
  ha_rumble(rumble);
  CHECK(motor_calls == calls && HA->rumbling == 2);
  ha_loop();
  CHECK(motor_calls == calls + 1 && motors[0] > 0 && !motors[1]);
  rumble[2] = 6;
  ha_rumble(rumble);
  CHECK(HA->rumbling == 1); /* Strict native packet length. */
  ha_host_latch = 1;
  rumble[2] = 7;
  rumble[9] = 50;
  ha_rumble(rumble);
  ha_loop();
  CHECK(motors[0] == 50);
  calls = motor_calls;
  ha_host_latch = S2_BT_ELITE_LATCH;
  rumble[2] = 11;
  rumble[10] = 50;
  rumble[16] = 1;
  ha_rumble(rumble);
  CHECK(motor_calls == calls && HA->rumbling == 2);
  ha_loop();
  CHECK(motors[0] > 0);
  ha_host_latch = 0;
  ha_host_tick += 16000001u;
  ha_loop();
  CHECK(!motors[0] && !motors[1]);
  HA->control = 0;
  unsigned before = notifies;
  ha_capture(stock, 33);
  CHECK(notifies == before);
  HA->control = 1;
  ha_capture(stock, 33); /* Finish the resumed-link profile reload first. */
  ha_zero(&HA->mapper, sizeof(HA->mapper));
  HA->profile.stick[0] = (ha_stick){2, 255, 15, 21};
  ha_host_raw = 0;
  stock[1] = 255;
  ha_capture(stock, 33);
  ha_host_raw = 1u << 21; /* Raw L4. */
  ha_host_tick += 160000;
  ha_capture(stock, 33);
  CHECK(HA->mapper.mouse_mask == 1);
  HA->tx.pending_x = 200;
  HA->motion[0] = 500;
  ha_host_raw = 0;
  ha_host_tick += 80000;
  ha_capture(stock, 33);
  CHECK(!HA->mapper.mouse_mask && !HA->tx.pending_x && !HA->motion[0]);
  CHECK(pad_body[1] ==
        255); /* Analog pad output returns on the release frame. */
  HA->tick = 0;
  ha_host_tick = 140000;
  ha_capture(stock, 33);
  CHECK(HA->tick == 128000); /* Preserve 0.75 ms, not a slower rounded rate. */
  ha_host_tick = 280000;
  ha_capture(stock, 33);
  CHECK(HA->tick == 272000);
  HA->tick = 0xffff0000u;
  ha_host_tick = 0x10000u;
  ha_capture(stock, 33);
  CHECK((uint32_t)(ha_host_tick - HA->tick) == 3072);
  sw1_on_ble_disconnect();
  CHECK(!motors[0] && !motors[1] && !HA->cccd_pad[0]);
}
static void packet(uint8_t *q, uint8_t cmd, const uint8_t *data, unsigned n) {
  memset(q, 0, 64);
  q[0] = 0x81;
  q[1] = 'U';
  q[2] = '2';
  q[3] = 'S';
  q[4] = 1;
  q[5] = cmd;
  q[6] = 23;
  q[7] = n;
  memcpy(q + 9, data, n);
  uint16_t crc = studio_crc(q, 62);
  q[62] = (uint8_t)crc;
  q[63] = (uint8_t)(crc >> 8);
}
static void management_tests(void) {
  ha_host_cabled = 1;
  uint8_t q[64], r[64], p[49] = {0};
  packet(q, 1, p, 0);
  CHECK(studio_management(q, 64, r) == 64 && r[14] == 3 && r[8] == 0);
  ha_profile value;
  uint16_t crc = ha_get_profile(0, &value);
  p[0] = (uint8_t)crc;
  p[1] = (uint8_t)(crc >> 8);
  p[2] = 0;
  packet(q, 5, p, 3);
  CHECK(studio_management(q, 64, r) == 64 && r[8] == 0);
  packet(q, 7, p, 3);
  CHECK(studio_management(q, 64, r) == 64 &&
        r[8] == 2); /* Partial upload cannot commit. */
  value.button[3] = (ha_binding){HA_KEY, 0x2c, 0, 0};
  for (unsigned off = 0; off < 128;) {
    unsigned n = 128 - off;
    if (n > 48)
      n = 48;
    p[0] = (uint8_t)off;
    memcpy(p + 1, ((uint8_t *)&value) + off, n);
    packet(q, 6, p, n + 1);
    CHECK(studio_management(q, 64, r) == 64 && r[8] == 0);
    off += n;
  }
  p[0] = (uint8_t)crc;
  p[1] = (uint8_t)(crc >> 8);
  p[2] = 0;
  packet(q, 7, p, 3);
  CHECK(studio_management(q, 64, r) == 64 && r[8] == 0);
  ha_profile actual;
  ha_get_profile(0, &actual);
  CHECK(!memcmp(&value, &actual, 128));
  int before = writes;
  packet(q, 7, p, 3);
  CHECK(studio_management(q, 64, r) == 64 && r[8] == 5 && writes == before);
  packet(q, 5, p, 3);
  CHECK(studio_management(q, 64, r) == 64 && r[8] == 5 && writes == before);
  q[62] ^= 1;
  CHECK(studio_management(q, 64, r) == 64 && r[8] == 7 && writes == before);
  p[0] = 0;
  p[1] = 120;
  p[2] = 48;
  packet(q, 4, p, 3);
  CHECK(studio_management(q, 64, r) == 64 && r[8] == 2);
  packet(q, 1, p, 0);
  memset(usb_report, 0, 64);
  CHECK(studio_usb_out(q, 64) && HA->usb_pending == 1 && !usb_report[0]);
  ha_usb_service();
  CHECK(usb_report[14] == 3 && !HA->usb_pending);
  crc = ha_get_profile(0, &actual);
  p[0] = (uint8_t)crc;
  p[1] = (uint8_t)(crc >> 8);
  p[2] = (ha_initial() + 1) % 3;
  packet(q, 9, p, 3);
  before = writes;
  usb_busy = 1;
  CHECK(studio_usb_out(q, 64) &&
        writes == before); /* IRQ never reads/writes the journal. */
  ha_usb_service();
  CHECK(writes > before && HA->usb_pending == 2);
  before = writes;
  ha_usb_service();
  CHECK(writes == before && HA->usb_pending == 2);
  usb_busy = 0;
  ha_usb_service();
  CHECK(!HA->usb_pending && writes == before);
  crc = ha_get_profile(0, &actual);
  p[0] = (uint8_t)crc;
  p[1] = (uint8_t)(crc >> 8);
  p[2] = (ha_initial() + 1) % 3;
  packet(q, 9, p, 3);
  CHECK(studio_usb_out(q, 64) && HA->usb_pending == 1);
  HA->staging_valid = 1;
  ha_host_cabled = 0;
  before = writes;
  ha_usb_detached();
  ha_usb_service();
  CHECK(!HA->usb_pending && !HA->staging_valid && writes == before);
  ha_host_cabled = 1;
}
static void quick_layer_tests(void) {
  ha_host_cabled = 0;
  ha_host_ll_state = 8;
  ha_host_encryption = 5;
  ha_host_usb = 0;
  ha_host_raw = 0;
  ha_init();
  HA->cccd_pad[0] = HA->cccd_key[0] = HA->cccd_mouse[0] = 1;
  uint8_t stock[33] = {0};
  memset(stock + 1, 128, 4);
  ha_capture(stock, 33);
  uint8_t wire[HA_WIRE_SIZE];
  ha_wire_default(wire);
  ha_copy(&HA->profile, wire + 8, 128);
  ha_copy(&HA->quick, wire + 392, 128);
  HA->profile.button[21] = (ha_binding){HA_KEY, 0x49, 0, 0};
  HA->quick.button[20] = (ha_binding){HA_MOUSE, 1, 0, 0};
  HA->quick.button[21] = (ha_binding){HA_MOUSE, 2, 0, 0};
  HA->quick.stick[0] = (ha_stick){1, 50, 5, 0};
  HA->quick_activation = 20;
  HA->quick_blocked = 1;
  ha_zero(&HA->mapper, sizeof(HA->mapper));
  ha_capture(stock, 33);
  ha_host_raw = 1u << 21;
  ha_capture(stock, 33);
  CHECK(HA->tx.keyboard[2] == 0x29);
  ha_host_raw = 0;
  ha_capture(stock, 33);
  ha_host_raw = 1u << 26;
  ha_capture(stock, 33);
  ha_capture(stock, 33);
  CHECK(HA->mapper.profile == HA->active + 3 && !HA->tx.keyboard[2]);
  stock[1] = 255;
  ha_host_raw |= 1u << 21;
  ha_host_tick += 160000;
  ha_capture(stock, 33);
  CHECK(HA->tx.buttons == 1 && !HA->tx.keyboard[2] && pad_body[0] == 128 &&
        pad_body[1] == 128);
  ha_host_raw = 1u << 21;
  ha_capture(stock, 33);
  ha_capture(stock, 33);
  CHECK(HA->tx.buttons == 0 && !HA->tx.keyboard[2] && pad_body[0] == 255 &&
        pad_body[1] == 255);
  ha_host_raw = 0;
  ha_capture(stock, 33);
  ha_host_raw = 1u << 21;
  ha_capture(stock, 33);
  CHECK(HA->tx.keyboard[2] == 0x29);
  /* Overlay inheritance and all 22 selectable physical triggers. */
  ha_profile base, quick, effective;
  ha_copy(&base, wire + 8, 128);
  ha_copy(&quick, wire + 392, 128);
  for (unsigned i = 0; i < 22; i++) {
    ha_effective(&effective, &base, &quick, (uint8_t)(i + 1), 1);
    CHECK(effective.button[i].kind == HA_OFF);
    ha_effective(&effective, &base, &quick, (uint8_t)(0x80 + i + 1), 1);
    CHECK(!memcmp(&base, &effective, 128));
  }
  /* USB staging cannot be interpreted as Bluetooth overrides after detach. */
  HA->quick_dirty = 1;
  ha_zero(&HA->staging, 128);
  ha_host_raw = 0;
  ha_capture(stock, 33);
  CHECK(!HA->quick_dirty && ha_quick_valid(&HA->quick));
}
extern uint32_t __udivsi3(uint32_t, uint32_t), __umodsi3(uint32_t, uint32_t);
extern int32_t __divsi3(int32_t, int32_t), __modsi3(int32_t, int32_t);
static void arithmetic_tests(void) {
  static const uint32_t values[] = {
      0, 1, 2, 3, 13, 127, 1000, 16000, 0x7fffffffu, 0x80000000u, 0xffffffffu};
  for (unsigned i = 0; i < sizeof(values) / 4; i++)
    for (unsigned j = 1; j < sizeof(values) / 4; j++) {
      CHECK(__udivsi3(values[i], values[j]) == values[i] / values[j]);
      CHECK(__umodsi3(values[i], values[j]) == values[i] % values[j]);
    }
  uint32_t a = 0x80000000u, b = 0xffffffffu;
  for (unsigned i = 0; i < 10000; i++) {
    a = a * 1664525u + 1013904223u;
    b = b * 22695477u + 1u;
    if (!b)
      b = 1;
    CHECK(__udivsi3(a, b) == a / b && __umodsi3(a, b) == a % b);
    int32_t x = (int32_t)a, y = (int32_t)b;
    if (!(x == INT32_MIN && y == -1))
      CHECK(__divsi3(x, y) == x / y && __modsi3(x, y) == x % y);
  }
}
static void make_lighting(ha_profile *p, uint8_t theme) {
  memset(p, 0, sizeof(*p));
  uint8_t *raw = (uint8_t *)p;
  const uint32_t flag = 0x20200911;
  for (unsigned i = 0; i < 3; i++)
    memcpy(raw + (i == 0 ? 0 : i == 1 ? 12 : 28), &flag, 4);
  raw[24] = 7;
  raw[25] = theme;
  raw[4] = 0x55;
  raw[8] = 0xaa;
}
static void lighting_tests(void) {
  static uint8_t saved_flash[2][HA_RECORD_SIZE];
  memcpy(saved_flash, flash, sizeof(flash));
  ha_profile p, actual;
  /* Build an exact schema-4 source, including all six mappings and its trigger.
   * Loading alpha.8 must not write or discard either bindings or bonds. */
  uint8_t legacy[108 + HA_WIRE_SIZE], header[108];
  uint32_t latest = s2_bond_latest(header);
  host_flash_read(latest, sizeof(legacy), legacy);
  legacy[112] = 4;
  for (unsigned i = 0; i < 3; i++)
    legacy[108 + 776 + i] = ha_get_quick(i);
  uint16_t crc = ha_crc(legacy + 108, 779);
  legacy[108 + 779] = (uint8_t)crc;
  legacy[108 + 780] = (uint8_t)(crc >> 8);
  memset(flash, 255, sizeof(flash));
  memcpy(flash[0], legacy, sizeof(legacy));
  int before = writes;
  CHECK(ha_get_profile(6, &p) == crc && !((uint8_t *)&p)[25] &&
        writes == before);
  CHECK(ha_light_valid(&p));
  make_lighting(&p, 4);
  CHECK(ha_light_valid(&p));
  ((uint8_t *)&p)[25] = 1;
  CHECK(!ha_light_valid(&p));
  ((uint8_t *)&p)[25] = 4;
  /* Interrupt every byte in the first schema-4 -> schema-5 lighting commit. */
  for (unsigned cut = 0; cut <= HA_RECORD_SIZE; cut++) {
    memset(flash, 255, sizeof(flash));
    memcpy(flash[0], legacy, sizeof(legacy));
    budget = (int)cut;
    int ok = ha_save_profile(6, crc, &p);
    budget = -1;
    ha_get_profile(6, &actual);
    CHECK(ok == (cut == HA_RECORD_SIZE));
    CHECK(cut == HA_RECORD_SIZE ? !memcmp(&p, &actual, 128)
                                : !((uint8_t *)&actual)[25]);
    CHECK(!memcmp(flash[0], legacy, sizeof(legacy)));
  }
  latest = s2_bond_latest(header);
  uint8_t prefix[776];
  host_flash_read(latest + 108, sizeof(prefix), prefix);
  CHECK(!memcmp(prefix + 8, legacy + 116, 768));
  for (unsigned i = 0; i < 3; i++)
    CHECK(ha_get_quick(i) == legacy[108 + 776 + i]);
  make_lighting(&p, 2);
  CHECK(ha_save_profile(6, ha_current_crc(), &p) == 1);
  make_lighting(&p, 4);
  CHECK(ha_save_profile(7, ha_current_crc(), &p) == 1);
  make_lighting(&p, 5);
  CHECK(ha_save_profile(8, ha_current_crc(), &p) == 1);
  CHECK(!ha_save_profile(9, ha_current_crc(), &p));
  /* Default clears uninitialized fields and supplies explicit factory Dynamic
   * colors, rather than falling back to the peer's saved custom palette. */
  ha_host_usb = 1;
  ha_host_stock_slot = 3;
  stock_profile_apply();
  static const uint8_t factory[] = {0x11, 9, 0x20, 0x20, 0x32, 0, 0x26, 0,
                                  0x50, 0x4e, 8, 0};
  for (unsigned i = 0; i < 164; i++)
    CHECK(lighting_packet[i] == (i < 24 ? 0xa5 :
        i >= 36 && i < 48 ? factory[i - 36] : 0));
  ha_host_stock_slot = 0;
  stock_profile_apply();
  for (unsigned i = 0; i < 164; i++)
    CHECK(lighting_packet[i] == 0xa5);
  ha_host_stock_slot = 3;
  ha_host_usb = ha_host_latch = ha_host_uart_busy = 0;
  ha_host_ll_state = 8;
  ha_host_encryption = 5;
  lighting_theme = 2;
  ha_init();
  HA->active = 0;
  ha_reload();
  before = writes;
  unsigned themes = lighting_themes, packets = lighting_packets;
  ha_loop();
  CHECK(HA->light_current == 255 && lighting_packets == packets);
  HA->link_ready = 1;
  ha_loop(); /* Read the current theme, without saving to peer flash. */
  CHECK(HA->light_current == 2 && lighting_themes == themes);
  ha_loop();
  CHECK(lighting_packets == packets + 1 && ha_host_uart_busy == 16);
  CHECK(!lighting_packet[36 + 25] && lighting_packet[36 + 4] == 0x55);
  ha_loop();
  CHECK(lighting_packets == packets + 1 && lighting_themes == themes);
  ha_host_uart_busy = 0;
  ha_loop(); /* Same theme does not get written again. */
  CHECK(lighting_themes == themes && HA->light_applied == 0);
  HA->quick_activation = 20;
  HA->link_ready = 1;
  uint8_t stock[33] = {8, 128, 128, 128, 128};
  for (unsigned i = 0; i < 8; i++) {
    ha_host_raw = (i & 1) ? 0 : (1u << 20);
    ha_capture(stock, 33);
    ha_loop();
    CHECK(HA->light_bank == 0 && lighting_themes == themes && writes == before);
  }
  ha_profile_cycle();
  ha_loop();
  CHECK(ha_host_uart_busy == 16 && lighting_packets == packets + 2);
  ha_host_uart_busy = 0;
  ha_loop();
  CHECK(lighting_themes == themes + 1 && lighting_theme == 4);
  ha_host_uart_busy = 0;
  ha_loop();
  CHECK(lighting_themes == themes + 1 && writes == before);
  ha_zero(&p, sizeof(p));
  CHECK(ha_save_profile(8, ha_current_crc(), &p) == 1);
  HA->active = 2;
  ha_reload();
  ha_loop();
  CHECK(!memcmp(lighting_packet + 36, factory, sizeof(factory)));
  for (unsigned i = 48; i < sizeof(lighting_packet); i++)
    CHECK(!lighting_packet[i]);
  memcpy(flash, saved_flash, sizeof(flash));
  ha_host_uart_busy = 0;
  ha_host_raw = 0;
}
static void usb_profile_tests(void) {
  ha_host_latch = 1; /* Native Bluetooth retains its independent Android bank. */
  for (unsigned rear = 0; rear < 2; rear++) {
    ha_host_usb = rear;
    ha_host_cabled = 0;
    ha_host_stock_bank = rear ? 3 : 1;
    unsigned before = profile_loads;
    CHECK(ha_profile_transport() == rear);
    ha_usb_detached();
    CHECK(profile_loads == before); /* wireless bank untouched */
    ha_host_cabled = 1;
    ha_host_usb_state = 0;
    CHECK(ha_profile_transport() == rear);
    ha_usb_detached();
    CHECK(profile_loads ==
          before); /* charging / enumeration is not wired play */
    ha_host_usb_state = 2;
    CHECK(ha_profile_transport() == 1);
    ha_usb_detached();
    CHECK(ha_host_stock_bank == 3 && profile_loads == before + !rear);
    ha_usb_detached();
    CHECK(profile_loads == before + !rear); /* not reloaded every poll */
    ha_host_cabled = 0;
    CHECK(ha_profile_transport() == rear);
    ha_usb_detached();
    CHECK(ha_host_stock_bank == (rear ? 3 : 1));
    CHECK(profile_loads == before + 2 * !rear);
  }
  /* During hot-plug the host is configured before stock's active flag catches
   * up. The newly loaded wired RGB packet must not get a Hybrid overlay. */
  ha_host_usb = ha_host_latch = 0;
  ha_host_cabled = 1;
  ha_host_usb_state = 2;
  ha_host_stock_slot = 0;
  ha_init();
  CHECK(!ha_active());
  stock_profile_apply();
  for (unsigned i = 0; i < sizeof(lighting_packet); i++)
    CHECK(lighting_packet[i] == 0xa5);
  ha_host_cabled = 0;
  CHECK(ha_active());
  ha_host_stock_slot = 3;
  ha_host_uart_busy = 0;
}
static void shared_tuning_tests(void) {
  /* Model the independently audited stock record/runtime copies. Exercise the
   * real new adapter and packet hook, including identical-bank USB handoff. */
  model_tuning = 1;
  memset(saved_windows, 0xa5, sizeof(saved_windows));
  uint32_t enabled = 0x20200911u;
  uint32_t selection = 3u | (1u << 16); /* Saved USB profile 2. */
  memcpy(saved_windows + 16, &selection, 4);
  for (unsigned s = 0; s < 3; s++) {
    memcpy(saved_windows + s * 4, &enabled, 4);
    memcpy(saved_windows + 224 + s * 92, &enabled, 4);
    memcpy(saved_windows + 500 + s * 216, &enabled, 4);
    for (unsigned g = 0; g < 4; g++) {
      static const unsigned offset[] = {152, 176, 200, 1148};
      memcpy(saved_windows + offset[g] + s * 8, &enabled, 4);
      for (unsigned b = 4; b < 8; b++)
        saved_windows[offset[g] + s * 8 + b] = (uint8_t)(s * 16 + g * 4 + b);
    }
    float left = 0.25f * (s + 1), right = 1.0f - left;
    memcpy(saved_windows + 116 + s * 12, &enabled, 4);
    memcpy(saved_windows + 120 + s * 12, &left, 4);
    memcpy(saved_windows + 124 + s * 12, &right, 4);
    memcpy(saved_windows + 1172 + s * 12, &enabled, 4);
  }
  ha_host_cabled = ha_host_usb = ha_host_latch = ha_host_uart_busy = 0;
  ha_host_stock_bank = 1;
  ha_host_usb_state = 2;
  ha_init();
  int old_writes = writes, old_erases = erases;
  uint8_t original[1592];
  memcpy(original, saved_windows, sizeof(original));
  for (unsigned s = 0; s < 3; s++) {
    HA->active = s;
    ha_reload();
    HA->link_ready = 1;
    unsigned reads = windows_reads;
    ha_apply_shared();
    CHECK(windows_reads == reads + 1 && HA->shared_loaded && ha_profile_transport());
    CHECK(stock_profile_led_slot() == s);
    CHECK(!memcmp(lighting_packet, saved_windows + 152 + s * 8, 8));
    CHECK(!memcmp(lighting_packet + 8, saved_windows + 176 + s * 8, 8));
    CHECK(!memcmp(lighting_packet + 16, saved_windows + 200 + s * 8, 8));
    CHECK(!memcmp(ha_host_shared_runtime + 108, saved_windows + 116 + s * 12, 12));
    CHECK(!memcmp(ha_host_shared_runtime + 120, saved_windows + 200 + s * 8, 8));
    uint32_t map, macro, gyro;
    memcpy(&map, ha_host_shared_runtime, 4);
    memcpy(&macro, ha_host_shared_runtime + 128, 4);
    memcpy(&gyro, lighting_packet + 24, 4);
    CHECK(!map && !macro && !gyro);
    CHECK(!memcmp(saved_windows, original, sizeof(original)));
    /* Quick Layer doesn't have another native record or extra flash writes. */
    HA->light_applied = HA->light_bank;
    ha_host_uart_busy = 0;
    ha_loop();
    CHECK(windows_reads == reads + 1 && writes == old_writes && erases == old_erases);
  }
  /* Configure USB while the stock active flag still lags. Both banks are 3,
   * so shared_loaded must force a reload of the real saved USB slot/maps. */
  ha_host_stock_bank = 3;
  ha_host_cabled = 1;
  CHECK(!ha_active());
  ha_usb_detached();
  CHECK(!HA->shared_loaded && stock_profile_led_slot() == 1);
  CHECK(!memcmp(ha_host_shared_runtime, saved_windows + 224 + 92, 92));
  CHECK(!memcmp(ha_host_shared_runtime + 128, saved_windows + 500 + 216, 216));
  CHECK(lighting_packet[36] == 0xa5); /* No Hybrid RGB on the USB load. */
  ha_host_cabled = 0;
  CHECK(ha_active() && HA->light_applied == 255 && HA->light_current == 255);
  HA->link_ready = 1;
  ha_host_uart_busy = 0;
  ha_loop(); /* Theme query. */
  ha_loop(); /* Restore active Hybrid profile 3. */
  CHECK(HA->shared_loaded && stock_profile_led_slot() == 2);
  CHECK(!memcmp(saved_windows, original, sizeof(original)));
  CHECK(writes == old_writes && erases == old_erases);
  /* Original native/Elite Bluetooth keep the Android profile bank. */
  for (unsigned latch = 1; latch <= 2; latch++) {
    ha_host_latch = latch;
    ha_usb_detached();
    CHECK(!HA->shared_loaded && !ha_profile_transport() && ha_host_stock_bank == 1);
  }
  model_tuning = 0;
  ha_host_latch = ha_host_uart_busy = 0;
  ha_init();
}
static void wheel_tests(void) {
  /* The compact default expression must preserve every legacy profile byte. */
  for (unsigned bank = 0; bank < 9; bank++)
    for (unsigned off = 0; off < 128; off++) {
      unsigned expected = bank >= 6 ? 0 : bank >= 3
        ? ((off < 120 ? off % 4 == 0 : off == 120 || off == 124)
          ? (off < 120 ? HA_INHERIT : 3) : 0)
        : off == 121 || off == 125 ? 20 : off == 122 || off == 126 ? 15
        : !bank && off == 80 ? HA_KEY : !bank && off == 81 ? 0x29 : 0;
      CHECK(ha_default_byte(bank, off) == expected);
    }
  ha_profile base, quick, effective;
  ha_get_profile(0, &base);
  for (unsigned i = 0; i < 30; i++) base.button[i] = (ha_binding){0};
  base.stick[0] = base.stick[1] = (ha_stick){0, 20, 15, 0};
  memset(&quick, 0, sizeof(quick));
  for (unsigned i = 0; i < 30; i++) quick.button[i].kind = HA_INHERIT;
  quick.stick[0] = (ha_stick){1, 20, 15, 0};
  quick.stick[1] = (ha_stick){4, 20, 15, 0};
  CHECK(ha_quick_valid(&quick));
  ha_effective(&effective, &base, &quick, 20, 1); /* PL held, normal output muted. */
  ha_state state = {0}; ha_output out;
  ha_step(&state, &effective, 3, 0, 1, &out);
  CHECK(out.mouse_mask == 3 && out.axes_off == 15);
  ha_zero(HA, sizeof(*HA));
  uint8_t axes[4] = {255, 128, 128, 0};
  int pointer = 0, wheel = 0;
  for (unsigned i = 0; i < 40; i++) {
    ha_motion(HA, &effective, axes, 25, 3);
    pointer += HA->tx.pending_x;
    wheel += HA->tx.pending_wheel;
    CHECK(!HA->tx.pending_y);
    ha_zero(HA->tx.pending, sizeof(HA->tx.pending));
  }
  CHECK(pointer == 400 && wheel == 20);
  /* Right-stick X alone cannot move pointer, wheel or gamepad axes. */
  ha_zero(HA, sizeof(*HA));
  axes[0] = 128; axes[2] = 255; axes[3] = 128;
  for (unsigned i = 0; i < 40; i++) ha_motion(HA, &effective, axes, 25, 3);
  CHECK(!HA->tx.pending_x && !HA->tx.pending_y && !HA->tx.pending_wheel);
  axes[3] = 129; /* Inside the configured Y deadzone. */
  for (unsigned i = 0; i < 40; i++) ha_motion(HA, &effective, axes, 25, 2);
  CHECK(!HA->tx.pending_wheel && !HA->motion[2]);
  /* Center deadzone, both signs, fractional slow rates and maximum rate. */
  for (unsigned rate = 1; rate <= 255; rate += 127)
    for (unsigned direction = 0; direction < 2; direction++) {
      ha_zero(HA, sizeof(*HA));
      effective.stick[1].speed = rate;
      axes[3] = direction ? 255 : 0;
      int total = 0;
      for (unsigned i = 0; i < 40; i++) {
        ha_motion(HA, &effective, axes, 25, 2);
        total += HA->tx.pending_wheel;
        HA->tx.pending_wheel = 0;
      }
      CHECK(total == (direction ? -(int)rate : (int)rate));
    }
  ha_tx tx = {0}; ha_zero(&out, sizeof(out));
  tx.available = tx.valid = 3; tx.pending_wheel = 4; out.buttons = 3;
  fail_report = 1;
  ha_transmit(&tx, &out, 3, queue, 0);
  CHECK(tx.pending_wheel == 4);
  ha_transmit(&tx, &out, 3, queue, 0);
  CHECK(!tx.pending_wheel && last_body[3] == 4 && last_body[0] == 3);
  tx.pending_wheel = -200;
  ha_transmit(&tx, &out, 3, queue, 0);
  CHECK(tx.pending_wheel == -73 && (int8_t)last_body[3] == -127);
  out.release = 1;
  ha_transmit(&tx, &out, 3, queue, 0);
  CHECK(!tx.pending_x && !tx.pending_y && !tx.pending_wheel && !last_body[3]);
  out.release = out.buttons = 0;
  unsigned sent = notifies;
  ha_transmit(&tx, &out, 3, queue, 0);
  CHECK(notifies == sent);
  /* A newly subscribed mouse must not replay scroll accumulated without it. */
  tx.available = 0; tx.pending_wheel = 25;
  ha_transmit(&tx, &out, 3, queue, 0);
  CHECK(!tx.pending_wheel && !last_body[3]);
  HA->motion[2] = 999; HA->tx.pending_wheel = 20;
  ha_reload();
  CHECK(!HA->motion[2] && !HA->tx.pending_wheel);
  ha_effective(&effective, &base, &quick, 20, 0);
  ha_zero(&state, sizeof(state));
  ha_step(&state, &effective, 0, 0, 1, &out);
  CHECK(!out.mouse_mask && !out.axes_off);
}
int main(void) {
  writes = erases = fail_report = 0;
  usb_busy = 0;
  budget = -1;
  programmed = checks = notifies = motor_calls = 0;
  ha_host_raw = ha_host_tick = 0;
  ha_host_ll_state = ha_host_encryption = ha_host_usb = ha_host_latch =
      host_usb_dinput = 0;
  ha_host_connected = 0;
  ha_host_cabled = 1;
  ha_host_stock_bank = 3;
  ha_host_usb_state = 2;
  ha_host_uart_busy = 0;
  ha_host_stock_slot = 3;
  profile_loads = 0;
  memset(&ha_host_runtime, 0, sizeof(ha_host_runtime));
  arithmetic_tests();
  journal_tests();
  mapper_tests();
  conditional_mouse_tests();
  runtime_tests();
  quick_layer_tests();
  management_tests();
  usb_profile_tests();
  lighting_tests();
  shared_tuning_tests();
  wheel_tests();
  printf("Hybrid firmware: %u checks passed; runtime RAM %zu/%u bytes; no "
         "hardware IO\n",
         checks, sizeof(ha_runtime), HA_RAM_RESERVE);
  return 0;
}
