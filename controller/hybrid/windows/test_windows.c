/* SPDX-License-Identifier: MIT. Included by the real storage/IO host harness. */
static void subscribe(unsigned index, unsigned value) {
  static const uint8_t handles[] = {0x1c,0x2a,0x2e,0x12,0x09};
  uint8_t packet[11] = {0};
  packet[2]=5; packet[6]=0x12; packet[7]=handles[index]; packet[9]=value;
  CHECK(sw1_gatt_table[handles[index]].w == ha_subscription_write);
  CHECK(ha_subscription_write(packet)==0);
}
static void subscription_snapshot(uint8_t *mask) {
  uint8_t slot,gen;
  *mask=ha_subscription_load(&slot,&gen);
  CHECK(slot==1 && gen==HA->sub_gen);
}
static void settle_subscriptions(void) {
  ha_host_tick += 16000u*151u;
  ha_subscription_poll();
  CHECK(HA->sub.seq==HA->sub.committed);
}
static void windows_tests(void) {
  extern void elite_pack_report(uint8_t[16],const uint8_t[33]);
  extern int elite_decode_rumble(const uint8_t *,uint8_t *);
  /* Independent expected values for every analog byte and digital bit. */
  uint8_t native[33]={0},series[16],rumble[17]={0},motor[2];
  for(unsigned value=0;value<256;value++) {
    memset(native,(int)value,sizeof(native));elite_pack_report(series,native);
    for(unsigned axis=0;axis<4;axis++)
      CHECK(series[2*axis]==value && series[2*axis+1]==value);
    unsigned trigger=value*4u+value/64u;
    CHECK((unsigned)(series[8]|(series[9]<<8))==trigger);
    CHECK((unsigned)(series[10]|(series[11]<<8))==trigger);
    CHECK(series[12]==(value<8?value+1:0));
    CHECK(series[13]==(value&0xdb) && series[14]==(value&0x7c) &&
          series[15]==((value>>7)&1));
    rumble[2]=11;rumble[10]=(uint8_t)value;rumble[11]=(uint8_t)value;
    for(unsigned looping=0;looping<2;looping++) {
      rumble[16]=(uint8_t)looping;
      unsigned expected;
      if(value>=100) expected=255;
      else if(looping) expected=(value*164)/64;
      else {expected=0;while(expected<255 && (2*(expected+1)-1)*(2*(expected+1)-1)<=value*2601) expected++;}
      CHECK(elite_decode_rumble(rumble,motor) && motor[0]==expected && motor[1]==expected);
    }
  }
  ha_host_cabled=ha_host_usb=ha_host_uart_busy=0;
  ha_host_ll_state=8; ha_host_encryption=0;
  ha_init();
  int old_writes=writes;
  uint8_t old_mask,mask;
  subscription_snapshot(&old_mask);
  /* CCCDs written before authentication are RAM-only until encryption. */
  for(unsigned i=0;i<5;i++) subscribe(i,i==4?2:1);
  CHECK(writes==old_writes);
  ha_host_tick+=16000u*200u;
  ha_subscription_poll();
  CHECK(writes==old_writes);
  subscription_snapshot(&mask); CHECK(mask==old_mask);
  ha_host_encryption=5;
  ha_subscription_poll();
  CHECK(writes==old_writes);
  settle_subscriptions();
  subscription_snapshot(&mask); CHECK(mask==31);
  /* Cold reconnect receives no CCCD writes, as on bonded Windows hosts. */
  ha_init();
  CHECK(HA->cccd_pad[0]==1 && HA->cccd_key[0]==1 && HA->cccd_mouse[0]==1 &&
        HA->cccd_bat[0]==1 && HA->cccd_service[0]==2);
  old_writes=writes; settle_subscriptions(); CHECK(writes==old_writes);
  uint8_t packet[11]={0}; packet[2]=5;packet[6]=0x12;packet[7]=0x1c;packet[9]=3;
  CHECK(ha_subscription_write(packet)==0x13);
  packet[9]=1;packet[2]=4;
  CHECK(ha_subscription_write(packet)==0x0d);
  settle_subscriptions(); CHECK(writes==old_writes);
  /* An unsubscribe is persistent, not confused with missing data. */
  subscribe(0,0); settle_subscriptions(); ha_init();
  CHECK(!HA->cccd_pad[0] && HA->cccd_key[0]);
  /* Repeated identical subscriptions do not wear flash. */
  old_writes=writes; subscribe(1,1); settle_subscriptions(); CHECK(writes==old_writes);
  /* Pending authenticated changes survive rapid disconnect/connect. */
  subscribe(0,1); subscribe(2,0);
  sw1_on_ble_disconnect();
  CHECK(!HA->cccd_pad[0] && !motors[0] && !motors[1]);
  sw1_on_ble_connect(); CHECK(HA->cccd_pad[0] && !HA->cccd_mouse[0]);
  settle_subscriptions(); ha_init();
  CHECK(HA->cccd_pad[0] && !HA->cccd_mouse[0]);
  /* Normal settings commits preserve subscription sidecar and settings CRC. */
  ha_profile profile; uint16_t crc=ha_get_profile(0,&profile);
  profile.button[1]=(ha_binding){HA_KEY,0x29,0,0};
  CHECK(ha_save_profile(0,crc,&profile)==1);
  subscription_snapshot(&old_mask);
  s2_bt_boot_t boot; s2_cfg_load_bt(&boot);boot.cfg^=2;
  CHECK(s2_cfg_save_bt(&boot,0));
  subscription_snapshot(&mask); CHECK(mask==old_mask);
  /* Every interrupted sidecar commit keeps mappings, RGB, bond prefix and CRC.
   * The recovered subscription may be old or new, never an invalid value. */
  static uint8_t before[2][4096]; memcpy(before,flash,sizeof(flash));
  uint8_t saved_header[108],header[108];
  s2_bond_latest(saved_header);
  uint16_t settings_crc=ha_current_crc();
  for(unsigned cut=0;cut<=HA_RECORD_SIZE+6;cut++) {
    memcpy(flash,before,sizeof(flash));budget=(int)cut;
    ha_subscription_save(1,HA->sub_gen,old_mask^4);
    budget=-1;
    CHECK(ha_current_crc()==settings_crc);
    s2_bond_latest(header);
    CHECK(!memcmp(header+4,saved_header+4,23) &&
          !memcmp(header+30,saved_header+30,78));
    subscription_snapshot(&mask);CHECK(mask==old_mask || mask==(old_mask^4));
  }
  memcpy(flash,before,sizeof(flash));
  /* Flash failures retry later; callbacks themselves never perform flash IO. */
  ha_init();old_writes=writes;subscribe(2,1);CHECK(writes==old_writes);
  budget=0;ha_host_tick+=16000u*151u;ha_subscription_poll();
  CHECK(HA->sub.seq!=HA->sub.committed);
  old_writes=writes;ha_subscription_poll();CHECK(writes==old_writes);
  budget=-1;settle_subscriptions();
  /* A new pairing generation invalidates old CCCDs and stale pending saves. */
  unsigned gen=HA->sub_gen;
  s2_cfg_load_bt(&boot);boot.slot=1;
  CHECK(s2_cfg_save_bt(&boot,1));
  CHECK(ha_subscription_save(1,(uint8_t)gen,31));
  ha_init(); CHECK(!HA->cccd_pad[0] && HA->sub_gen==(uint8_t)(gen+1));
  /* Corrupted sidecars are ignored without writing or losing profile data. */
  CHECK(ha_subscription_save(1,HA->sub_gen,31));
  uint32_t latest=s2_bond_latest(header);
  record(latest+HA_SUB_OFFSET,6)[4]^=1;
  old_writes=writes;ha_init();CHECK(!HA->cccd_pad[0] && writes==old_writes);
  CHECK(ha_current_crc()==settings_crc);
  /* A v5 bond prefix is explicitly read-only in this limited test build. */
  latest=s2_bond_latest(header);header[26]=5;
  uint16_t prefix_crc=s2_bond_crc(header);header[28]=prefix_crc;header[29]=prefix_crc>>8;
  memcpy(record(latest,108),header,108);
  old_writes=writes;
  s2_cfg_load_bt(&boot);CHECK(!s2_cfg_save_bt(&boot,1));
  profile.button[2]=(ha_binding){HA_KEY,5,0,0};
  CHECK(ha_save_profile(0,ha_current_crc(),&profile)==0 && writes==old_writes);
  memcpy(flash,before,sizeof(flash));ha_init();
  /* IRQ queue sequence wraps safely when each batch has been committed. */
  for(unsigned i=0;i<520;i++) {
    subscribe(0,i&1);settle_subscriptions();
    subscription_snapshot(&mask);CHECK((mask&1)==(i&1));
  }
  /* Both services subscribe independently. Suspend of one must not gate other. */
  subscribe(0,1);subscribe(1,1);subscribe(2,1);
  uint8_t stock[33]={0};memset(stock+1,128,4);
  HA->control=0;HA->aux_control=1;
  notifies=0;ha_capture(stock,33);
  CHECK(notifies>0 && first_handle!=HA_PAD_HANDLE);
  HA->control=1;HA->aux_control=0;
  notifies=0;ha_capture(stock,33);CHECK(notifies==1 && first_handle==HA_PAD_HANDLE);
  HA->control=HA->aux_control=0;
  notifies=0;ha_capture(stock,33);CHECK(!notifies);
  puts("Windows experiment: subscription reconnect, independent suspend, byte-interrupted journal and profile preservation passed (simulated IO).");
}
