/* SPDX-License-Identifier: MIT. Full mode/slot persistence and native ABI tests. */
uint8_t host_elite_pnp[7],host_elite_name[26];
const uint8_t stock_hid_map[113]={5,1,9,5,0xa1,1}; /* Synthetic ROM fixture; copy/padding only. */
const uint8_t stock_hid_pnp[7]={2,0xc8,0x2d,0x12,0x60,1,0};
const uint8_t stock_hid_name[26]="Synthetic native HID";
extern void elite_gatt_init(void);
extern int elite_notify_hook(uint32_t,uint32_t,const uint8_t *,int);
static void full_subscribe(unsigned index,unsigned value){
  static const uint8_t handles[]={0x1c,0x2a,0x2e,0x12,0x09};
  uint8_t p[11]={0};p[2]=5;p[6]=0x12;p[7]=handles[index];p[9]=value;
  CHECK(sw1_gatt_table[handles[index]].w==ha_subscription_write);
  CHECK(!ha_subscription_write(p));
}
static void select_slot(unsigned slot){
  s2_bt_boot_t boot;s2_cfg_load_bt(&boot);
  boot.slot=slot;boot.cfg=(boot.cfg&~S2_CFG_BT_SLOT_MASK)|(slot<<S2_CFG_BT_SLOT_SHIFT);
  CHECK(s2_cfg_save_bt(&boot,0));ha_host_latch=0;ha_init();CHECK(HA->sub_slot==slot);
}
static void settle(void){ha_host_tick+=16000u*151u;ha_subscription_poll();CHECK(HA->sub.seq==HA->sub.committed);}
static void full_tests(void){
  uint8_t request[64],reply[64];
  ha_host_usb=ha_host_cabled=ha_host_latch=ha_host_uart_busy=0;
  ha_host_ll_state=8;ha_host_encryption=5;
  select_slot(1);ha_init();
  /* Migrate the exact alpha.1 sidecar for Down without losing subscriptions. */
  uint8_t header[108],legacy[6]={'H',0,31,1,0,0};
  uint32_t latest=s2_bond_latest(header);legacy[1]=HA->sub_gen;
  uint16_t crc=ha_crc(legacy,4);legacy[4]=crc;legacy[5]=crc>>8;
  memset(record(latest+HA_SUB_OFFSET,12),255,12);memcpy(record(latest+HA_SUB_OFFSET,6),legacy,6);
  int before=writes;ha_init();CHECK(HA->cccd_pad[0] && HA->cccd_key[0] && HA->cccd_mouse[0] && writes==before);
  uint16_t settings_crc=ha_current_crc();
  for(unsigned slot=0;slot<4;slot++){
    select_slot(slot);
    unsigned expected=slot+1;
    for(unsigned i=0;i<5;i++)full_subscribe(i,(expected&(1u<<i))?(i==4?2:1):0);
    before=writes;ha_host_tick+=16000u*149u;ha_subscription_poll();CHECK(writes==before);
    settle();
  }
  for(unsigned slot=0;slot<4;slot++){
    select_slot(slot);uint8_t s,g;CHECK(ha_subscription_load(&s,&g)==slot+1 && s==slot && g==HA->sub_gen);
  }
  CHECK(ha_current_crc()==settings_crc);
  /* Every interrupted whole-table commit preserves mappings and other slots. */
  static uint8_t snapshot[2][4096];memcpy(snapshot,flash,sizeof(flash));
  uint8_t saved_header[108];s2_bond_latest(saved_header);
  for(unsigned cut=0;cut<=HA_RECORD_SIZE+12;cut++){
    memcpy(flash,snapshot,sizeof(flash));budget=cut;
    ha_subscription_save(3,HA->sub_gen,31);budget=-1;
    uint8_t slot,gen;unsigned value=ha_subscription_load(&slot,&gen);
    CHECK(value==4 || value==31);CHECK(ha_current_crc()==settings_crc);
    s2_bond_latest(header);CHECK(!memcmp(header+4,saved_header+4,23)&&!memcmp(header+30,saved_header+30,78));
    uint8_t table[12];sub_read(s2_bond_latest(header),table);
    CHECK(table[6]==1 && table[7]==2 && table[8]==3);
  }
  memcpy(flash,snapshot,sizeof(flash));ha_init();
  /* Authenticated queued writes survive reconnect and don't write in IRQ. */
  before=writes;full_subscribe(0,1);CHECK(writes==before);
  sw1_on_ble_disconnect();CHECK(!motors[0]&&!motors[1]&&!HA->cccd_pad[0]);
  sw1_on_ble_connect();CHECK(HA->cccd_pad[0]);settle();ha_init();CHECK(HA->cccd_pad[0]);
  /* Unauthenticated writes are not persisted until encryption completes. */
  ha_host_encryption=0;before=writes;full_subscribe(1,1);ha_host_tick+=16000u*200u;ha_subscription_poll();CHECK(writes==before);
  ha_host_encryption=5;ha_subscription_poll();CHECK(writes==before);settle();
  /* The USB bitmap union must never be interpreted as a pending CCCD save. */
  ha_host_cabled=1;ha_host_usb_state=2;memset(HA->uploaded,255,16);before=writes;
  ha_host_tick+=16000u*200u;ha_subscription_poll();CHECK(writes==before);
  ha_host_cabled=0;ha_init();
  /* A cancelled/partial USB upload must not become CCCD state on detach.
   * Bitmap byte 6 becomes 1 after staging byte 48; this used to look like a
   * queued subscription sequence before BLE re-init. */
  ha_host_cabled=1;ha_host_usb_state=2;
  settings_crc=ha_current_crc();
  uint8_t upload[3]={settings_crc,settings_crc>>8,0};
  packet(request,5,upload,3);CHECK(studio_management(request,64,reply)==64 && !reply[8]);
  uint8_t chunk[2]={48,0};
  packet(request,6,chunk,2);CHECK(studio_management(request,64,reply)==64 && !reply[8]);
  for(unsigned bit=0;bit<8;bit++)if(HA->sub_gen&(1u<<bit)){
    chunk[0]=40+bit;
    packet(request,6,chunk,2);CHECK(studio_management(request,64,reply)==64 && !reply[8]);
  }
  packet(request,8,chunk,0);CHECK(studio_management(request,64,reply)==64 && !reply[8]);
  CHECK(HA->upload_owned && HA->sub.seq!=HA->sub.committed);
  before=writes;ha_host_cabled=0;ha_host_tick+=16000u*200u;
  ha_subscription_poll();CHECK(writes==before); /* Even before the detach worker. */
  ha_usb_detached();CHECK(!HA->upload_owned && HA->sub.seq==HA->sub.committed);
  ha_subscription_poll();CHECK(writes==before && ha_current_crc()==settings_crc);
  ha_init();
  /* An ATT update during a blocking stock motor call must remain queued. */
  uint8_t rumble[17]={0};rumble[2]=11;rumble[10]=25;rumble[16]=1;
  ha_rumble(rumble);CHECK(HA->rumbling==2);inject_rumble=1;
  ha_loop();CHECK(HA->rumbling==2);
  ha_loop();CHECK(HA->rumbling==1 && !motors[0] && motors[1]>0);
  ha_host_tick+=16000001u;ha_loop();CHECK(!HA->rumbling && !motors[0] && !motors[1]);
  ha_rumble(rumble);ha_loop();
  ha_host_tick+=16000001u;inject_rumble=1;ha_loop();CHECK(HA->rumbling==2);
  ha_loop();CHECK(HA->rumbling==1 && !motors[0] && motors[1]>0);
  sw1_on_ble_disconnect();CHECK(!motors[0]&&!motors[1]);
  /* Native modes own the map overlay: profile reload/disconnect cannot alter it. */
  for(unsigned latch=1;latch<=8;latch++){
    ha_host_latch=latch;ha_init();elite_gatt_init();
    uint8_t map[198];memcpy(map,&HA->profile,198);
    if(latch>=5)CHECK(!memcmp(map,ha_report_map,198)&&host_elite_pnp[3]==0x13);
    else {CHECK(!memcmp(map,stock_hid_map,112)&&map[197]==0xc0&&host_elite_pnp[0]==2);for(unsigned i=112;i<197;i++)CHECK(map[i]==0x34);}
    ha_reload();CHECK(!memcmp(map,&HA->profile,198));
    sw1_on_ble_disconnect();CHECK(!memcmp(map,&HA->profile,198));
    uint8_t stock[33]={0};memset(stock+1,128,4);
    notifies=0;elite_notify_hook(0x40,0x19,stock,33);CHECK(notifies==1);
    if(latch>=5)CHECK(last_body[1]==128&&last_body[12]==1);
    else CHECK(!memcmp(last_body,stock,33));
  }
  ha_host_latch=0;ha_init();
  /* Re-pair one slot invalidates only its generation, never other slots. */
  s2_bt_boot_t b;s2_cfg_load_bt(&b);b.slot=3;CHECK(s2_cfg_save_bt(&b,1));ha_init();CHECK(!HA->cccd_pad[0]);
  select_slot(1);CHECK(HA->cccd_key[0]);
  /* Restored receiver preferences preserve every slot record and mapping. */
  uint8_t change[2];
  settings_crc=ha_current_crc();
  for(unsigned mode=0;mode<3;mode++){
    packet(request,2,change,0);CHECK(studio_management(request,64,reply)==64 && !reply[8]);
    change[0]=reply[9];change[1]=mode;
    packet(request,3,change,2);CHECK(studio_management(request,64,reply)==64 && !reply[8] && reply[9]==mode);
    CHECK(ha_current_crc()==settings_crc);
  }
  /* Old pairing-prefix writes remain safely rejected, as in alpha.1. */
  memcpy(snapshot,flash,sizeof(flash));latest=s2_bond_latest(header);header[26]=5;
  crc=s2_bond_crc(header);header[28]=crc;header[29]=crc>>8;
  memcpy(record(latest,108),header,108);before=writes;
  s2_cfg_load_bt(&b);CHECK(!s2_cfg_save_bt(&b,1) && writes==before);
  ha_profile profile;ha_get_profile(0,&profile);profile.button[0]=(ha_binding){HA_KEY,5,0,0};
  CHECK(ha_save_profile(0,ha_current_crc(),&profile)==0 && writes==before);
  memcpy(flash,snapshot,sizeof(flash));ha_init();
  /* Interrupted persistence is retried from main, not by the IRQ callback. */
  before=writes;full_subscribe(0,!HA->cccd_pad[0]);CHECK(writes==before);
  budget=0;ha_host_tick+=16000u*151u;ha_subscription_poll();CHECK(HA->sub.seq!=HA->sub.committed);
  before=writes;ha_subscription_poll();CHECK(writes==before);budget=-1;settle();
  for(unsigned i=0;i<520;i++){full_subscribe(0,i&1);settle();}
  /* Exhaust all key values/modifiers/reserved fields against the original
   * predicate, including inheritance restrictions for a Normal layer. */
  memset(&profile,0,sizeof(profile));profile.stick[0]=profile.stick[1]=(ha_stick){0,20,15,0};
  for(unsigned kind=0;kind<=6;kind++)for(unsigned value=0;value<256;value++)
    for(unsigned mod=0;mod<256;mod++)for(unsigned reserved=0;reserved<2;reserved++){
      profile.button[0]=(ha_binding){kind,value,mod,reserved};
      unsigned valid=kind==HA_KEY ? ((value==0&&mod) || (value>=4&&value<=0xa4) || (value>=0xe0&&value<=0xe7))
                     : kind==HA_PAD ? value<30&&!mod : kind==HA_MOUSE ? value>=1&&value<=5&&!mod : !value&&!mod;
      CHECK(ha_profile_valid(&profile)==(int)(!reserved && kind<=HA_OFF && valid));
      CHECK(ha_quick_valid(&profile)==(int)(!reserved && kind<=HA_INHERIT && valid));
    }
  regular_profiles_tests();
  puts("Full Hybrid: all four slot subscriptions, alpha.1 migration, interrupted saves, USB overlay isolation, shared regular profiles and native Series/DInput overlays passed (simulated IO).");
}
