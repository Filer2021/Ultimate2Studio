/* SPDX-License-Identifier: MIT */
#include "hybrid.h"

static void clear(uint8_t *p, unsigned size) {
    for (unsigned i = 0; i < size; i++) p[i] = 0;
}
static int same(const uint8_t *a, const uint8_t *b, unsigned size) {
    for (unsigned i = 0; i < size; i++) if (a[i] != b[i]) return 0;
    return 1;
}
static uint16_t crc16(const uint8_t *p, unsigned size) {
    uint16_t crc = 0xffffu;
    for (unsigned i = 0; i < size; i++) {
        crc ^= (uint16_t)p[i] << 8;
        for (unsigned bit = 0; bit < 8; bit++)
            crc = (uint16_t)((crc << 1) ^ ((crc & 0x8000u) ? 0x1021u : 0));
    }
    return crc;
}

int hy_valid(const hy_config *c) {
    if (c->initial_profile >= HY_PROFILES) return 0;
    for (unsigned p = 0; p < HY_PROFILES; p++) for (unsigned i = 0; i < HY_BUTTONS; i++) {
        const hy_binding *b = &c->bindings[p][i];
        if (b->reserved || b->kind > HY_DISABLED) return 0;
        if (b->kind == HY_KEY) {
            /* Exclude HID error/rollover codes, but allow modifier-only chords. */
            if ((b->value && b->value < 4) || b->value > 0xa4u ||
                (!b->value && !b->modifiers)) return 0;
        } else if (b->kind == HY_MOUSE) {
            if (b->value < 1 || b->value > 5 || b->modifiers) return 0;
        } else if (b->value || b->modifiers) return 0;
    }
    return 1;
}

int hy_encode(const hy_config *c, uint8_t out[HY_CONFIG_SIZE]) {
    if (!hy_valid(c)) return 0;
    clear(out, HY_CONFIG_SIZE);
    out[0] = 'U'; out[1] = '2'; out[2] = 'H'; out[3] = 'Y';
    out[4] = 1; out[5] = c->initial_profile; out[6] = 48;
    for (unsigned p = 0; p < 3; p++) for (unsigned i = 0; i < 4; i++) {
        const hy_binding *b = &c->bindings[p][i];
        unsigned off = 8 + p * 16 + i * 4;
        out[off] = b->kind; out[off + 1] = b->value; out[off + 2] = b->modifiers;
    }
    uint16_t crc = crc16(out, 56);
    out[56] = (uint8_t)crc; out[57] = (uint8_t)(crc >> 8);
    return 1;
}

int hy_decode(hy_config *c, const uint8_t *in, unsigned size) {
    if (size != HY_CONFIG_SIZE || in[0] != 'U' || in[1] != '2' || in[2] != 'H' ||
        in[3] != 'Y' || in[4] != 1 || in[6] != 48 || in[7] ||
        crc16(in, 56) != ((uint16_t)in[56] | ((uint16_t)in[57] << 8))) return 0;
    hy_config candidate;
    candidate.initial_profile = in[5];
    for (unsigned p = 0; p < 3; p++) for (unsigned i = 0; i < 4; i++) {
        unsigned off = 8 + p * 16 + i * 4;
        hy_binding *b = &candidate.bindings[p][i];
        b->kind = in[off]; b->value = in[off + 1];
        b->modifiers = in[off + 2]; b->reserved = in[off + 3];
    }
    if (!hy_valid(&candidate)) return 0;
    for (unsigned i = 0; i < sizeof(candidate); i++)
        ((uint8_t *)c)[i] = ((const uint8_t *)&candidate)[i];
    return 1;
}

void hy_step(hy_state *s, const hy_config *c, uint8_t profile,
             uint8_t held, uint8_t enabled, hy_output *out) {
    clear((uint8_t *)out, sizeof(*out));
    held &= 15u;
    enabled = enabled && profile < 3;
    if (!s->initialized || s->enabled != enabled || s->profile != profile) {
        s->initialized = 1; s->enabled = enabled; s->profile = profile;
        s->blocked = held;
        out->release = 1;
    }
    s->blocked &= held;
    if (!enabled) return;
    unsigned keys = 0;
    for (unsigned i = 0; i < 4; i++) {
        const hy_binding *b = &c->bindings[profile][i];
        if (b->kind != HY_GAMEPAD) out->consumed |= (uint8_t)(1u << i);
        if (!(held & (1u << i)) || (s->blocked & (1u << i))) continue;
        if (b->kind == HY_MOUSE) out->mouse[0] |= (uint8_t)(1u << (b->value - 1));
        else if (b->kind == HY_KEY) {
            out->keyboard[0] |= b->modifiers;
            unsigned j = 0;
            for (; j < keys; j++) if (out->keyboard[2 + j] == b->value) break;
            if (b->value && j == keys) out->keyboard[2 + keys++] = b->value;
        }
    }
}

void hy_tx_reset(hy_tx *tx) {
    clear((uint8_t *)tx, sizeof(*tx));
    tx->releasing = 3;
}

static void send(hy_tx *tx, hy_notify notify, void *ctx, uint8_t bit,
                 uint8_t report, uint8_t *last, const uint8_t *value, unsigned size) {
    if (!(tx->valid & bit) || !same(last, value, size)) {
        if (notify(ctx, report, value, size) != 0) return;
        for (unsigned i = 0; i < size; i++) last[i] = value[i];
        tx->valid |= bit;
    }
    tx->releasing &= (uint8_t)~bit;
}

void hy_transmit(hy_tx *tx, const hy_output *out, hy_notify notify, void *ctx) {
    if (out->release) {
        tx->releasing = 3;
        tx->valid = 0;
    }
    if (tx->releasing) {
        static const uint8_t zero[8] = {0};
        if (tx->releasing & 1) send(tx, notify, ctx, 1, HY_KEYBOARD_ID, tx->keyboard, zero, 8);
        if (tx->releasing & 2) send(tx, notify, ctx, 2, HY_MOUSE_ID, tx->mouse, zero, 4);
        return; /* Never enqueue fresh presses ahead of an all-up barrier. */
    }
    send(tx, notify, ctx, 1, HY_KEYBOARD_ID, tx->keyboard, out->keyboard, 8);
    send(tx, notify, ctx, 2, HY_MOUSE_ID, tx->mouse, out->mouse, 4);
}

int hy_profile_pressed(hy_profile_button *b, uint8_t down, uint32_t now) {
    down = !!down;
    if (!b->initialized) {
        b->initialized = 1; b->raw = b->stable = down; b->since = now;
        return 0; /* A button already held during boot must be released first. */
    }
    if (down != b->raw) { b->raw = down; b->since = now; }
    if ((uint32_t)(now - b->since) < 25 || b->stable == b->raw) return 0;
    b->stable = b->raw;
    return down;
}
