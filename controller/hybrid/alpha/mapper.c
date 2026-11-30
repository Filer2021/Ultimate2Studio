/* SPDX-License-Identifier: MIT */
#include "alpha.h"
void ha_zero(void *p, unsigned n) {
  for (unsigned i = 0; i < n; i++)
    ((uint8_t *)p)[i] = 0;
}
void ha_copy(void *p, const void *q, unsigned n) {
  for (unsigned i = 0; i < n; i++)
    ((uint8_t *)p)[i] = ((const uint8_t *)q)[i];
}
uint16_t ha_crc_step(uint16_t crc, const uint8_t *p, unsigned n) {
  for (unsigned i = 0; i < n; i++) {
    crc ^= (uint16_t)p[i] << 8;
    for (unsigned j = 0; j < 8; j++)
      crc = (uint16_t)((crc << 1) ^ ((crc & 0x8000u) ? 0x1021u : 0));
  }
  return crc;
}
uint16_t ha_crc(const uint8_t *p, unsigned n) {
  return ha_crc_step(0xffffu, p, n);
}
static int ha_validate(const ha_profile *p, unsigned quick) {
  for (unsigned i = 0; i < 30; i++) {
    const ha_binding *b = &p->button[i];
    if (b->reserved || b->kind > (quick ? HA_INHERIT : HA_OFF))
      return 0;
    if (b->kind == HA_PAD) {
      if (b->value >= 30 || b->modifiers)
        return 0;
    } else if (b->kind == HA_KEY) {
      if ((!b->value && !b->modifiers) || (b->value && b->value < 4) ||
          (b->value > 0xa4u && (b->value < 0xe0u || b->value > 0xe7u)))
        return 0;
    } else if (b->kind == HA_MOUSE) {
      if (!b->value || b->value > 5 || b->modifiers)
        return 0;
    } else if (b->value || b->modifiers)
      return 0;
  }
  for (unsigned i = 0; i < 2; i++) {
    const ha_stick *s = &p->stick[i];
    unsigned source = s->activation & 0x7fu;
    if (quick && s->mode == 3) {
      if (s->speed || s->deadzone || s->activation)
        return 0;
      continue;
    }
    if ((quick && s->mode == 2) || s->mode > 2 || s->deadzone > 90 ||
        !s->speed ||
        (s->mode == 2 ? (!source || source > 22) : s->activation != 0))
      return 0;
  }
  return 1;
}
int ha_profile_valid(const ha_profile *p) { return ha_validate(p, 0); }
int ha_quick_valid(const ha_profile *p) { return ha_validate(p, 1); }
int ha_profile_for_schema(const ha_profile *p, unsigned schema) {
  if ((schema != 2 && schema != 3 && schema != 4) || !ha_profile_valid(p))
    return 0;
  if (schema == 2)
    for (unsigned s = 0; s < 2; s++)
      if (p->stick[s].mode > 1 || p->stick[s].activation ||
          p->stick[s].speed > 60)
        return 0;
  return 1;
}
void ha_effective(ha_profile *out, const ha_profile *base,
                  const ha_profile *quick, uint8_t activation,
                  uint8_t enabled) {
  ha_copy(out, base, sizeof(*out));
  if (!enabled)
    return;
  for (unsigned i = 0; i < 30; i++)
    if (quick->button[i].kind != HA_INHERIT)
      out->button[i] = quick->button[i];
  for (unsigned s = 0; s < 2; s++)
    if (quick->stick[s].mode != 3)
      out->stick[s] = quick->stick[s];
  unsigned source = activation & 0x7f;
  if (source)
    out->button[source - 1] = activation & 0x80 ? base->button[source - 1]
                                                : (ha_binding){HA_OFF, 0, 0, 0};
}
int ha_wire_valid(const uint8_t *w) {
  if (w[0] != 'U' || w[1] != '2' || w[2] != 'H' || w[3] != 'Y' ||
      (w[4] != 2 && w[4] != 3 && w[4] != 4) || w[5] >= 3 || w[6] != 128 ||
      w[7] ||
      ha_crc(w, w[4] == 4 ? 779 : 392) !=
          ((uint16_t)w[w[4] == 4 ? 779 : 392] |
           ((uint16_t)w[w[4] == 4 ? 780 : 393] << 8)))
    return 0;
  for (unsigned i = 0; i < 3; i++)
    if (!ha_profile_for_schema((const ha_profile *)(w + 8 + i * 128), w[4]))
      return 0;
  if (w[4] == 4)
    for (unsigned i = 0; i < 3; i++)
      if (!ha_quick_valid((const ha_profile *)(w + 392 + i * 128)) ||
          ((w[HA_TRIGGER_OFFSET + i] & 0x7f) > 22) ||
          w[HA_TRIGGER_OFFSET + i] == 128)
        return 0;
  return 1;
}
void ha_wire_default(uint8_t *w) {
  ha_zero(w, HA_WIRE_SIZE);
  w[0] = 'U';
  w[1] = '2';
  w[2] = 'H';
  w[3] = 'Y';
  w[4] = 4;
  w[6] = 128;
  for (unsigned p = 0; p < 3; p++)
    for (unsigned s = 0; s < 2; s++) {
      w[8 + p * 128 + 120 + s * 4 + 1] = 20;
      w[8 + p * 128 + 120 + s * 4 + 2] = 15;
    }
  /* Explicit first-alpha demonstration: L4 = Escape in profile 1 only. */
  w[8 + 20 * 4] = HA_KEY;
  w[8 + 20 * 4 + 1] = 0x29;
  for (unsigned i = 0; i < 3; i++) {
    for (unsigned b = 0; b < 30; b++)
      w[392 + i * 128 + b * 4] = HA_INHERIT;
    w[392 + i * 128 + 120] = w[392 + i * 128 + 124] = 3;
  }
  uint16_t crc = ha_crc(w, 779);
  w[779] = (uint8_t)crc;
  w[780] = (uint8_t)(crc >> 8);
}
void ha_step(ha_state *s, const ha_profile *p, uint8_t profile, uint32_t held,
             uint8_t enabled, ha_output *o) {
  ha_zero(o, sizeof(*o));
  held &= 0x3fffffffu;
  enabled = enabled && profile < 6; /* 0..2 normal, 3..5 temporary view. */
  if (!s->initialized || s->profile != profile || s->enabled != enabled) {
    s->initialized = 1;
    s->profile = profile;
    s->enabled = enabled;
    s->blocked = held;
    o->release = 1;
  }
  s->blocked &= held;
  uint32_t usable = enabled ? held & ~s->blocked : 0;
  uint32_t consumed = 0, passthrough = 0;
  for (unsigned side = 0; side < 2; side++) {
    const ha_stick *m = &p->stick[side];
    if (enabled && m->mode == 1)
      o->mouse_mask |= 1u << side;
    else if (m->mode == 2 && (m->activation & 0x7fu)) {
      uint32_t source = 1u << ((m->activation & 0x7fu) - 1);
      if (usable & source) {
        o->mouse_mask |= 1u << side;
        if (!(m->activation & 0x80u))
          consumed |= source;
        else
          passthrough |= source;
      }
    }
  }
  consumed &= ~passthrough; /* An explicit keep-output choice wins if shared. */
  o->motion_reset = s->mouse_mask != o->mouse_mask;
  s->mouse_mask = o->mouse_mask;
  o->triggers_off = (uint8_t)((consumed >> 6) & 3u);
  for (unsigned a = 0; a < 4; a++)
    if (p->button[22 + (a / 2) * 4 + (a % 2 ? 0 : 2)].kind != HA_ORIGINAL ||
        p->button[23 + (a / 2) * 4 + (a % 2 ? 0 : 2)].kind != HA_ORIGINAL ||
        (o->mouse_mask & (1u << (a / 2))))
      o->axes_off |= 1u << a;
  if (!enabled)
    return;
  unsigned keys = 0, overflow = 0;
  for (unsigned i = 0; i < 30; i++) {
    const ha_binding *b = &p->button[i];
    if (!(usable & (1u << i)) || (consumed & (1u << i)) ||
        (i >= 22 && (o->mouse_mask & (1u << ((i - 22) / 4)))))
      continue;
    if (b->kind == HA_ORIGINAL) {
      if (i < 22)
        o->pad |= 1u << i;
    } else if (b->kind == HA_PAD) {
      o->pad |= 1u << b->value;
      if (b->value == 6 || b->value == 7)
        o->trigger_force |= 1u << (b->value - 6);
    } else if (b->kind == HA_MOUSE)
      o->buttons |= 1u << (b->value - 1);
    else if (b->kind == HA_KEY) {
      o->keyboard[0] |= b->modifiers;
      if (b->value >= 0xe0) {
        o->keyboard[0] |= 1u << (b->value - 0xe0);
        continue;
      }
      unsigned j = 0;
      for (; j < keys; j++)
        if (o->keyboard[2 + j] == b->value)
          break;
      if (b->value && j == keys) {
        if (keys < 6)
          o->keyboard[2 + keys++] = b->value;
        else
          overflow = 1;
      }
    }
  }
  if (overflow)
    for (unsigned i = 2; i < 8; i++)
      o->keyboard[i] = 1; /* Defined HID ErrorRollOver, no overrun. */
}
static int diff(const uint8_t *a, const uint8_t *b, unsigned n) {
  for (unsigned i = 0; i < n; i++)
    if (a[i] != b[i])
      return 1;
  return 0;
}
static int8_t clamp(int16_t v) {
  return v > 127 ? 127 : v < -127 ? -127 : (int8_t)v;
}
void ha_transmit(ha_tx *t, const ha_output *o, uint8_t available,
                 ha_notify notify, void *ctx) {
  available &= 3;
  uint8_t added = available & (uint8_t)~t->available;
  t->releasing = (t->releasing | added) & available;
  t->valid &= (uint8_t)~added;
  t->available = available;
  if (o->release) {
    t->releasing = available;
    t->valid = 0;
    t->pending_x = t->pending_y = 0;
  }
  uint8_t zero[8] = {0};
  if (t->releasing) {
    if ((t->releasing & 1) && !notify(ctx, 6, zero, 8)) {
      ha_zero(t->keyboard, 8);
      t->valid |= 1;
      t->releasing &= ~1u;
    }
    if ((t->releasing & 2) && !notify(ctx, 7, zero, 4)) {
      t->buttons = 0;
      t->valid |= 2;
      t->releasing &= ~2u;
    }
    return;
  }
  if ((available & 1) &&
      (!(t->valid & 1) || diff(t->keyboard, o->keyboard, 8)) &&
      !notify(ctx, 6, o->keyboard, 8)) {
    ha_copy(t->keyboard, o->keyboard, 8);
    t->valid |= 1;
  }
  int8_t dx = clamp(t->pending_x), dy = clamp(t->pending_y);
  uint8_t m[4] = {o->buttons, (uint8_t)dx, (uint8_t)dy, 0};
  if ((available & 2) &&
      (!(t->valid & 2) || t->buttons != o->buttons || dx || dy) &&
      !notify(ctx, 7, m, 4)) {
    t->buttons = o->buttons;
    t->valid |= 2;
    t->pending_x -= dx;
    t->pending_y -= dy;
  }
  if (!(available & 2))
    t->pending_x = t->pending_y = 0;
}
uint32_t ha_physical(uint32_t raw, const uint8_t axes[4], const uint8_t tr[2]) {
  static const uint8_t bit[22] = {13, 12, 4,  5, 10, 11, 14, 15, 1,  2,  3,
                                  0,  27, 17, 9, 8,  7,  6,  25, 26, 21, 30};
  uint32_t held = 0;
  for (unsigned i = 0; i < 22; i++)
    if (raw & (1u << bit[i]))
      held |= 1u << i;
  if (tr[0] > 127)
    held |= 1u << 6;
  if (tr[1] > 127)
    held |= 1u << 7;
  for (unsigned s = 0; s < 2; s++) {
    unsigned base = 22 + s * 4;
    int x = (int)axes[s * 2] - 128, y = (int)axes[s * 2 + 1] - 128;
    if (y < -64)
      held |= 1u << base;
    if (y > 64)
      held |= 1u << (base + 1);
    if (x < -64)
      held |= 1u << (base + 2);
    if (x > 64)
      held |= 1u << (base + 3);
  }
  return held;
}
void ha_pack(uint8_t r[38], const ha_output *o, const uint8_t stock[33],
             const ha_profile *p) {
  ha_zero(r, 38);
  for (unsigned a = 0; a < 4; a++) {
    uint16_t value = (uint16_t)(stock[1 + a] * 257u);
    if (o->axes_off & (1u << a))
      value = 32768;
    unsigned base = 22 + (a / 2) * 4 + (a % 2 ? 0 : 2);
    uint32_t neg = o->pad & (1u << base), pos = o->pad & (1u << (base + 1));
    if (neg || pos)
      value = neg && pos ? 32768 : neg ? 0 : 65535;
    r[a * 2] = (uint8_t)value;
    r[a * 2 + 1] = (uint8_t)(value >> 8);
  }
  for (unsigned i = 0; i < 2; i++) {
    uint8_t v =
        p->button[6 + i].kind == HA_ORIGINAL && !(o->triggers_off & (1u << i))
            ? (i ? stock[5] : stock[6])
            : 0;
    if (o->trigger_force & (1u << i))
      v = 255;
    uint16_t t = (uint16_t)(v * 4u + (v >> 6));
    r[8 + i * 2] = (uint8_t)t;
    r[9 + i * 2] = (uint8_t)(t >> 8);
  }
  int x = !!(o->pad & (1u << 17)) - !!(o->pad & (1u << 16)),
      y = !!(o->pad & (1u << 15)) - !!(o->pad & (1u << 14));
  static const uint8_t hats[9] = {8, 1, 2, 7, 0, 3, 6, 5, 4};
  r[12] = hats[(y + 1) * 3 + x + 1];
  static const uint8_t button[22] = {0,   1,   3,   4,   6,   7,  255, 255,
                                     13,  14,  10,  11,  2,   12, 255, 255,
                                     255, 255, 255, 255, 255, 255};
  for (unsigned i = 0; i < 22; i++)
    if (button[i] != 255 && (o->pad & (1u << i)))
      r[13 + button[i] / 8] |= 1u << (button[i] % 8);
  if (o->pad & (1u << 21))
    r[16] |= 1;
  if (o->pad & (1u << 18))
    r[16] |= 2;
  if (o->pad & (1u << 20))
    r[16] |= 4;
  if (o->pad & (1u << 19))
    r[16] |= 8;
  ha_copy(r + 22, stock + 14, 12);
}
void ha_motion(ha_runtime *r, const ha_profile *profile, const uint8_t axes[4],
               uint16_t ms, uint8_t mask) {
  if (ms > 25)
    ms = 25;
  for (unsigned s = 0; s < 2; s++)
    if (mask & (1u << s)) {
      const ha_stick *m = &profile->stick[s];
      int dead = m->deadzone * 127 / 100;
      for (unsigned a = 0; a < 2; a++) {
        int v = (int)axes[s * 2 + a] - 128, sign = v < 0 ? -1 : 1;
        if (v < 0)
          v = -v;
        if (v > 127)
          v = 127;
        if (v <= dead)
          continue;
        r->motion[a] +=
            sign * (v - dead) * (int32_t)m->speed * 20 * ms / (127 - dead);
      }
    }
  int dx = r->motion[0] / 1000, dy = r->motion[1] / 1000;
  r->motion[0] -= dx * 1000;
  r->motion[1] -= dy * 1000;
  int32_t px = (int32_t)r->tx.pending_x + dx,
          py = (int32_t)r->tx.pending_y + dy;
  r->tx.pending_x = px > 2048 ? 2048 : px < -2048 ? -2048 : (int16_t)px;
  r->tx.pending_y = py > 2048 ? 2048 : py < -2048 ? -2048 : (int16_t)py;
}
