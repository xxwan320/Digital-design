#include "helper.h"
#include "all-instr.h"

Operands ops_decoded;
uint32_t instr;
bool describe_only;
char assembly[96];

void decode(uint32_t pc, bool preview) {
    describe_only = preview;
    instr = mem_read(pc, 4);
    ops_decoded.opcode = instr >> 26;
    ops_decoded.func = instr & 63;
    RS = (instr >> 21) & 31;
    RT = (instr >> 16) & 31;
    RD = (instr >> 11) & 31;
    A = reg_w(RS);
    B = reg_w(RT);
    if (instr == 0x4a000000u) temu_trap(pc);
    else if (ops_decoded.opcode == 0) r_type(pc);
    else i_type(pc);
}

void checked_write(unsigned reg, int64_t value) {
    if (value < INT32_MIN || value > INT32_MAX) fault("signed overflow");
    else write_reg(reg, (uint32_t)value);
}
