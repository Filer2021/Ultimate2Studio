/* SPDX-License-Identifier: MIT. Actual Hybrid HOGP table, no console protocol.
 */
#include "alpha.h"
#include "s2_state.h"
#define U(name, lo, hi) static const uint8_t name[2] = {lo, hi}
U(primary, 0x00, 0x28);
U(declaration, 0x03, 0x28);
U(cccd, 0x02, 0x29);
U(reference, 0x08, 0x29);
U(gap, 0x00, 0x18);
U(gatt, 0x01, 0x18);
U(dis, 0x0a, 0x18);
U(bas, 0x0f, 0x18);
U(hid, 0x12, 0x18);
U(name_uuid, 0x00, 0x2a);
U(appearance_uuid, 0x01, 0x2a);
U(changed_uuid, 0x05, 0x2a);
U(mfr_uuid, 0x29, 0x2a);
U(pnp_uuid, 0x50, 0x2a);
U(battery_uuid, 0x19, 0x2a);
U(info_uuid, 0x4a, 0x2a);
U(map_uuid, 0x4b, 0x2a);
U(control_uuid, 0x4c, 0x2a);
U(protocol_uuid, 0x4e, 0x2a);
U(report_uuid, 0x4d, 0x2a);
#define D(name, prop, handle, uuid)                                            \
  static const uint8_t name[5] = {prop, handle, 0, uuid, 0x2a}
D(d_name, 2, 3, 0);
D(d_appear, 2, 5, 1);
D(d_changed, 0x20, 8, 5);
D(d_mfr, 2, 0x0c, 0x29);
D(d_pnp, 2, 0x0e, 0x50);
D(d_bat, 0x12, 0x11, 0x19);
D(d_info, 2, 0x15, 0x4a);
D(d_map, 2, 0x17, 0x4b);
D(d_control, 4, 0x19, 0x4c);
D(d_protocol, 6, 0x1b, 0x4e);
D(d_pad, 0x12, 0x1d, 0x4d);
D(d_key, 0x12, 0x21, 0x4d);
D(d_mouse, 0x12, 0x25, 0x4d);
D(d_rumble, 0x0e, 0x29, 0x4d);
static const uint8_t device_name[] = "8BitDo Hybrid";
static const uint8_t manufacturer[] = "Ultimate 2 Studio";
/* The Microsoft Xbox driver merges all three application collections on Linux,
 * making the pad an absolute pointer and denying normal joystick access.
 * Native 8BitDo identity selects hid-generic, which uses INPUT_PER_APP. This
 * does not establish Windows XInput compatibility for Hybrid. Home+X is intact.
 */
static const uint8_t appear[] = {0xc4, 3},
                     pnp[] = {2, 0xc8, 0x2d, 0x12, 0x60, 2, 0},
                     info[] = {0x11, 1, 0, 2};
static const uint8_t ref_pad[] = {1, 1}, ref_key[] = {6, 1},
                     ref_mouse[] = {7, 1}, ref_rumble[] = {5, 2};
static const uint8_t idle[9] = {0};
static const uint8_t neutral[33] = {8, 128, 128, 128, 128};
/* 7b7fd001/2-baf5-4ef1-9172-574c55325354: private read-only alpha diagnostics.
 */
static const uint8_t diagnostics_service[16] = {
    0x54, 0x53, 0x32, 0x55, 0x4c, 0x57, 0x72, 0x91,
    0xf1, 0x4e, 0xf5, 0xba, 1,    0xd0, 0x7f, 0x7b};
static const uint8_t diagnostics_uuid[16] = {0x54, 0x53, 0x32, 0x55, 0x4c, 0x57,
                                             0x72, 0x91, 0xf1, 0x4e, 0xf5, 0xba,
                                             2,    0xd0, 0x7f, 0x7b};
