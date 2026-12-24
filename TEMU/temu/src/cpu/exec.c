#include "helper.h"
#include "all-instr.h"

Operands ops_decoded;
uint32_t instr;
bool describe_only;
char assembly[96];

static make_helper(_2byte_esc);

op_fun opcode_table[64] = {
/* 0x00 */ _2byte_esc, regimm, inv, inv,
/* 0x04 */ beq, bne, blez, inv,
/* 0x08 */ addi, addiu, inv, inv,
/* 0x0c */ andi, ori, inv, lui,
/* 0x10 */ inv, inv, temu_trap, inv,
/* 0x14 */ inv, inv, inv, inv,
/* 0x18 */ inv, inv, inv, inv,
/* 0x1c */ inv, inv, inv, inv,
/* 0x20 */ lb, inv, inv, lw,
/* 0x24 */ inv, inv, inv, inv,
/* 0x28 */ sb, inv, inv, sw,
/* 0x2c */ inv, inv, inv, inv,
/* 0x30 */ inv, inv, inv, inv,
/* 0x34 */ inv, inv, inv, inv,
/* 0x38 */ inv, inv, inv, inv,
/* 0x3c */ inv, inv, inv, inv,
};

op_fun _2byte_opcode_table[64] = {
/* 0x00 */ sll, inv, inv, sra,
/* 0x04 */ sllv, inv, srlv, srav,
/* 0x08 */ inv, jalr, inv, inv,
/* 0x0c */ inv, inv, inv, inv,
/* 0x10 */ inv, inv, inv, inv,
/* 0x14 */ inv, inv, inv, inv,
/* 0x18 */ inv, inv, inv, inv,
/* 0x1c */ inv, inv, inv, inv,
/* 0x20 */ add, addu, sub, inv,
/* 0x24 */ and, or, xor, inv,
/* 0x28 */ inv, inv, slt, inv,
/* 0x2c */ inv, inv, inv, inv,
/* 0x30 */ inv, inv, inv, inv,
/* 0x34 */ inv, inv, inv, inv,
/* 0x38 */ inv, inv, inv, inv,
/* 0x3c */ inv, inv, inv, inv,
};


make_helper(exec) {
    instr = instr_fetch(pc, 4);
    ops_decoded.opcode = instr >> 26;
    ops_decoded.func = 0;
    op_src1->type = OP_TYPE_REG;
    op_src1->reg = (instr & RS_MASK) >> (RT_SIZE + IMM_SIZE);
    op_src1->val = reg_w(RS);
    op_src2->type = OP_TYPE_IMM;
    op_src2->imm = IMM;
    op_src2->val = IMM;
    op_dest->type = OP_TYPE_REG;
    op_dest->reg = RT;
    opcode_table[ops_decoded.opcode](pc);
}

static make_helper(_2byte_esc) {
    ops_decoded.func = instr & FUNC_MASK;
    op_src2->type = OP_TYPE_REG;
    op_src2->reg = RT;
    op_src2->val = reg_w(RT);
    op_dest->reg = (instr & RD_MASK) >> (SHAMT_SIZE + FUNC_SIZE);
    unsigned fn = ops_decoded.func;
    if ((fn == 0 || fn == 3) ? RS != 0 : SH != 0) { inv(pc); return; }
    _2byte_opcode_table[fn](pc);
}

/* The debugger uses the same decoder without committing a write or transfer. */
void decode(uint32_t pc, bool preview) {
    describe_only = preview;
    exec(pc);
    describe_only = false;
}

void checked_write(unsigned reg, int64_t value) {
    if (value < INT32_MIN || value > INT32_MAX) fault("signed overflow");
    else write_reg(reg, (uint32_t)value);
}
