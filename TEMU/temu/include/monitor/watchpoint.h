#ifndef __WATCHPOINT_H__
#define __WATCHPOINT_H__

#include "common.h"

typedef struct watchpoint {
	int NO;
	struct watchpoint *next;

	bool breakpoint;
	char text[256];
	uint32_t value;
} WP;

WP *new_wp(void);
void free_wp(WP *wp);

void init_wp_pool(void);
void add_wp(const char *s, bool breakpoint);
void delete_wp(unsigned id);
void list_wp(void);
bool check_wp(bool before);

#endif
