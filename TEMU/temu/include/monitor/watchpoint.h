#pragma once
#include "common.h"
void init_wp_pool(void);
void add_wp(const char *s, bool breakpoint);
void delete_wp(unsigned id);
void list_wp(void);
bool check_wp(bool before);
