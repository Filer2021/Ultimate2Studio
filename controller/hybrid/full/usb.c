/* SPDX-License-Identifier: MIT. IRQ only copies; the main loop handles journal
 * work. */
#include "alpha.h"
#include "management.h"
extern int stock_usb_ep4_send(const uint8_t *, uint32_t, uint8_t);
extern int stock_usb_config_send(const uint8_t *, uint32_t, uint8_t);
extern void stock_usb_aux_out(const uint8_t *, uint32_t);
extern uint8_t stock_is_non_ble(void);
extern void stock_profile_load(void);
#ifdef HOST_TEST
extern uint8_t host_usb_dinput;
extern uint8_t ha_host_cabled;
extern uint8_t ha_host_usb_state;
extern uint16_t ha_host_stock_bank;
#define USB_DINPUT host_usb_dinput
#define CONNECTED ha_host_cabled
#define PROFILE_BANK ha_host_stock_bank
#define USB_STATE ha_host_usb_state
#define BUSY 0
#else
#define USB_DINPUT (*(volatile uint8_t *)0x0084651bu)
#define CONNECTED ((*(volatile uint8_t *)0x00800598u) & 2u)
#define PROFILE_BANK (*(volatile uint16_t *)0x008466dcu)
#define USB_STATE (*(volatile uint8_t *)0x00846519u)
/* The stock config sender otherwise spins waiting for endpoint 2/4 to be idle.
 */
#define BUSY                                                                   \
  ((*(volatile uint8_t *)0x00800122u) || (*(volatile uint8_t *)0x00800124u))
#endif
/* Only the stock profile load/apply/cycle call sites use this override. Keep
 * the real transport accessor intact for BLE startup, pairing and USB detach.
 * This fits the unused tail of the existing Elite code cave, without new RAM.
 */
__attribute__((noinline, section(".cave_elite.usb"))) uint8_t ha_native_transport(void) {
  return CONNECTED && USB_STATE == 2u ? 1u : stock_is_non_ble();
}
uint8_t ha_profile_transport(void) {
  /* Only three audited stock profile load/apply/save call sites use this.
   * Share bank 3 across USB, receiver and native Bluetooth. Never substitute
   * this selector for the physical transport accessor used by BLE/USB. */
  return 1;
}

int studio_usb_out(const uint8_t *p, uint32_t n) {
  if (n < 4 || p[0] != 0x81 || p[1] != 'U' || p[2] != '2' || p[3] != 'S')
    return 0;
  if (n == 64 && HA->magic == HA_INIT_MAGIC && !HA->usb_pending) {
    ha_copy(HA->usb_packet, p, 64);
    HA->usb_pending = 1;
  }
  return 1; /* Never pass namespaced short/busy packets to the stock handlers.
             */
}
void studio_usb_config_out(const uint8_t *p, uint32_t n) {
  if (!studio_usb_out(p, n))
    stock_usb_aux_out(p, n);
}
void ha_usb_service(void) {
  if (HA->magic != HA_INIT_MAGIC)
    return;
  if (!CONNECTED) {
    HA->usb_pending = 0;
    HA->staging_valid = 0;
    return;
  }
  if (HA->usb_pending == 1) {
    uint8_t reply[64];
    int size = studio_management(HA->usb_packet, 64, reply);
    if (size != 64) {
      HA->usb_pending = 0;
      return;
    }
    ha_copy(HA->usb_packet, reply, 64);
    HA->usb_pending = 2;
  }
  if (HA->usb_pending == 2 && !BUSY) {
    int sent = USB_DINPUT ? stock_usb_ep4_send(HA->usb_packet + 1, 63, 2)
                          : stock_usb_config_send(HA->usb_packet + 1, 63, 2);
    if (sent)
      HA->usb_pending =
          0; /* A busy IN pipe retries only the reply, never the command. */
  }
}
void ha_usb_detached(void) {
  /* Reload the shared regular bank on a native-mode handoff.
   * The real transport accessor still governs wireless/charging-only use.
   * This runs in the main loop, not IRQ, and never commits either record.
   */
  if (!ha_active() && (HA->shared_loaded ||
      PROFILE_BANK != 3u)) {
    HA->shared_loaded = 0;
    HA->light_applied = 255;
    stock_profile_load();
  }
  if (!CONNECTED && HA->magic == HA_INIT_MAGIC) {
    if (HA->upload_owned) {
      ha_zero((void *)&HA->sub, sizeof(HA->sub));
      HA->upload_owned = 0;
    }
    HA->usb_pending = 0;
    HA->staging_valid = 0;
  }
}
