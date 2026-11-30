/* SPDX-License-Identifier: MIT */
#include "management.h"

extern int stock_usb_ep4_send(const uint8_t *, uint32_t, uint8_t);
extern int stock_usb_config_send(const uint8_t *, uint32_t, uint8_t);
extern void stock_usb_aux_out(const uint8_t *, uint32_t);
#ifdef HOST_TEST
extern uint8_t host_usb_dinput;
#define USB_DINPUT host_usb_dinput
#else
#define USB_DINPUT (*(volatile uint8_t *)0x0084651bu)
#endif

int studio_usb_out(const uint8_t *buf, uint32_t len) {
    uint8_t reply[64];
    int result = studio_management(buf, len, reply);
    if (result > 0) {
        if (USB_DINPUT)
            stock_usb_ep4_send(reply + 1, 63u, 2u);
        else stock_usb_config_send(reply + 1, 63u, 2u);
    }
    return result != 0;
}

/* The vendor config OUT pipe bypasses stock_usb_out in the IRQ dispatcher. */
void studio_usb_config_out(const uint8_t *buf, uint32_t len) {
    if (!studio_usb_out(buf, len)) stock_usb_aux_out(buf, len);
}
