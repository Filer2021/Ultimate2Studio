/* Simulated ROM/config IO with distinguishable legacy and current RGB/maps. */
static void regular_profiles_tests(void) {
  model_tuning = 1;
  const uint32_t enabled = 0x20200911u;
  memset(saved_windows, 0, sizeof(saved_windows));
  memset(saved_android, 0x44, sizeof(saved_android));
  for (unsigned s = 0; s < 3; ++s) {
    memcpy(saved_windows + 4*s, &enabled, 4);
    memcpy(saved_android + 4*s, &enabled, 4);
    for (unsigned i = 224+92*s; i < 224+92*(s+1); ++i)
      saved_windows[i] = (uint8_t)(0x50+s+i%9);
    uint8_t *p = saved_windows + 1208 + 12*s;
    memcpy(p, &enabled, 4); p[4] = 0x80+s;
    p = saved_windows + 1244 + 16*s;
    memcpy(p, &enabled, 4); p[4] = 0x90+s; p[12] = 7;
    p = saved_windows + 1292 + 100*s;
    memcpy(p, &enabled, 4);
    for (unsigned i = 0; i < 24; ++i) p[4+4*i] = (uint8_t)(0xa0+s+i);
  }
  uint32_t selection = 3u | (1u << 16);
  memcpy(saved_windows + 16, &selection, 4);
  selection = 1u | (1u << 16);
  memcpy(saved_android + 16, &selection, 4);
  uint8_t legacy[1592]; memcpy(legacy, saved_android, sizeof(legacy));
  ha_host_cabled = ha_host_usb = ha_host_uart_busy = 0;
  ha_host_usb_state = 2;
  unsigned old_android_reads = android_reads;
  int old_writes = writes, old_erases = erases;
  uint16_t crc = ha_current_crc();
  /* Cold boot and profile changes in both native protocols, all four slots.
   * A stale RAM bank must be repaired once, without restoring the old palette. */
  for (unsigned latch = 1; latch <= 8; ++latch) {
    ha_host_latch = latch;
    ha_init();
    for (unsigned slot = 0; slot < 3; ++slot) {
      selection = 3u | (slot << 16);
      memcpy(saved_windows + 16, &selection, 4);
      ha_host_stock_bank = 1;
      unsigned loads = profile_loads;
      ha_usb_detached();
      CHECK(ha_host_stock_bank == 3 && profile_loads == loads+1);
      CHECK(!memcmp(ha_host_shared_runtime, saved_windows+224+92*slot, 92));
      CHECK(!memcmp(lighting_packet+36, saved_windows+1208+12*slot, 12));
      CHECK(!memcmp(lighting_packet+48, saved_windows+1244+16*slot, 16));
      CHECK(!memcmp(lighting_packet+64, saved_windows+1292+100*slot, 100));
      ha_host_cabled = 1; ha_usb_detached();
      ha_host_cabled = 0; ha_usb_detached();
      CHECK(profile_loads == loads+1 && ha_host_stock_bank == 3);
    }
  }
  /* Hybrid -> USB -> Hybrid, with a different 24-pixel Hybrid ornament. */
  ha_host_latch = 0; ha_host_cabled = 0; ha_init();
  ha_profile light; make_lighting(&light, 4);
  uint8_t *rgb = (uint8_t *)&light;
  for (unsigned i = 0; i < 24; ++i) rgb[32+4*i] = 0x10+i;
  CHECK(ha_save_profile(6, ha_current_crc(), &light) == 1);
  crc = ha_current_crc();
  old_writes = writes; old_erases = erases;
  HA->active = 0; ha_reload(); HA->link_ready = 1;
  ha_host_uart_busy = 0; ha_loop();
  CHECK(!memcmp(lighting_packet+64, rgb+28, 100));
  ha_host_cabled = 1; ha_usb_detached();
  CHECK(!HA->shared_loaded && ha_host_stock_bank == 3);
  CHECK(!memcmp(lighting_packet+64, saved_windows+1292+2*100, 100));
  ha_host_cabled = 0; ha_host_uart_busy = 0;
  ha_usb_detached(); ha_loop();
  CHECK(HA->shared_loaded && !memcmp(lighting_packet+64, rgb+28, 100));
  CHECK(android_reads == old_android_reads && !memcmp(legacy, saved_android, sizeof(legacy)));
  CHECK(writes == old_writes && erases == old_erases && ha_current_crc() == crc);
  model_tuning = 0;
  ha_host_latch = ha_host_cabled = ha_host_uart_busy = 0;
  ha_init();
}
