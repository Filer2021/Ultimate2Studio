/* SPDX-License-Identifier: MIT */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "hybrid.h"

static hy_config config;
static hy_state state;
static hy_output output;
static unsigned checks;
#define CHECK(x) do { assert(x); checks++; } while (0)
static void frame(uint8_t profile, uint8_t held, uint8_t enabled) {
    hy_step(&state, &config, profile, held, enabled, &output);
}
static void init(void) {
    memset(&config, 0, sizeof(config));
    memset(&state, 0, sizeof(state));
    config.bindings[0][0] = (hy_binding){HY_KEY, 0x29, 0, 0}; /* L4 Escape */
    config.bindings[0][1] = (hy_binding){HY_MOUSE, 2, 0, 0}; /* R4 right click */
    config.bindings[0][2] = (hy_binding){HY_MOUSE, 1, 0, 0}; /* PL left click */
    config.bindings[0][3] = (hy_binding){HY_KEY, 0x04, 2, 0}; /* PR Shift+A */
    config.bindings[1][0] = (hy_binding){HY_KEY, 0x05, 0, 0};
    CHECK(hy_valid(&config));
    frame(0, 0, 1);
    CHECK(output.release && output.consumed == 15 && !output.keyboard[2]);
}
static unsigned notifications, fail_keyboard;
static uint8_t last_keyboard[8], last_mouse[4];
static int notify(void *ctx, uint8_t id, const uint8_t *data, unsigned size) {
    CHECK(ctx == &config);
    if (id == HY_KEYBOARD_ID && fail_keyboard) { fail_keyboard--; return 0x81; }
    CHECK((id == HY_KEYBOARD_ID && size == 8) || (id == HY_MOUSE_ID && size == 4));
    memcpy(id == HY_KEYBOARD_ID ? last_keyboard : last_mouse, data, size);
    notifications++;
    return 0;
}

