/* SPDX-License-Identifier: MIT */
#ifndef U2_STUDIO_MANAGEMENT_H
#define U2_STUDIO_MANAGEMENT_H
#include <stdint.h>

/* Full HID reports include their ID. Payloads are at byte 9, CRC at 62. */
#define STUDIO_REPORT_SIZE 64u
#define STUDIO_PROTOCOL 1u
#define STUDIO_IDENTITY 1u
#define STUDIO_GET_24G 2u
#define STUDIO_SET_24G 3u
#define STUDIO_OK 0u
#define STUDIO_BAD_VERSION 1u
#define STUDIO_BAD_LENGTH 2u
#define STUDIO_BAD_COMMAND 3u
#define STUDIO_BAD_VALUE 4u
#define STUDIO_CONFLICT 5u
#define STUDIO_SAVE_FAILED 6u
#define STUDIO_BAD_CRC 7u

/* No allocation, transport IO or writes for packets outside our namespace. */
int studio_management(const uint8_t *request, uint32_t len, uint8_t reply[64]);
uint16_t studio_crc(const uint8_t *p, unsigned len);
#endif
