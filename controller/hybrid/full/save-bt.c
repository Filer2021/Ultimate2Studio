/* SPDX-License-Identifier: MIT. Share the journal normalizer with profile saves. */
static int ha_bt_update(const s2_bt_boot_t *,unsigned);
int s2_cfg_save_bt(s2_bt_boot_t *b,uint8_t bump_mac) {
  uint8_t cur[108];uint32_t latest=s2_bond_latest(cur);
  b->mac_gen=(latest?s2_rec_mac_gen(cur,b->slot):0)+(bump_mac && b->slot<6);
  if(!bump_mac && latest && cur[26]>=6 &&
     s2_rec_mode_flags(cur)==(b->cfg&S2_CFG_MODE_MASK) &&
     cur[38]==b->slot_modes && (cur[39]&15)==(b->s2_bond_mask&15) &&
     cur[40]==b->last_mode_slots)return 1;
  return ha_bt_update(b,bump_mac);
}
