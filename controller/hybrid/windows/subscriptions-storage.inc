/* SPDX-License-Identifier: MIT. Sidecar in the existing ping-pong sectors.
 * Settings wire schema/CRC stay unchanged. Sidecar is committed before header. */
#define HA_SUB_OFFSET 0x600u
#define HA_SUB_SIZE 6u
static void sub_read(uint32_t address, uint8_t p[HA_SUB_SIZE]) {
  if (!address || !s2_flash_read_bytes(address+HA_SUB_OFFSET,HA_SUB_SIZE,p) ||
      p[0] != 'H' || p[3] != 1 || p[2] > 31 ||
      ha_crc(p,4) != ((uint16_t)p[4] | ((uint16_t)p[5]<<8))) {
    ha_zero(p,HA_SUB_SIZE);p[0]='H';p[3]=1;
  }
}
static int sub_copy(uint32_t latest,uint32_t dest,const ha_edit *edit) {
  uint8_t p[HA_SUB_SIZE];
  if (edit->kind == HA_SUB_EDIT) ha_copy(p,edit->profile,HA_SUB_SIZE);
  else sub_read(latest,p);
  uint16_t crc=ha_crc(p,4);p[4]=(uint8_t)crc;p[5]=(uint8_t)(crc>>8);
  if (!s2_flash_program(dest+HA_SUB_OFFSET,HA_SUB_SIZE,p,0)) return 0;
  uint8_t got[HA_SUB_SIZE];
  return s2_flash_read_bytes(dest+HA_SUB_OFFSET,HA_SUB_SIZE,got) && !ha_compare(p,got,HA_SUB_SIZE);
}
uint8_t ha_subscription_load(uint8_t *slot,uint8_t *gen) {
  uint8_t header[108],p[HA_SUB_SIZE];
  uint32_t latest=s2_bond_latest(header);
  *slot=1;*gen=latest ? s2_rec_mac_gen(header,1) : 0;
  sub_read(latest,p);
  return p[1]==*gen ? p[2] : 0;
}
/* ha_update() is defined later in this TU. All callers of save run in main. */
static int ha_update(uint16_t,const ha_edit *);
int ha_subscription_save(uint8_t slot,uint8_t gen,uint8_t mask) {
  if (slot!=1 || mask>31) return 0;
  uint8_t header[108],p[HA_SUB_SIZE];ha_source source;
  uint16_t crc=ha_load(&source,header);
  if ((source.address ? s2_rec_mac_gen(header,slot) : 0) != gen) return 1;
  sub_read(source.address,p);
  if (p[1]==gen && p[2]==mask) return 1;
  p[1]=gen;p[2]=mask;
  const ha_edit edit={(const ha_profile *)p,HA_SUB_EDIT,0,0};
  return ha_update(crc,&edit)==1;
}
