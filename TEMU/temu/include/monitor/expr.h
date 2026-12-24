#ifndef __EXPR_H__
#define __EXPR_H__

#include "common.h"

uint32_t expr(char *, bool *);

void init_regex(void);
uint32_t eval_expr(const char *s, bool *ok);
#endif
