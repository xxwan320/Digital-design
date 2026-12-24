#include "helper.h"
#include "special.h"

/* Explicit sign fill avoids implementation-defined signed shifts. */
static uint32_t asr(uint32_t x, unsigned n) {
    if (!n || !(x >> 31)) return x >> n;
    return (x >> n) | (~0u << (32 - n));
}


make_helper(sll) {
    if (!instr) { FORMAT("nop"); return; }
    FORMAT("sll %s, %s, %u", REG_NAME(RD),REG_NAME(RT),SH);
    write_reg(RD,op_src2->val << SH);
}

make_helper(sra) {
    FORMAT("sra %s, %s, %u", REG_NAME(RD),REG_NAME(RT),SH);
    write_reg(RD,asr(op_src2->val,SH));
}

make_helper(sllv) {
    FORMAT("sllv %s, %s, %s", REG_NAME(RD),REG_NAME(RT),REG_NAME(RS));
    write_reg(RD,op_src2->val << (A&31));
}

make_helper(srlv) {
    FORMAT("srlv %s, %s, %s", REG_NAME(RD),REG_NAME(RT),REG_NAME(RS));
    write_reg(RD,op_src2->val >> (A&31));
}

make_helper(srav) {
    FORMAT("srav %s, %s, %s", REG_NAME(RD),REG_NAME(RT),REG_NAME(RS));
    write_reg(RD,asr(op_src2->val,A&31));
}

make_helper(jalr) {
    if (RT) { inv(pc); return; }
    FORMAT("jalr %s, %s", REG_NAME(RD),REG_NAME(RS));
    transfer(A,true);
    if (temu_state == RUNNING) write_reg(RD,pc + (delay_slots ? 8 : 4));
}

make_helper(add) {
    FORMAT("add %s, %s, %s", REG_NAME(RD),REG_NAME(RS),REG_NAME(RT));
    checked_write(RD,signed32(A)+signed32(op_src2->val));
}

make_helper(addu) {
    FORMAT("addu %s, %s, %s", REG_NAME(RD),REG_NAME(RS),REG_NAME(RT));
    write_reg(RD,A+op_src2->val);
}

make_helper(sub) {
    FORMAT("sub %s, %s, %s", REG_NAME(RD),REG_NAME(RS),REG_NAME(RT));
    checked_write(RD,signed32(A)-signed32(op_src2->val));
}

make_helper(and) {
    FORMAT("and %s, %s, %s", REG_NAME(RD),REG_NAME(RS),REG_NAME(RT));
    write_reg(RD,A&op_src2->val);
}

make_helper(or) {
    FORMAT("or %s, %s, %s", REG_NAME(RD),REG_NAME(RS),REG_NAME(RT));
    write_reg(RD,A|op_src2->val);
}

make_helper(xor) {
    FORMAT("xor %s, %s, %s", REG_NAME(RD),REG_NAME(RS),REG_NAME(RT));
    write_reg(RD,A^op_src2->val);
}

make_helper(slt) {
    FORMAT("slt %s, %s, %s", REG_NAME(RD),REG_NAME(RS),REG_NAME(RT));
    write_reg(RD,signed32(A)<signed32(op_src2->val));
}
