/* SPDX-License-Identifier: MIT. Exercise the actual community flash journal. */
#define main community_main
#ifdef SW1_MODE
#include "test_sw1_proto.c"
#else
#include "test_s2_proto.c"
#endif
#undef main
#include "management.h"

static uint8_t request[64], reply[64];
uint8_t host_usb_dinput;
static unsigned ep3_calls, ep4_calls, aux_calls;
static uint8_t sent_report[64];
int studio_usb_out(const uint8_t *, uint32_t);
void studio_usb_config_out(const uint8_t *, uint32_t);

int stock_usb_config_send(const uint8_t *p, uint32_t len, uint8_t id) {
    assert(len == 63 && id == 2);
    sent_report[0] = id;
    memcpy(sent_report + 1, p, len);
    ep3_calls++;
    return 1;
}
int stock_usb_ep4_send(const uint8_t *p, uint32_t len, uint8_t id) {
    assert(len == 63 && id == 2);
    sent_report[0] = id;
    memcpy(sent_report + 1, p, len);
    ep4_calls++;
    return 1;
}
void stock_usb_aux_out(const uint8_t *p, uint32_t len) {
    assert(p == request && len == 64);
    aux_calls++;
}

static void sign_request(void) {
    uint16_t crc = studio_crc(request, 62);
    request[62] = (uint8_t)crc;
    request[63] = (uint8_t)(crc >> 8);
}

static void packet(uint8_t command, uint8_t length, uint8_t old, uint8_t wanted) {
    memset(request, 0, sizeof(request));
    request[0] = 0x81; request[1] = 'U'; request[2] = '2'; request[3] = 'S';
    request[4] = 1; request[5] = command; request[6] = 0x53; request[7] = length;
    if (length) request[9] = old;
    if (length > 1) request[10] = wanted;
    sign_request();
}

static void expect(uint8_t status) {
    assert(studio_management(request, 64, reply) == 64);
    assert(reply[0] == 2 && memcmp(reply + 1, request + 1, 3) == 0);
    assert(reply[4] == 1 && reply[5] == request[5] && reply[6] == request[6]);
    assert(reply[8] == status);
    assert(studio_crc(reply, 62) == (uint16_t)(reply[62] | (reply[63] << 8)));
}

