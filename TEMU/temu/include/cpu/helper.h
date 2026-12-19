#pragma once
#include "monitor.h"
#include "operand.h"
#define make_helper(name) void name(uint32_t pc)
#define REG_NAME(i) regfile[i]
extern Operands ops_decoded;
extern uint32_t instr, next_pc;
extern bool describe_only, in_slot;
#define RS (ops_decoded.src1.reg)
#define RT (ops_decoded.src2.reg)
#define RD (ops_decoded.dest.reg)
#define A (ops_decoded.src1.val)
#define B (ops_decoded.src2.val)
#define IMM (instr & 0xffffu)
#define SH ((instr >> 6) & 31u)
#define FORMAT(...) do { snprintf(assembly, sizeof assembly, __VA_ARGS__); if (describe_only) return; } while(0)
static inline int32_t sx16(uint32_t x) { return (int32_t)((x & 65535u) ^ 32768u) - 32768; }
static inline int64_t signed32(uint32_t x) { return (int64_t)(x ^ 0x80000000u) - 2147483648LL; }
void write_reg(unsigned reg, uint32_t value);
void transfer(uint32_t target, bool taken);
void checked_write(unsigned reg, int64_t value);
void decode(uint32_t pc, bool preview);