static const uint8_t d_diagnostics[19] = {
    2,    0x2d, 0,    0x54, 0x53, 0x32, 0x55, 0x4c, 0x57, 0x72,
    0x91, 0xf1, 0x4e, 0xf5, 0xba, 2,    0xd0, 0x7f, 0x7b};
#ifdef HOST_TEST
#define RP(field) ((uint8_t *)&HA->field)
#else
#define RP(field) ((uint8_t *)(HA_RAM_ADDRESS + offsetof(ha_runtime, field)))
typedef char telink_attr_size_check[sizeof(telink_attr_t) == 24 ? 1 : -1];
#endif
#define A(n, perm, size, uuid, value, write)                                   \
  {n, perm, 2, size, uuid, (uint8_t *)(value), write, 0}
#define DECL(value) A(0, 1, 5, declaration, value, 0)
const telink_attr_t sw1_gatt_table[0x2e] = {
    {0x2d, 0, 0, 0, 0, 0, 0, 0},
    A(5, 1, 2, primary, gap, 0),
    DECL(d_name),
    A(0, 1, 13, name_uuid, device_name, 0),
    DECL(d_appear),
    A(0, 1, 2, appearance_uuid, appear, 0),
    A(4, 1, 2, primary, gatt, 0),
    DECL(d_changed),
    A(0, 1, 4, changed_uuid, neutral, 0),
    A(0, 3, 2, cccd, RP(cccd_service), 0),
    A(5, 1, 2, primary, dis, 0),
    DECL(d_mfr),
    A(0, 1, 17, mfr_uuid, manufacturer, 0),
    DECL(d_pnp),
    A(0, 1, 7, pnp_uuid, pnp, 0),
    A(4, 1, 2, primary, bas, 0),
    DECL(d_bat),
    A(0, 1, 1, battery_uuid, RP(battery), 0),
    A(0, 3, 2, cccd, RP(cccd_bat), 0),
    A(24, 1, 2, primary, hid, 0),
    DECL(d_info),
    A(0, 1, 4, info_uuid, info, 0),
    DECL(d_map),
    A(0, 1, HA_REPORT_MAP_SIZE, map_uuid, ha_report_map, 0),
    DECL(d_control),
    A(0, 2, 1, control_uuid, RP(control), 0),
    DECL(d_protocol),
    A(0, 3, 1, protocol_uuid, RP(protocol), 0),
    DECL(d_pad),
    A(0, 1, 33, report_uuid, neutral, 0),
    A(0, 3, 2, cccd, RP(cccd_pad), 0),
    A(0, 1, 2, reference, ref_pad, 0),
    DECL(d_key),
    A(0, 1, 9, report_uuid, idle, 0),
    A(0, 3, 2, cccd, RP(cccd_key), 0),
    A(0, 1, 2, reference, ref_key, 0),
    DECL(d_mouse),
    A(0, 1, 4, report_uuid, idle, 0),
    A(0, 3, 2, cccd, RP(cccd_mouse), 0),
    A(0, 1, 2, reference, ref_mouse, 0),
    DECL(d_rumble),
    A(0, 3, 4, report_uuid, RP(usb_packet), ha_rumble),
    A(0, 1, 2, reference, ref_rumble, 0),
    A(3, 1, 16, primary, diagnostics_service, 0),
    A(0, 1, 19, declaration, d_diagnostics, 0),
    {0, 1, 16, sizeof(ha_diagnostics), diagnostics_uuid, RP(diagnostics), 0, 0},
};
const uint8_t sw1_adv_data[29] = {2,   1,    6,    3,    0x19, 0xc4, 3,   5,
                                  3,   0x12, 0x18, 0x0f, 0x18, 14,   9,   '8',
                                  'B', 'i',  't',  'D',  'o',  ' ',  'H', 'y',
                                  'b', 'r',  'i',  'd',  0};
const uint8_t sw1_scan_rsp[16] = {14,  9,   '8', 'B', 'i', 't', 'D', 'o',
                                  ' ', 'H', 'y', 'b', 'r', 'i', 'd', 0};