int main(void) {
    init();
    frame(0, 15, 1);
    CHECK(output.keyboard[0] == 2 && output.keyboard[2] == 0x29 && output.keyboard[3] == 4);
    CHECK(output.mouse[0] == 3 && output.mouse[1] == 0 && output.mouse[2] == 0 && output.mouse[3] == 0);
    CHECK(output.consumed == 15);
    frame(0, 0, 1);
    CHECK(output.keyboard[0] == 0 && output.keyboard[2] == 0 && output.mouse[0] == 0);

    /* Same key on two physical buttons: releasing one must not release the other. */
    config.bindings[0][3] = config.bindings[0][0];
    frame(0, 9, 1);
    CHECK(output.keyboard[2] == 0x29 && output.keyboard[3] == 0);
    frame(0, 8, 1);
    CHECK(output.keyboard[2] == 0x29);
    frame(0, 0, 1);
    CHECK(output.keyboard[2] == 0);

    /* Gamepad pass-through and disabled are different; only the latter consumes. */
    config.bindings[0][0] = (hy_binding){HY_GAMEPAD, 0, 0, 0};
    config.bindings[0][3] = (hy_binding){HY_DISABLED, 0, 0, 0};
    frame(0, 9, 1);
    CHECK(output.consumed == 14 && !output.keyboard[2]);

    init();
    frame(0, 1, 1);
    CHECK(output.keyboard[2] == 0x29);
    frame(1, 1, 1);
    CHECK(output.release && output.keyboard[2] == 0);
    frame(1, 1, 1);
    CHECK(!output.release && output.keyboard[2] == 0); /* Held button quarantined. */
    frame(1, 0, 1); frame(1, 1, 1);
    CHECK(output.keyboard[2] == 5); /* Release/repress uses new profile. */
    frame(1, 1, 0);
    CHECK(output.release && output.consumed == 0 && output.keyboard[2] == 0);
    frame(1, 1, 1);
    CHECK(output.release && output.keyboard[2] == 0);
    frame(255, 15, 1);
    CHECK(output.release && output.consumed == 0 && output.keyboard[2] == 0);

    /* Insertion/reconnect while held must not create an unexpected key press. */
    memset(&state, 0, sizeof(state)); frame(0, 1, 1); frame(0, 1, 1);
    CHECK(output.keyboard[2] == 0);
    frame(0, 0, 1); frame(0, 1, 1);
    CHECK(output.keyboard[2] == 0x29);

    /* Modifier-only mappings and all four different keys fit six-key HID. */
    config.bindings[0][0] = (hy_binding){HY_KEY, 0, 1, 0};
    frame(0, 1, 1);
    CHECK(output.keyboard[0] == 1 && output.keyboard[2] == 0);
    for (unsigned i = 0; i < 4; i++) config.bindings[0][i] = (hy_binding){HY_KEY, (uint8_t)(4+i), 0, 0};
    frame(0, 15, 1);
    CHECK(output.keyboard[2] == 4 && output.keyboard[5] == 7 && output.keyboard[6] == 0);

    /* Versioned bounded record: no flash address is selected by this prototype. */
    uint8_t record[HY_CONFIG_SIZE];
    hy_config restored;
    CHECK(hy_encode(&config, record));
    CHECK(!memcmp(record, "U2HY\1", 5));
    CHECK(hy_decode(&restored, record, sizeof(record)));
    CHECK(!memcmp(&restored, &config, sizeof(config)));
    for (unsigned i = 0; i < sizeof(record); i++) {
        record[i] ^= 1;
        memset(&restored, 0xa5, sizeof(restored));
        CHECK(!hy_decode(&restored, record, sizeof(record)));
        CHECK(restored.initial_profile == 0xa5);
        record[i] ^= 1;
    }
    for (unsigned n = 0; n < HY_CONFIG_SIZE; n++) CHECK(!hy_decode(&restored, record, n));
    CHECK(!hy_decode(&restored, record, HY_CONFIG_SIZE + 1));
    config.initial_profile = 3; CHECK(!hy_valid(&config)); config.initial_profile = 0;
    for (unsigned kind = 0; kind < 256; kind++) {
        config.bindings[0][0] = (hy_binding){kind, 0, 0, 0};
        CHECK(hy_valid(&config) == (kind == HY_GAMEPAD || kind == HY_DISABLED));
    }
    for (unsigned value = 0; value < 256; value++) {
        config.bindings[0][0] = (hy_binding){HY_MOUSE, value, 0, 0};
        CHECK(hy_valid(&config) == (value >= 1 && value <= 5));
        config.bindings[0][0] = (hy_binding){HY_KEY, value, 0, 0};
        CHECK(hy_valid(&config) == (value >= 4 && value <= 0xa4));
    }

    /* Retry all-up on TX backpressure before any fresh key/mouse notification. */
    init();
    hy_tx tx;
    hy_tx_reset(&tx);
    frame(0, 0, 1);
    hy_transmit(&tx, &output, notify, &config);
    CHECK(notifications == 2 && tx.valid == 3 && tx.releasing == 0);
    frame(0, 3, 1);
    hy_transmit(&tx, &output, notify, &config);
    CHECK(last_keyboard[2] == 0x29 && last_mouse[0] == 2);
    unsigned previous = notifications;
    hy_transmit(&tx, &output, notify, &config);
    CHECK(notifications == previous);
    frame(1, 3, 1);
    fail_keyboard = 2;
    hy_transmit(&tx, &output, notify, &config);
    CHECK(tx.releasing == 1 && last_mouse[0] == 0 && last_keyboard[2] == 0x29);
    frame(1, 0, 1); frame(1, 1, 1);
    CHECK(output.keyboard[2] == 5);
    hy_transmit(&tx, &output, notify, &config);
    CHECK(tx.releasing == 1 && last_keyboard[2] == 0x29);
    hy_transmit(&tx, &output, notify, &config);
    CHECK(tx.releasing == 0 && last_keyboard[2] == 0);
    hy_transmit(&tx, &output, notify, &config);
    CHECK(last_keyboard[2] == 5);
    /* Retry a failed ordinary release too. */
    frame(1, 0, 1); fail_keyboard = 1;
    hy_transmit(&tx, &output, notify, &config);
    CHECK(last_keyboard[2] == 5);
    hy_transmit(&tx, &output, notify, &config);
    CHECK(last_keyboard[2] == 0);

    /* Debounce, held-button boot behavior, long hold and unsigned timer wrap. */
    hy_profile_button button = {0};
    CHECK(!hy_profile_pressed(&button, 1, 0));
    CHECK(!hy_profile_pressed(&button, 1, 100));
    CHECK(!hy_profile_pressed(&button, 0, 101));
    CHECK(!hy_profile_pressed(&button, 0, 126));
    CHECK(!hy_profile_pressed(&button, 1, 130));
    CHECK(!hy_profile_pressed(&button, 0, 135));
    CHECK(!hy_profile_pressed(&button, 1, 140));
    CHECK(!hy_profile_pressed(&button, 1, 164));
    CHECK(hy_profile_pressed(&button, 1, 165));
    CHECK(!hy_profile_pressed(&button, 1, 1000));
    button = (hy_profile_button){0};
    CHECK(!hy_profile_pressed(&button, 0, 0xfffffff0u));
    CHECK(!hy_profile_pressed(&button, 1, 0xfffffff5u));
    CHECK(hy_profile_pressed(&button, 1, 14u));
    printf("Hybrid prototype: %u checks passed; no device IO\n", checks);
    return 0;
}
