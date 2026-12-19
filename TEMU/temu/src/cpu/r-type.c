#include "helper.h"
#include "special.h"

/* Explicit sign fill avoids implementation-defined signed shifts. */
static uint32_t asr(uint32_t x, unsigned n) {
    if (!n || !(x >> 31)) return x >> n;
    return (x >> n) | (~0u << (32 - n));
}

make_helper(r_type) {
    const char *d = REG_NAME(RD), *s = REG_NAME(RS), *t = REG_NAME(RT);
    unsigned fn = ops_decoded.func;
    if ((fn == 0 || fn == 3) ? RS != 0 : SH != 0) { inv(pc); return; }
    switch (fn) {
    case 0x00:
        if (!instr) { FORMAT("nop"); return; }
        FORMAT("sll %s, %s, %u", d,t,SH); write_reg(RD,B << SH); break;
    case 0x03: FORMAT("sra %s, %s, %u", d,t,SH); write_reg(RD,asr(B,SH)); break;
    case 0x04: FORMAT("sllv %s, %s, %s", d,t,s); write_reg(RD,B << (A&31)); break;
    case 0x06: FORMAT("srlv %s, %s, %s", d,t,s); write_reg(RD,B >> (A&31)); break;
    case 0x07: FORMAT("srav %s, %s, %s", d,t,s); write_reg(RD,asr(B,A&31)); break;
    case 0x09:
        if (RT) { inv(pc); return; }
        FORMAT("jalr %s, %s", d,s);
        transfer(A,true);
        if (temu_state == RUNNING) write_reg(RD,pc + (delay_slots ? 8 : 4));
        break;
    case 0x20: FORMAT("add %s, %s, %s", d,s,t); checked_write(RD,signed32(A)+signed32(B)); break;
    case 0x21: FORMAT("addu %s, %s, %s", d,s,t); write_reg(RD,A+B); break;
    case 0x22: FORMAT("sub %s, %s, %s", d,s,t); checked_write(RD,signed32(A)-signed32(B)); break;
    case 0x24: FORMAT("and %s, %s, %s", d,s,t); write_reg(RD,A&B); break;
    case 0x25: FORMAT("or %s, %s, %s", d,s,t); write_reg(RD,A|B); break;
    case 0x26: FORMAT("xor %s, %s, %s", d,s,t); write_reg(RD,A^B); break;
    case 0x2a: FORMAT("slt %s, %s, %s", d,s,t); write_reg(RD,signed32(A)<signed32(B)); break;
    default: inv(pc);
    }
}
