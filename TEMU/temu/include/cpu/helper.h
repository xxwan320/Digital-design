#ifndef __HELPER_H__
#define __HELPER_H__

#include "monitor.h"
#include "operand.h"

#define FUNC_MASK 0x0000003F
#define RS_MASK 0x03E00000
#define RT_MASK 0x001F0000
#define RD_MASK 0x0000F800
#define SHAMT_MASK 0x000007C0
#define IMM_MASK 0x0000FFFF
#define INDEX_MASK 0x03FFFFFF

#define OPCODE_SIZE 6
#define FUNC_SIZE 6
#define RS_SIZE 5
#define RT_SIZE 5
#define RD_SIZE 5
#define SHAMT_SIZE 5
#define IMM_SIZE 16
#define INDEX_SIZE 26

#define REG_NAME(index) regfile[index]

/* Each instruction helper receives the current PC. */
#define make_helper(name) void name(uint32_t pc)

static inline uint32_t instr_fetch(uint32_t addr, size_t len) {
	return mem_read(addr, len);
}

/* shared by all helper function */
extern Operands ops_decoded;

#define op_src1 (&ops_decoded.src1)
#define op_src2 (&ops_decoded.src2)
#define op_dest (&ops_decoded.dest)


make_helper(exec);
typedef void (*op_fun)(uint32_t);
extern op_fun opcode_table[64], _2byte_opcode_table[64];
#define print_asm(...) snprintf(assembly, sizeof assembly, __VA_ARGS__)
extern uint32_t instr, next_pc;
extern bool describe_only, in_slot;
#define RS (ops_decoded.src1.reg)
#define RT ((instr & RT_MASK) >> IMM_SIZE)
#define RD (ops_decoded.dest.reg)
#define A (ops_decoded.src1.val)
#define B (reg_w(RT))
#define IMM (instr & 0xffffu)
#define SH ((instr >> 6) & 31u)
#define FORMAT(...) do { print_asm(__VA_ARGS__); if (describe_only) return; } while(0)
static inline int32_t sx16(uint32_t x) { return (int32_t)((x & 65535u) ^ 32768u) - 32768; }
static inline int64_t signed32(uint32_t x) { return (int64_t)(x ^ 0x80000000u) - 2147483648LL; }
void write_reg(unsigned reg, uint32_t value);
void transfer(uint32_t target, bool taken);
void checked_write(unsigned reg, int64_t value);
void decode(uint32_t pc, bool preview);

#endif
