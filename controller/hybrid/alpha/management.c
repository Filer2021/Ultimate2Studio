/* SPDX-License-Identifier: MIT. Profile writes are staged, CAS guarded and
 * verified. */
#include "alpha.h"
static uint16_t read16(const uint8_t *p) {
  return (uint16_t)p[0] | ((uint16_t)p[1] << 8);
}
static void crc_reply(uint8_t *r, uint16_t c, uint8_t *n) {
  r[0] = (uint8_t)c;
  r[1] = (uint8_t)(c >> 8);
  *n = 2;
}
int ha_command(uint8_t cmd, const uint8_t *p, unsigned n, uint8_t *r,
               uint8_t *rn) {
  ha_ensure();
  if (cmd == 10) {
    if (n)
      return 2;
    ha_profile value;
    crc_reply(r, ha_get_profile(0, &value), rn);
    r[2] = ha_initial();
    r[3] = HA->active;
    r[4] = 4;
    *rn = 5;
    return 0;
  }
  if (cmd ==
      4) { /* profile, byte offset, byte count -> global CRC + exact bytes */
    if (n != 3 || p[0] >= 6 || !p[2] || p[2] > 48 ||
        (unsigned)p[1] + p[2] > 128)
      return 2;
    ha_profile value;
    uint16_t crc = ha_get_profile(p[0], &value);
    crc_reply(r, crc, rn);
    ha_copy(r + 2, ((uint8_t *)&value) + p[1], p[2]);
    *rn += p[2];
    return 0;
  }
  if (cmd == 5) {
    if (n != 3 || p[2] >= 6)
      return 2;
    uint16_t crc = ha_get_profile(p[2], &HA->staging);
    HA->staging_valid = 0;
    if (crc != read16(p))
      return 5;
    HA->staging_crc = crc;
    HA->staging_slot = p[2];
    ha_zero(HA->uploaded, 16);
    HA->staging_valid = 1;
    HA->quick_dirty = 1;
    return 0;
  }
  if (cmd == 6) {
    if (n < 2 || n > 49 || (unsigned)p[0] + n - 1 > 128)
      return 2;
    if (!HA->staging_valid)
      return 5;
    ha_copy(((uint8_t *)&HA->staging) + p[0], p + 1, n - 1);
    for (unsigned i = p[0]; i < p[0] + n - 1; i++)
      HA->uploaded[i / 8] |= 1u << (i % 8);
    return 0;
  }
  if (cmd == 7) {
    if (n != 3 || p[2] >= 6)
      return 2;
    if (!HA->staging_valid || p[2] != HA->staging_slot ||
        read16(p) != HA->staging_crc)
      return 5;
    for (unsigned i = 0; i < 16; i++)
      if (HA->uploaded[i] != 255)
        return 2;
    HA->staging_valid = 0;
    if (!(p[2] < 3 ? ha_profile_valid(&HA->staging)
                   : ha_quick_valid(&HA->staging)))
      return 4;
    int ok = ha_save_profile(p[2], read16(p), &HA->staging);
    if (ok <= 0)
      return ok < 0 ? 5 : 6;
    uint16_t crc = ha_get_profile(p[2], &HA->staging);
    crc_reply(r, crc, rn);
    ha_reload();
    return 0;
  }
  if (cmd == 8) {
    if (n)
      return 2;
    HA->staging_valid = 0;
    return 0;
  }
  if (cmd == 9) {
    if (n != 3 || p[2] >= 3)
      return 2;
    int ok = ha_save_initial(p[2], read16(p));
    if (ok <= 0)
      return ok < 0 ? 5 : 6;
    ha_profile value;
    crc_reply(r, ha_get_profile(p[2], &value), rn);
    return 0;
  }
  if (cmd == 11) {
    if (n)
      return 2;
    ha_profile value;
    crc_reply(r, ha_get_profile(0, &value), rn);
    for (unsigned i = 0; i < 3; i++)
      r[2 + i] = ha_get_quick(i);
    *rn = 5;
    return 0;
  }
  if (cmd == 12) {
    if (n != 4 || p[2] >= 3)
      return 2;
    int ok = ha_save_quick(p[2], read16(p), p[3]);
    if (ok <= 0)
      return ok < 0 ? 5 : 6;
    ha_profile value;
    crc_reply(r, ha_get_profile(0, &value), rn);
    ha_reload();
    return 0;
  }
  return 3;
}
