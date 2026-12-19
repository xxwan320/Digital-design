#include "helper.h"
#include "special.h"

make_helper(i_type) {
    int32_t n = sx16(IMM);
    uint32_t addr = A + (uint32_t)n, target = pc + 4 + (uint32_t)n * 4;
    const char *s = REG_NAME(RS), *t = REG_NAME(RT);
    unsigned op = ops_decoded.opcode;
    switch (op) {
    case 1:
        if (RT > 1) { inv(pc); return; }
        FORMAT("%s %s, 0x%08x", RT ? "bgez" : "bltz",s,target);
        transfer(target, RT ? signed32(A)>=0 : signed32(A)<0); break;
    case 4: case 5:
        FORMAT("%s %s, %s, 0x%08x",op==4 ? "beq":"bne",s,t,target);
        transfer(target, op==4 ? A==B : A!=B); break;
    case 6:
        if (RT) { inv(pc); return; }
        FORMAT("blez %s, 0x%08x",s,target); transfer(target,signed32(A)<=0); break;
    case 8: FORMAT("addi %s, %s, %d",t,s,n); checked_write(RT,signed32(A)+n); break;
    case 9: FORMAT("addiu %s, %s, %d",t,s,n); write_reg(RT,addr); break;
    case 12: FORMAT("andi %s, %s, 0x%04x",t,s,IMM); write_reg(RT,A&IMM); break;
    case 13: FORMAT("ori %s, %s, 0x%04x",t,s,IMM); write_reg(RT,A|IMM); break;
    case 15:
        if (RS) { inv(pc); return; }
        FORMAT("lui %s, 0x%04x",t,IMM); write_reg(RT,IMM<<16); break;
    case 32: case 35: case 40: case 43: {
        unsigned size = (op & 3) ? 4 : 1;
        bool store = (op & 8) != 0;
        FORMAT("%s %s, %d(%s)", store ? (size==1?"sb":"sw") : (size==1?"lb":"lw"),t,n,s);
        if (!mapped(addr,size)) { fault("unaligned or unmapped memory access"); return; }
        if (store) mem_write(addr,size,B);
        else {
            uint32_t value = mem_read(addr,size);
            if (size==1 && (value&128)) value |= 0xffffff00u;
            write_reg(RT,value);
        }
        break;
    }
    default: inv(pc);
    }
}