int main(void) {
    assert(community_main() == 0);
    assert(studio_crc((const uint8_t *)"123456789", 9) == 0x29b1);
    memset(mock_bond_flash, 0xff, sizeof(mock_bond_flash));
    mock_interrupt_write = 0;
    s2_bt_boot_t b = {0};
    b.cfg = 0x39; b.slot_modes = 0x24; b.s2_bond_mask = 15; b.last_mode_slots = 0x27;
    b.slot = 3;
    assert(s2_cfg_save_bt(&b, 0));
    /* Seed distinct real bond payloads and per-slot MAC generations in v6. */
    uint8_t *seed = mock_bond_flash[0];
    for (unsigned i = 4; i < 26; i++) seed[i] = (uint8_t)i;
    for (unsigned i = 32; i < 38; i++) seed[i] = (uint8_t)(i - 30);
    for (unsigned i = 42; i < 108; i++) seed[i] = (uint8_t)(i + 1);
    uint8_t crc_bytes[105];
    memcpy(crc_bytes, seed, 28);
    crc_bytes[28] = seed[30];
    memcpy(crc_bytes + 29, seed + 32, 76);
    uint16_t seeded_crc = studio_crc(crc_bytes, sizeof(crc_bytes));
    seed[28] = (uint8_t)seeded_crc;
    seed[29] = (uint8_t)(seeded_crc >> 8);
    s2_cfg_load_bt(&b);
    assert(b.s2_bond_mask == 15 && b.mac_gen == 5);
    int writes = mock_flash_writes;
    packet(STUDIO_IDENTITY, 0, 0, 0); expect(STUDIO_OK);
    assert(reply[7] == 15 && reply[9] == 1 && reply[15] == 15);
    packet(STUDIO_GET_24G, 0, 0, 0); expect(STUDIO_OK);
    assert(reply[7] == 1 && reply[9] == 0);
    assert(mock_flash_writes == writes);

    /* Exact length and namespace guards, including short/oversize packets. */
    for (unsigned size = 0; size <= 65; size++) {
        if (size == 64) continue;
        assert(studio_management(request, size, reply) == (size < 4 ? 0 : -1));
    }
    for (unsigned pos = 0; pos < 4; pos++) {
        request[pos] ^= 1;
        assert(studio_management(request, 64, reply) == 0);
        request[pos] ^= 1;
    }
    /* Every single-bit transmission error must be rejected before a write. */
    packet(STUDIO_SET_24G, 2, 0, 1);
    for (unsigned bit = 32; bit < 512; bit++) {
        request[bit / 8] ^= (1u << (bit % 8));
        expect(STUDIO_BAD_CRC);
        request[bit / 8] ^= (1u << (bit % 8));
    }
    request[4] = 2; sign_request(); expect(STUDIO_BAD_VERSION);
    packet(STUDIO_SET_24G, 1, 0, 0); expect(STUDIO_BAD_LENGTH);
    packet(STUDIO_SET_24G, 2, 0, 3); expect(STUDIO_BAD_VALUE);
    packet(STUDIO_SET_24G, 2, 3, 1); expect(STUDIO_BAD_VALUE);
    packet(STUDIO_SET_24G, 2, 1, 2); expect(STUDIO_CONFLICT);
    packet(STUDIO_SET_24G, 2, 0, 1); request[20] = 42; sign_request(); expect(STUDIO_BAD_LENGTH);
    packet(STUDIO_SET_24G, 2, 0, 1); request[8] = 1; sign_request(); expect(STUDIO_BAD_LENGTH);
    packet(4, 0, 0, 0); expect(STUDIO_BAD_COMMAND);
    packet(STUDIO_GET_24G, 54, 0, 0); expect(STUDIO_BAD_LENGTH);
    assert(mock_flash_writes == writes);

    /* A no-op avoids flash wear. A successful write survives a fresh load. */
    packet(STUDIO_SET_24G, 2, 0, 0); expect(STUDIO_OK);
    assert(mock_flash_writes == writes);
    uint8_t previous[108];
    memcpy(previous, mock_bond_flash[0], sizeof(previous));
    packet(STUDIO_SET_24G, 2, 0, 1); expect(STUDIO_OK);
    assert(reply[9] == 1 && mock_flash_writes == writes + 1);
    s2_bt_boot_t loaded;
    s2_cfg_load_bt(&loaded);
    assert((loaded.cfg & 6) == 2);
    loaded.cfg = b.cfg;
    assert(memcmp(&loaded, &b, sizeof(b)) == 0);
    /* All record bytes other than generation, checksum and mode flags survive. */
    for (unsigned i = 0; i < 108; i++)
        if (i < 27 || i > 30) assert(previous[i] == mock_bond_flash[1][i]);
    /* Retrying an already committed transaction cannot commit again. */
    expect(STUDIO_CONFLICT);
    assert(mock_flash_writes == writes + 1);

    /* Power interruption during a save retains the previous valid preference. */
    mock_interrupt_write = 1;
    packet(STUDIO_SET_24G, 2, 1, 2); expect(STUDIO_SAVE_FAILED);
    assert(reply[9] == 1);
    mock_interrupt_write = 0;
    packet(STUDIO_GET_24G, 0, 0, 0); expect(STUDIO_OK);
    assert(reply[9] == 1);
    packet(STUDIO_SET_24G, 2, 1, 2); expect(STUDIO_OK);
    assert(reply[9] == 2);
    packet(STUDIO_IDENTITY, 0, 0, 0);
    assert(studio_usb_out(request, 64) == 1);
    assert(ep3_calls == 1 && ep4_calls == 0 && sent_report[0] == 2);
    assert(sent_report[7] == 15 && sent_report[8] == 0);
    host_usb_dinput = 1;
    studio_usb_config_out(request, 64);
    assert(ep4_calls == 1 && aux_calls == 0);
    assert(studio_usb_out(request, 63) == 1 && ep4_calls == 1);
    request[1] = 4; /* Existing stock config protocol must pass through. */
    assert(studio_usb_out(request, 64) == 0);
    studio_usb_config_out(request, 64);
    assert(aux_calls == 1 && ep4_calls == 1);
    puts("PASS: Studio identity, strict framing, CRC, mode CAS, journal persistence and interrupted save");
    return 0;
}
