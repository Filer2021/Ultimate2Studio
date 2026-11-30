/* SPDX-License-Identifier: MIT. Bounded 32-bit division for the freestanding
 * TC32 image. Avoid pulling unrelated 64-bit/float helpers from old libgcc. */
#include <stdint.h>
static uint32_t quotient(uint32_t a, uint32_t b, uint32_t *remainder) {
  uint32_t q = 0, bit = 1, d = b;
  if (b) {
    while (!(d & 0x80000000u) && d <= (a >> 1)) {
      d <<= 1;
      bit <<= 1;
    }
    while (bit) {
      if (a >= d) {
        a -= d;
        q |= bit;
      }
      d >>= 1;
      bit >>= 1;
    }
  }
  if (remainder)
    *remainder = a;
  return q;
}
uint32_t __udivsi3(uint32_t a, uint32_t b) { return quotient(a, b, 0); }
uint32_t __umodsi3(uint32_t a, uint32_t b) {
  uint32_t r;
  quotient(a, b, &r);
  return r;
}
int32_t __divsi3(int32_t a, int32_t b) {
  uint32_t q = quotient(a < 0 ? 0u - (uint32_t)a : (uint32_t)a,
                        b < 0 ? 0u - (uint32_t)b : (uint32_t)b, 0);
  return (int32_t)((a < 0) != (b < 0) ? 0u - q : q);
}
int32_t __modsi3(int32_t a, int32_t b) {
  uint32_t r;
  quotient(a < 0 ? 0u - (uint32_t)a : (uint32_t)a,
           b < 0 ? 0u - (uint32_t)b : (uint32_t)b, &r);
  return (int32_t)(a < 0 ? 0u - r : r);
}
