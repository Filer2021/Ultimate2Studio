  /* The peer's persistent global effect is deliberately outside Hybrid's
   * journal. Model hardware changes, all profiles, reboot and USB transitions.
   * The distinct saved mode hints 2/4/5 must never replay over the live effect. */
  for (unsigned mode = 2; mode <= 5; ++mode) {
    lighting_theme = mode; /* The unchanged stock lighting-button/peer path. */
    ha_host_uart_busy = 0;
    ha_init();
    HA->link_ready = 1;
    unsigned themes = lighting_themes;
    before = writes;
    for (unsigned cycle = 0; cycle < 9; ++cycle) {
      unsigned packets = lighting_packets;
      ha_host_uart_busy = 16;
      ha_loop();
      CHECK(lighting_packets == packets); /* Never interrupt an in-flight UART. */
      ha_host_uart_busy = 0;
      ha_loop();
      CHECK(lighting_packets == packets + 1);
      CHECK(!lighting_packet[36 + 25]); /* Editor metadata never reaches peer. */
      ha_host_uart_busy = 0;
      ha_loop();
      CHECK(HA->light_applied == HA->active && lighting_packets == packets + 1);
      CHECK(lighting_theme == mode && lighting_themes == themes && writes == before);
      ha_profile_cycle();
    }
    ha_host_uart_busy = 0;
    ha_init(); /* A reboot must not reinstate a saved per-profile mode hint. */
    HA->link_ready = 1;
    ha_loop();
    CHECK(lighting_theme == mode && lighting_themes == themes && writes == before);
    ha_host_uart_busy = 0;
    ha_host_cabled = 1;
    ha_host_usb_state = 2;
    ha_loop();
    CHECK(lighting_theme == mode && lighting_themes == themes);
    ha_host_cabled = 0;
    ha_reload();
    ha_loop();
    CHECK(lighting_theme == mode && lighting_themes == themes);
  }
  /* A default palette retains the global mode as well. */
  ha_host_uart_busy = 0;
  ha_zero(&p, sizeof(p));
  CHECK(ha_save_profile(8, ha_current_crc(), &p) == 1);
  HA->active = 2;
  ha_reload();
  ha_loop();
  CHECK(!memcmp(lighting_packet + 36, factory, sizeof(factory)));
  for (unsigned i = 48; i < sizeof(lighting_packet); i++)
    CHECK(!lighting_packet[i]);
  CHECK(lighting_theme == 5);
