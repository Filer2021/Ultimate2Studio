"""Generate an explicitly NONFUNCTIONAL size model with the console protocol removed.

Retains the real pinned v6 slot/bond journal. BLE callback placeholders permit
linking the shared stock/Elite/USB wrappers for sizing, never firmware export.
The original Switch 1 GATT table remains as a conservative table-size placeholder.
"""


def journal_model(pinned_source):
    marker = "#define S2_BOND_SECTOR        0x0002b000u"
    if pinned_source.count(marker) != 1:
        raise ValueError("Pinned shared journal boundary changed.")
    journal = pinned_source[pinned_source.index(marker) :]
    return (
        """/* NOT FIRMWARE: unimplemented callbacks below are size-model placeholders. */
#include <stdint.h>
#include "s2_state.h"
extern void stock_flash_erase_sector(uint32_t);
extern void stock_flash_enable_writes(void);
extern void stock_flash_protect(void);
extern int stock_l2cap_rx(uint16_t, uint8_t *);
int s2_l2cap_rx_tap(uint16_t c, uint8_t *p) { return stock_l2cap_rx(c, p); }
void sw1_on_ble_connect(void) {}
void sw1_on_ble_disconnect(void) {}
void sw1_notify_battery(void) {}
void sw1_flush_pending_replies(void) {}
int sw1_send_input_report(void) { return 0; }
int sw1_out01_write_cb(void *p) { (void)p; return 0; }
int sw1_out10_write_cb(void *p) { (void)p; return 0; }
"""
        + journal
    )
