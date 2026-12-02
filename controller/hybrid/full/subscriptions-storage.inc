/* SPDX-License-Identifier: MIT. One CRC-protected subscription table, same
 * existing journal sectors. Migrate alpha.1's six-byte Down-slot record. */
#define HA_SUB_OFFSET 0x600u
#define HA_SUB_SIZE 12u
static void sub_read(uint32_t address,uint8_t p[12]) {
  if(address && s2_flash_read_bytes(address+HA_SUB_OFFSET,12,p)) {
    if(p[0]=='H' && p[1]==2 && ha_crc(p,10)==((unsigned)p[10]|((unsigned)p[11]<<8)) &&
       !((p[6]|p[7]|p[8]|p[9])&0xe0))return;
    unsigned legacy=p[0]=='H' && p[3]==1 && p[2]<=31 && ha_crc(p,4)==((unsigned)p[4]|((unsigned)p[5]<<8));
    uint8_t gen=p[1],mask=p[2];ha_zero(p,12);
    if(legacy){p[3]=gen;p[7]=mask;}
  }else ha_zero(p,12);
  p[0]='H';p[1]=2;
}
static int sub_copy(uint32_t latest,uint32_t dest,const ha_edit *edit) {
  uint8_t p[12],got[12];
  if(edit->kind==HA_SUB_EDIT)ha_copy(p,edit->profile,12);else sub_read(latest,p);
  uint16_t crc=ha_crc(p,10);p[10]=crc;p[11]=crc>>8;
  uint32_t addr=dest+HA_SUB_OFFSET;
  return s2_flash_program(addr,12,p,0)&&s2_flash_read_bytes(addr,12,got)&&!ha_compare(p,got,12);
}
uint8_t ha_subscription_load(uint8_t *slot,uint8_t *gen) {
  uint8_t header[108],p[12];uint32_t latest=s2_bond_latest(header);
  *slot=latest ? (header[30]&S2_CFG_BT_SLOT_MASK)>>S2_CFG_BT_SLOT_SHIFT : 0;
  *gen=latest ? s2_rec_mac_gen(header,*slot) : 0;
  sub_read(latest,p);return p[2+*slot]==*gen?p[6+*slot]:0;
}
static int ha_update(uint16_t,const ha_edit *);
int ha_subscription_save(uint8_t slot,uint8_t gen,uint8_t mask){
  if(slot>3||mask>31)return 0;
  uint8_t header[108],p[12];ha_source source;uint16_t crc=ha_load(&source,header);
  if((source.address?s2_rec_mac_gen(header,slot):0)!=gen)return 1;
  sub_read(source.address,p);if(p[2+slot]==gen&&p[6+slot]==mask)return 1;
  p[2+slot]=gen;p[6+slot]=mask;const ha_edit edit={(const ha_profile *)p,HA_SUB_EDIT,slot,0};
  return ha_update(crc,&edit)==1;
}
