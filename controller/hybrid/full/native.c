/* SPDX-License-Identifier: MIT. Native Bluetooth retains the stock HOGP table.
 * The inactive Hybrid mapper provides its map buffer, with no added runtime RAM.
 * Series descriptor / rumble calculations: ClosetPie107 and contributors, MIT. */
#include "alpha.h"
extern int stock_gatt_notify(uint16_t,uint16_t,const uint8_t *,int);
extern const uint8_t stock_hid_map[113],stock_hid_pnp[7],stock_hid_name[26];
#ifdef HOST_TEST
extern uint8_t host_elite_pnp[7],host_elite_name[26];
#define elite_pnp_ram host_elite_pnp
#define elite_name_ram host_elite_name
#else
extern uint8_t elite_pnp_ram[7],elite_name_ram[26];
#endif
const uint8_t elite_adv_data[30]={
  16,0x08,'8','B','i','t','D','o',' ','U','2','W',' ','X','b','o','x',
  2,0x01,0x06,3,0x19,0xc4,0x03,5,0x02,0x12,0x18,0x0f,0x18};
const uint8_t elite_scan_rsp[28]="\x17\x09" "8BitDo Ultimate 2 Xbox";
static const uint8_t series_pnp[7]={2,0x5e,4,0x13,0x0b,9,5};
void elite_gatt_init(void) {
  uint8_t *map=(uint8_t *)&HA->profile;
  unsigned series=S2_STOCK_BT>=S2_BT_ELITE_LATCH;
  if(series) ha_copy(map,ha_report_map,198);
  else {
    ha_copy(map,stock_hid_map,112);
    for(unsigned i=112;i<197;i++)map[i]=0x34; /* Padding global items, no main item. */
    map[197]=0xc0;
  }
  ha_copy(elite_pnp_ram,series?series_pnp:stock_hid_pnp,7);
  elite_pnp_ram[0]=2;
  ha_copy(elite_name_ram,series?elite_scan_rsp+2:stock_hid_name,26);
#ifndef HOST_TEST
  *(volatile uint8_t *)0x00845a14u=series?3:5;
#endif
}
int elite_notify_hook(uint32_t conn,uint32_t handle,const uint8_t *value,int len){
  uint8_t report[16];
  if(S2_STOCK_BT>=S2_BT_ELITE_LATCH){elite_pack_report(report,value);value=report;len=16;}
  return stock_gatt_notify(conn,handle,value,len);
}
