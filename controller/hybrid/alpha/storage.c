/* Streamed journal extension. Included after the unchanged 108-byte bond codec.
 * Only the two existing journal sectors are used; no full record on the stack.
 */
typedef struct {
  uint32_t address;
  uint16_t crc;
  uint8_t schema, initial;
} ha_source;
typedef struct {
  const ha_profile *profile;
  uint8_t kind, index, value;
} ha_edit;
enum { HA_COPY, HA_PROFILE_EDIT, HA_INITIAL_EDIT, HA_TRIGGER_EDIT };
static unsigned ha_length(unsigned schema) {
  return schema == 5   ? HA_LIGHT_WIRE_SIZE
         : schema == 4 ? HA_WIRE_SIZE
                       : HA_LEGACY_WIRE_SIZE;
}
static unsigned ha_banks(unsigned schema) {
  return schema == 5 ? 9u : schema == 4 ? 6u : 3u;
}
static uint8_t ha_default_byte(unsigned bank, unsigned off) {
  if (bank >= 6)
    return 0;
  if (bank >= 3)
    return (off < 120 ? off % 4 == 0 : off == 120 || off == 124)
               ? (off < 120 ? HA_INHERIT : 3)
               : 0;
  if (off == 121 || off == 125)
    return 20;
  if (off == 122 || off == 126)
    return 15;
  if (!bank && off == 80)
    return HA_KEY;
  if (!bank && off == 81)
    return 0x29;
  return 0;
}
static int ha_source_at(ha_source *s, uint32_t addr, const uint8_t *header) {
  s->address = addr;
  s->schema = s->initial = 0;
  s->crc = 0;
  if (!addr || header[26] < 6 || header[41] != HA_MARKER)
    return 1;
  uint8_t h[8], tail[2];
  if (!s2_flash_read_bytes(addr + 108, 8, h))
    return 0;
  s->schema = h[4];
  s->initial = h[5];
  if (!s2_flash_read_bytes(addr + 108 + ha_length(s->schema) - 2, 2, tail))
    return 0;
  s->crc = (uint16_t)tail[0] | ((uint16_t)tail[1] << 8);
  return 1;
}
static int ha_chunk(const ha_source *s, unsigned schema, const ha_edit *edit,
                    unsigned off, unsigned n, uint8_t *out) {
  unsigned end = 8 + ha_banks(schema) * 128;
  while (n) {
    unsigned count = n;
    if (off < 8) {
      uint8_t h[8] = {'U', '2', 'H', 'Y', (uint8_t)schema, s->initial, 128, 0};
      if (edit->kind == HA_INITIAL_EDIT)
        h[5] = edit->value;
      if (count > 8 - off)
        count = 8 - off;
      ha_copy(out, h + off, count);
    } else if (off < end) {
      unsigned bank = (off - 8) / 128, pos = (off - 8) % 128;
      if (count > 128 - pos)
        count = 128 - pos;
      if (edit->kind == HA_PROFILE_EDIT && edit->index == bank)
        ha_copy(out, (const uint8_t *)edit->profile + pos, count);
      else if (s->schema && bank < ha_banks(s->schema)) {
        if (!s2_flash_read_bytes(s->address + 108 + 8 + bank * 128 + pos, count,
                                 out))
          return 0;
      } else
        for (unsigned i = 0; i < count; i++)
          out[i] = ha_default_byte(bank, pos + i);
    } else {
      if (off + n > end + 3)
        return 0;
      if (s->schema >= 4) {
        if (!s2_flash_read_bytes(s->address + 108 + 8 +
                                     ha_banks(s->schema) * 128 + off - end,
                                 count, out))
          return 0;
      } else
        ha_zero(out, count);
      if (edit->kind == HA_TRIGGER_EDIT && edit->index + end >= off &&
          edit->index + end < off + count)
        out[edit->index + end - off] = edit->value;
    }
    n -= count;
    off += count;
    out += count;
  }
  return 1;
}
static uint16_t ha_generated_crc(const ha_source *s) {
  uint8_t buf[64];
  uint16_t crc = 0xffff;
  const ha_edit edit = {0, HA_COPY, 0, 0};
  for (unsigned off = 0; off < HA_LIGHT_WIRE_SIZE - 2;) {
    unsigned n = HA_LIGHT_WIRE_SIZE - 2 - off;
    if (n > sizeof(buf))
      n = sizeof(buf);
    if (!ha_chunk(s, 5, &edit, off, n, buf))
      return 0;
    crc = ha_crc_step(crc, buf, n);
    off += n;
  }
  return crc;
}
static int ha_flash_valid(uint32_t addr, uint8_t header[108]) {
  if (!s2_flash_read_bytes(addr, 108, header) || !s2_bond_valid(header))
    return 0;
  if (header[26] < 6 || header[41] != HA_MARKER)
    return 1;
  uint8_t h[8], tail[3];
  ha_profile p;
  if (!s2_flash_read_bytes(addr + 108, 8, h) || h[0] != 'U' || h[1] != '2' ||
      h[2] != 'H' || h[3] != 'Y' || (h[4] < 2 || h[4] > 5) || h[5] >= 3 ||
      h[6] != 128 || h[7])
    return 0;
  uint16_t crc = ha_crc(h, 8);
  for (unsigned bank = 0; bank < ha_banks(h[4]); bank++) {
    if (!s2_flash_read_bytes(addr + 116 + bank * 128, 128, (uint8_t *)&p) ||
        !(bank < 3   ? ha_profile_for_schema(&p, h[4])
          : bank < 6 ? ha_quick_valid(&p)
                     : ha_light_valid(&p)))
      return 0;
    crc = ha_crc_step(crc, (const uint8_t *)&p, 128);
  }
  if (h[4] >= 4) {
    if (!s2_flash_read_bytes(addr + 108 + 8 + ha_banks(h[4]) * 128, 3, tail))
      return 0;
    for (unsigned i = 0; i < 3; i++)
      if ((tail[i] & 0x7f) > 22 || tail[i] == 128)
        return 0;
    crc = ha_crc_step(crc, tail, 3);
  }
  return s2_flash_read_bytes(addr + 108 + ha_length(h[4]) - 2, 2, tail) &&
         crc == ((uint16_t)tail[0] | ((uint16_t)tail[1] << 8));
}
static int ha_commit(uint32_t latest, uint8_t header[108],
                     const ha_edit *edit) {
  ha_source source;
  uint8_t old_header[108];
  if (latest && !s2_flash_read_bytes(latest, 108, old_header))
    return 0;
  if (!ha_source_at(&source, latest, old_header))
    return 0;
  unsigned schema = edit->kind == HA_COPY && source.schema ? source.schema : 5;
  unsigned len = ha_length(schema), dest = latest == S2_BOND_SECTOR
                                               ? S2_BOND_BACKUP_SECTOR
                                               : S2_BOND_SECTOR;
  header[41] = HA_MARKER;
  uint16_t base_crc = s2_bond_crc(header);
  header[28] = (uint8_t)base_crc;
  header[29] = (uint8_t)(base_crc >> 8);
  if (!s2_flash_program(dest, 0, 0, 1))
    return 0;
  uint8_t buf[128], verify[128];
  uint16_t crc = 0xffff;
  for (unsigned off = 0; off < len - 2;) {
    unsigned n = len - 2 - off, page = 256 - ((dest + 108 + off) & 255);
    if (n > 128)
      n = 128;
    if (n > page)
      n = page;
    if (!ha_chunk(&source, schema, edit, off, n, buf))
      return 0;
    crc = ha_crc_step(crc, buf, n);
    if (!s2_flash_program(dest + 108 + off, n, buf, 0))
      return 0;
    off += n;
  }
  buf[0] = (uint8_t)crc;
  buf[1] = (uint8_t)(crc >> 8);
  if (!s2_flash_program(dest + 108 + len - 2, 2, buf, 0) ||
      !s2_flash_program(dest, 108, header, 0))
    return 0; /* Commit point last. */
  if (!s2_flash_read_bytes(dest, 108, verify))
    return 0;
  for (unsigned i = 0; i < 108; i++)
    if (verify[i] != header[i])
      return 0;
  for (unsigned off = 0; off < len - 2;) {
    unsigned n = len - 2 - off;
    if (n > 128)
      n = 128;
    if (!ha_chunk(&source, schema, edit, off, n, buf) ||
        !s2_flash_read_bytes(dest + 108 + off, n, verify))
      return 0;
    for (unsigned i = 0; i < n; i++)
      if (buf[i] != verify[i])
        return 0;
    off += n;
  }
  return ha_flash_valid(dest, verify);
}
static int ha_shared_commit(uint32_t latest, uint8_t header[108]) {
  const ha_edit edit = {0, HA_COPY, 0, 0};
  return ha_commit(latest, header, &edit);
}
static uint16_t ha_load(ha_source *source, uint8_t header[108]) {
  uint32_t latest = s2_bond_latest(header);
  ha_source_at(source, latest, header);
  return source->schema ? source->crc : ha_generated_crc(source);
}
uint16_t ha_get_profile(unsigned slot, ha_profile *p) {
  uint8_t header[108];
  ha_source source;
  uint16_t crc = ha_load(&source, header);
  const ha_edit edit = {0, HA_COPY, 0, 0};
  ha_chunk(&source, 5, &edit, 8 + (slot < 9 ? slot : 0) * 128, 128,
           (uint8_t *)p);
  return crc;
}
__attribute__((section(".cave_elite.usb"))) uint8_t ha_initial(void) {
  uint8_t header[108];
  ha_source source;
  ha_load(&source, header);
  return source.initial;
}
uint16_t ha_current_crc(void) {
  uint8_t header[108];
  ha_source source;
  return ha_load(&source, header);
}
uint8_t ha_get_quick(unsigned slot) {
  uint8_t header[108], v = 0;
  ha_source source;
  ha_load(&source, header);
  const ha_edit edit = {0, HA_COPY, 0, 0};
  if (slot < 3)
    ha_chunk(&source, 5, &edit, 1160 + slot, 1, &v);
  return v;
}
static int ha_update(uint16_t expected, const ha_edit *edit) {
  uint8_t header[108];
  ha_source source;
  if (ha_load(&source, header) != expected)
    return -1;
  if (edit->kind == HA_PROFILE_EDIT) {
    uint8_t current[128];
    const ha_edit copy = {0, HA_COPY, 0, 0};
    ha_chunk(&source, 5, &copy, 8 + edit->index * 128, 128, current);
    unsigned changed = 0;
    for (unsigned i = 0; i < 128; i++)
      changed |= current[i] ^ ((const uint8_t *)edit->profile)[i];
    if (!changed)
      return 1;
  } else if (edit->kind == HA_INITIAL_EDIT && source.initial == edit->value)
    return 1;
  else if (edit->kind == HA_TRIGGER_EDIT &&
           ha_get_quick(edit->index) == edit->value)
    return 1;
  s2_bt_boot_t b;
  s2_rec_decode(header, source.address != 0, &b);
  uint8_t generation =
      source.address ? (uint8_t)(s2_bond_generation(header) + 1) : 0;
  if (!source.address)
    ha_zero(header, 108);
  if (header[26] < 6)
    ha_zero(header + 42, 66);
  for (unsigned i = 0; i < 6; i++)
    header[32 + i] = source.address ? s2_rec_mac_gen(header, (uint8_t)i) : 0;
  header[0] = 'S';
  header[1] = '2';
  header[2] = 'B';
  header[3] = 'D';
  header[26] = 6;
  header[27] = generation;
  header[30] =
      (b.cfg & S2_CFG_MODE_MASK) | ((b.s2_bond_mask & 8) ? S2_CFG_HAS_BOND : 0);
  header[31] = 0;
  header[38] = b.slot_modes;
  header[39] = b.s2_bond_mask;
  header[40] = b.last_mode_slots;
  return ha_commit(source.address, header, edit);
}
int ha_save_profile(unsigned slot, uint16_t crc, const ha_profile *p) {
  if (slot >= 9 || !(slot < 3   ? ha_profile_valid(p)
                     : slot < 6 ? ha_quick_valid(p)
                                : ha_light_valid(p)))
    return 0;
  const ha_edit edit = {p, HA_PROFILE_EDIT, (uint8_t)slot, 0};
  return ha_update(crc, &edit);
}
int ha_save_initial(unsigned slot, uint16_t crc) {
  if (slot >= 3)
    return 0;
  const ha_edit edit = {0, HA_INITIAL_EDIT, 0, (uint8_t)slot};
  return ha_update(crc, &edit);
}
int ha_save_quick(unsigned slot, uint16_t crc, uint8_t activation) {
  if (slot >= 3 || (activation & 0x7f) > 22 || activation == 128)
    return 0;
  const ha_edit edit = {0, HA_TRIGGER_EDIT, (uint8_t)slot, activation};
  return ha_update(crc, &edit);
}
