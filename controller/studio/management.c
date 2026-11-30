/* SPDX-License-Identifier: MIT
 * Ultimate 2 Wireless Studio protocol. Uses the community v6 persistence API.
 * The transport adapter supplies complete reports and chooses the USB IN pipe.
 */
#include "management.h"
#include "s2_state.h"
#include "studio_build.h"

uint16_t studio_crc(const uint8_t *p, unsigned len) {
    uint16_t crc = 0xffffu;
    for (unsigned i = 0; i < len; i++) {
        crc ^= (uint16_t)p[i] << 8;
        for (unsigned j = 0; j < 8; j++)
            crc = (crc & 0x8000u) ? (uint16_t)((crc << 1) ^ 0x1021u) : (uint16_t)(crc << 1);
    }
    return crc;
}

int studio_management(const uint8_t *q, uint32_t len, uint8_t r[64]) {
    if (len < 4u || q[0] != 0x81u || q[1] != 'U' || q[2] != '2' || q[3] != 'S') return 0;
    /* Short reports have no safe transaction/header to echo. Never pass them to stock. */
    if (len != 64u) return -1;
    for (unsigned i = 0; i < 64u; i++) r[i] = 0u;
    for (unsigned i = 1; i < 7u; i++) r[i] = q[i];
    r[0] = 2u;
    r[4] = STUDIO_PROTOCOL;
    uint8_t status = STUDIO_OK;
    if (studio_crc(q, 62u) != ((uint16_t)q[62] | ((uint16_t)q[63] << 8))) status = STUDIO_BAD_CRC;
    else if (q[4] != STUDIO_PROTOCOL) status = STUDIO_BAD_VERSION;
    else if (q[7] > 53u || q[8]) status = STUDIO_BAD_LENGTH;
    else {
        /* Reject hidden trailing data, including future extensions on v1 commands. */
        for (unsigned i = 9u + q[7]; i < 62u; i++) if (q[i]) status = STUDIO_BAD_LENGTH;
        if (status == STUDIO_OK) {
            uint8_t cmd = q[5];
            if (cmd == STUDIO_IDENTITY && !q[7]) {
                static const uint8_t identity[] = {
                    1u, 0u, 1u, 0u, 1u, /* Wireless model, 0.1.0 development build 1 */
#ifdef SW1_MODE
                    1u,
#else
                    2u,
#endif
                    0x0fu, /* USB XInput, USB DInput, read 24G preference, write preference */
                    STUDIO_BUILD_ID
                };
                r[7] = sizeof(identity);
                for (unsigned i = 0; i < sizeof(identity); i++) r[9u + i] = identity[i];
            } else if ((cmd == STUDIO_GET_24G && !q[7]) || (cmd == STUDIO_SET_24G && q[7] == 2u)) {
                s2_bt_boot_t b;
                s2_cfg_load_bt(&b);
                uint8_t mode = (b.cfg & S2_CFG_24G_MASK) >> S2_CFG_24G_SHIFT;
                if (cmd == STUDIO_SET_24G) {
                    if (q[9] > 2u || q[10] > 2u) status = STUDIO_BAD_VALUE;
                    else if (q[9] != mode) status = STUDIO_CONFLICT;
                    else if (q[10] != mode) {
                        /* Preserve all pairing slots, MAC generations, bonds and other flags. */
                        b.cfg = (b.cfg & (uint8_t)~S2_CFG_24G_MASK) | (q[10] << S2_CFG_24G_SHIFT);
                        if (!s2_cfg_save_bt(&b, 0u)) status = STUDIO_SAVE_FAILED;
                        mode = (s2_cfg_load() & S2_CFG_24G_MASK) >> S2_CFG_24G_SHIFT;
                        if (status == STUDIO_OK && mode != q[10]) status = STUDIO_SAVE_FAILED;
                    }
                }
                r[7] = 1u;
                r[9] = mode;
            } else status = (cmd >= 1u && cmd <= 3u) ? STUDIO_BAD_LENGTH : STUDIO_BAD_COMMAND;
        }
    }
    r[8] = status;
    uint16_t crc = studio_crc(r, 62u);
    r[62] = (uint8_t)crc;
    r[63] = (uint8_t)(crc >> 8);
    return 64;
}
