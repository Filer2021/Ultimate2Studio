/* SPDX-License-Identifier: MIT. RGB packets use the existing LED peer protocol.
 * Profile/layer changes are coalesced in the main loop, never sent from ATT.
 */
#include "alpha.h"
extern void stock_profile_apply(void);
extern void stock_uart_command(uint8_t, const uint8_t *, uint16_t, void *,
                               uint16_t);
extern void stock_noop(void);
extern uint8_t stock_profile_led_slot(void);
extern void stock_windows_read(void *, unsigned);
#ifdef HOST_TEST
extern uint8_t ha_host_shared_record[1592], ha_host_shared_runtime[344];
#define SHARED_RECORD ha_host_shared_record
#define SHARED_RUNTIME ha_host_shared_runtime
#else
#define SHARED_RECORD ((uint8_t *)0x008466ccu)
#define SHARED_RUNTIME ((uint32_t *)0x0084722cu)
#endif
void ha_apply_shared(void) {
  stock_windows_read(SHARED_RECORD, 1592);
  /* Select the matching native profile in RAM only. Never commit this slot.
   * The original stock routine loads its ranges, flags and motor settings. */
  ((uint32_t *)SHARED_RECORD)[4] = 3u | ((uint32_t)HA->active << 16);
  HA->shared_loaded = 1;
  stock_profile_apply();
  /* Hybrid uses RAW buttons and its own mapper; native maps/macros must not
   * contribute extra gamepad inputs. Both flags are restored by USB reload. */
  ((uint32_t *)SHARED_RUNTIME)[0] = 0;
  ((uint32_t *)SHARED_RUNTIME)[32] = 0;
}
#ifdef HOST_TEST
extern uint8_t ha_host_uart_busy;
#define UART_BUSY ha_host_uart_busy
#else
/* Exact v1.10 retry descriptor: command is cleared before its ACK callback. */
#define UART_BUSY (*(volatile uint8_t *)0x008462e8u)
#endif
#ifdef HOST_TEST
#define NOOP_CALLBACK ((void *)stock_noop)
#else
/* --defsym imports are absolute NOTYPE symbols; set the callback Thumb bit
 * explicitly, just as the stock firmware's UART callback literals do. */
#define NOOP_CALLBACK ((void *)(uintptr_t)0x0000fce1u)
#endif
#define FLAG 0x20200911u
typedef uint32_t light_word __attribute__((may_alias));
/* Mode lives in unused Hotwheel padding byte 25; zero selects factory Dynamic.
 * Quick Layers reuse their Normal profile's lighting record. */
int ha_light_valid(const ha_profile *profile) {
  const uint8_t *p = (const uint8_t *)profile;
  const light_word *words = (const light_word *)profile;
  if (!p[25])
    return 1;
  if (p[25] > 5 || p[25] == 1 || p[24] < 1 || p[24] > 15 || p[26] || p[27] ||
      words[0] != FLAG || words[3] != FLAG || words[7] != FLAG)
    return 0;
  for (unsigned i = 0; i < 32; i++)
    if (((0xffffff36u >> i) & 1u) && p[i * 4 + 3])
      return 0;
  return 1;
}
static void factory_dynamic(uint8_t *rgb) {
  /* The peer's disabled-flag fallback uses its persistent user palette, which
   * can differ from factory teal/pink. Always provide explicit factory RGB. */
  static const uint32_t colors[] __attribute__((section(".cave_elite.shared_data"))) =
      {FLAG, 0x260032, 0x084e50};
  ha_copy(rgb, colors, sizeof(colors));
}
static void overlay(uint8_t *rgb) {
  ha_profile value;
  unsigned bank = HA->light_bank;
  ha_get_profile(6 + bank, &value);
  HA->light_theme = ((uint8_t *)&value)[25];
  if (HA->light_theme)
    ha_copy(rgb, (const uint8_t *)&value, 128);
  else {
    ha_zero(rgb, 128);
    factory_dynamic(rgb);
  }
  rgb[25] = 0; /* Never send Studio metadata to the LED peer. */
}
void ha_profile_packet(uint8_t cmd, uint8_t *p, uint16_t n, void *callback,
                       uint16_t wait) {
  /* The sole audited call site always supplies command 16 and 164 bytes.
   * Independent validation binds this to the stock instructions at 0xdbda. */
  (void)cmd;
  (void)n;
  /* Default initializes only the first 24 bytes of this stock packet. */
  if (stock_profile_led_slot() == 6) {
    ha_zero(p + 24, 140);
    factory_dynamic(p + 36);
  }
  if (HA->magic == HA_INIT_MAGIC && ha_active()) {
    *(light_word *)(p + 24) = 0; /* Do not inherit native gyro-to-stick routing. */
    overlay(p + 36);
    HA->light_applied = 128 + HA->light_bank;
  }
  stock_uart_command(16, p, 164, callback, wait);
}
static void theme_read(const uint8_t *p) {
  if (p && p[0] >= 2 && p[0] <= 5)
    HA->light_current = p[0];
}
void ha_lighting_loop(void) {
  /* Wait for the encrypted input link, after the stock peripheral handshake. */
  if (!HA->link_ready || !ha_active() || UART_BUSY ||
      HA->light_applied == HA->light_bank)
    return;
  if (HA->light_current == 255) {
    HA->light_current = 254;
    stock_uart_command(27, 0, 0, (void *)theme_read, 100);
    return;
  }
  if (HA->light_applied != 128 + HA->light_bank)
    ha_apply_shared();
  else {
    uint8_t theme = HA->light_theme;
    if (!theme)
      theme = 2;
    if (theme != HA->light_current && HA->light_current != 254) {
      stock_uart_command(25, &theme, 1, NOOP_CALLBACK, 100);
      HA->light_current = theme;
    }
    HA->light_applied = HA->light_bank;
  }
}
