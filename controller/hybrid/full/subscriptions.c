/* SPDX-License-Identifier: MIT. Authenticated HOGP subscriptions, IRQ queues only. */
#include "alpha.h"
#define SUB_DELAY (16000u * 150u)
extern uint32_t ha_clock(void);
extern int ha_encrypted(void);
extern uint8_t ha_subscription_load(uint8_t *, uint8_t *);
extern int ha_subscription_save(uint8_t, uint8_t, uint8_t);
static uint8_t mask(void) {
  const uint8_t *p = (const uint8_t *)HA + offsetof(ha_runtime, cccd_pad);
  unsigned out = 0;
  for (unsigned i = 0; i < 5; ++i)
    if (p[2*i] & (i == 4 ? 2 : 1)) out |= 1u << i;
  return (uint8_t)out;
}
static void apply(uint8_t m) {
  uint8_t *p = (uint8_t *)HA + offsetof(ha_runtime, cccd_pad);
  for (unsigned i = 0; i < 5; ++i) {
    p[2*i] = (m & (1u << i)) ? (i == 4 ? 2 : 1) : 0;
    p[2*i+1] = 0;
  }
}
static void enqueue(void) {
  uint8_t m = mask();
  HA->sub.mask = m;
  HA->sub.gen = HA->sub_gen;
  uint8_t next = HA->sub.seq + 1;
  if (next == HA->sub.committed) ++next;
  HA->sub.seq = next;
  HA->sub.due = ha_clock();
}
__attribute__((section(".cave_elite.sub"))) void ha_subscription_restore(void) {
  apply(ha_subscription_load(&HA->sub_slot, &HA->sub_gen));
  HA->aux_control = 1;
}
int ha_subscription_write(void *packet) {
  const uint8_t *p = packet;
  static const uint8_t handles[5] = {0x1c,0x2a,0x2e,0x12,0x09};
  if (HA->magic != HA_INIT_MAGIC || p[2] != 5 || p[3] || p[8] ||
      (p[6] != 0x12 && p[6] != 0x52)) return 0x0d;
  unsigned i;
  for (i = 0; i < 5 && p[7] != handles[i]; ++i) {}
  if (i == 5 || p[10] || (p[9] != 0 && p[9] != (i == 4 ? 2 : 1))) return 0x13;
  uint8_t *value = (uint8_t *)HA + offsetof(ha_runtime, cccd_pad) + 2*i;
  value[0] = p[9]; value[1] = 0;
  HA->sub_seen = ha_encrypted() ? 2 : 1;
  if (HA->sub_seen == 2) { enqueue(); HA->sub_seen = 0; }
  return 0;
}
__attribute__((section(".cave_elite.sub"))) void ha_subscription_connect(void) {
  /* A rapid disconnect/reconnect must not discard an authenticated queued save.
   * This copies only subscription metadata; input/motion state always resets. */
  ha_sub_pending pending = HA->sub;
  ha_init();
  HA->sub = pending;
  if (HA->sub.seq != HA->sub.committed && HA->sub.gen == HA->sub_gen)
    apply(HA->sub.mask);
}
void ha_subscription_disconnect(void) {
  if (HA->sub_seen == 2) enqueue();
  HA->sub_seen = 0;
  HA->sub.due = ha_clock() - SUB_DELAY;
  HA->link_ready = HA->rumbling = 0;
  HA->control = HA->aux_control = 1;
  apply(0);
  ha_reload();
}
__attribute__((section(".cave_elite.sub"))) void ha_subscription_poll(void) {
  if (HA->upload_owned || !ha_active()) return; /* Also gate the detach-before-reconnect boundary. */
  if (HA->sub_seen && ha_encrypted()) { HA->sub_seen = 0; enqueue(); }
  if ((uint32_t)(ha_clock()-HA->sub.due) < SUB_DELAY) return;
  uint8_t seq = HA->sub.seq;
  if (seq == HA->sub.committed) return;
  uint8_t gen = HA->sub.gen, m = HA->sub.mask;
  if (seq != HA->sub.seq) return;
  if (ha_subscription_save(HA->sub_slot,gen,m)) HA->sub.committed = seq;
  else HA->sub.due = ha_clock();
}
