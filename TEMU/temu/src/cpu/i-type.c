#include "helper.h"
#include "all-instr.h"

static uint32_t branch_target(uint32_t pc) {
    return pc + 4 + (uint32_t)sx16(IMM) * 4;
}

make_helper(regimm) {
    if (RT == 0) bltz(pc);
    else if (RT == 1) bgez(pc);
    else inv(pc);
}

make_helper(bltz) {
    uint32_t target = branch_target(pc);
    FORMAT("bltz %s, 0x%08x", REG_NAME(RS), target);
    transfer(target, signed32(A) < 0);
}

make_helper(bgez) {
    uint32_t target = branch_target(pc);
    FORMAT("bgez %s, 0x%08x", REG_NAME(RS), target);
    transfer(target, signed32(A) >= 0);
}

make_helper(blez) {
    if (RT) { inv(pc); return; }
    uint32_t target = branch_target(pc);
    FORMAT("blez %s, 0x%08x", REG_NAME(RS), target);
    transfer(target, signed32(A) <= 0);
}

make_helper(beq) {
    uint32_t target = branch_target(pc);
    FORMAT("beq %s, %s, 0x%08x", REG_NAME(RS), REG_NAME(RT), target);
    transfer(target, A == B);
}

make_helper(bne) {
    uint32_t target = branch_target(pc);
    FORMAT("bne %s, %s, 0x%08x", REG_NAME(RS), REG_NAME(RT), target);
    transfer(target, A != B);
}

make_helper(addi) {
    int32_t n = sx16(IMM);
    FORMAT("addi %s, %s, %d",REG_NAME(RT),REG_NAME(RS),n);
    checked_write(RT,signed32(A)+n);
}

make_helper(addiu) {
    int32_t n = sx16(IMM);
    FORMAT("addiu %s, %s, %d",REG_NAME(RT),REG_NAME(RS),n);
    write_reg(RT,A + (uint32_t)n);
}

make_helper(andi) {
    FORMAT("andi %s, %s, 0x%04x",REG_NAME(RT),REG_NAME(RS),IMM);
    write_reg(RT,A&IMM);
}

make_helper(ori) {
    FORMAT("ori %s, %s, 0x%04x",REG_NAME(RT),REG_NAME(RS),IMM);
    write_reg(RT,A|IMM);
}

make_helper(lui) {
    if (RS) { inv(pc); return; }
    FORMAT("lui %s, 0x%04x",REG_NAME(RT),IMM);
    write_reg(RT,IMM<<16);
}

static void access_memory(const char *name, size_t size, bool store) {
    int32_t n = sx16(IMM);
    uint32_t addr = A + (uint32_t)n;
    FORMAT("%s %s, %d(%s)", name, REG_NAME(RT), n, REG_NAME(RS));
    if (!mapped(addr,size)) { fault("unaligned or unmapped memory access"); return; }
    if (store) mem_write(addr,size,B);
    else {
        uint32_t value = mem_read(addr,size);
        if (size==1 && (value&128)) value |= 0xffffff00u;
        write_reg(RT,value);
    }
}

make_helper(lb) { access_memory("lb",1,false); }
make_helper(lw) { access_memory("lw",4,false); }
make_helper(sb) { access_memory("sb",1,true); }
make_helper(sw) { access_memory("sw",4,true); }
