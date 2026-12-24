#ifndef __COMMON_H__
#define __COMMON_H__

#include <stdlib.h>
#include <stdbool.h>

#include "debug.h"
#include "macro.h"

#include <stdint.h>
#include <assert.h>
#include <string.h>


#pragma pack (1)
typedef union {
	uint32_t _4;
	uint32_t _3	: 24;
	uint16_t _2;
	uint8_t _1;
} unalign;
#pragma pack ()


#endif
