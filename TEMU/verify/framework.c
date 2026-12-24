/* Build with the course sources except main.c. Run in an isolated directory. */
#include "helper.h"
#include "all-instr.h"
#include "watchpoint.h"
#include "expr.h"

/* Redeclarations intentionally check source compatibility. */
void cpu_exec(uint32_t);
void restart(void);
void init_monitor(int, char **);
uint32_t expr(char *, bool *);

int main(int argc, char **argv) {
    init_monitor(argc, argv);
    restart();
    assert(cpu.pc == ENTRY_START);
    assert(opcode_table[13] == ori && opcode_table[15] == lui);
    assert(_2byte_opcode_table[36] == and && _2byte_opcode_table[32] == add);
    assert(_2byte_opcode_table[6] == srlv && _2byte_opcode_table[9] == jalr);
    assert(instr_fetch(cpu.pc, 4) == 0x3c108001u);
    cpu_exec(1);
    assert(cpu.pc == ENTRY_START+4 && reg_w(R_S0) == 0x80010000u);
    bool ok;
    uint32_t (*evaluate)(char *, bool *) = expr;
    char text[] = "$s0+4";
    assert(evaluate(text, &ok) == 0x80010004u && ok);

    WP *p[32];
    for (int i=0; i<32; ++i) {
        p[i]=new_wp();
        assert(p[i] && p[i]->NO == i);
        if (i) assert(p[i-1]->next == p[i]);
    }
    assert(!new_wp());
    free_wp(p[2]);
    free_wp(p[9]);
    assert(new_wp()==p[2] && new_wp()==p[9]);
    init_wp_pool();

    /* Cross an 8-byte burst and a 1 KiB row, preserving both neighbours. */
    for (uint32_t a=0x10007; a<=0x103ff; a+=0x3f8) {
        dram_write(a-1,1,0xaa);
        dram_write(a+4,1,0xbb);
        dram_write(a,4,0x12345678);
        assert(dram_read(a,4)==0x12345678 && hw_mem[a]==0x78);
        assert(dram_read(a-1,1)==0xaa && dram_read(a+4,1)==0xbb);
    }
    mem_write(0x80010000u,4,0xdeadbeef);
    assert(mem_read(0x80010000u,4)==0xdeadbeef);
    restart();
    assert(mem_read(0x80010000u,4)==0 && mem_read(0x80010004u,4)==0x12345678);
    cpu_exec(UINT32_MAX);
    assert(temu_state==END && cycles==27 && cpu.pc==0x80000068u);
    assert(reg_w(31)==0x80000064u && mem_read(0x80010000u,4)==0xff80);
    assert(ftell(trace)==378);
    assert(fclose(trace)==0);
    puts("FRAMEWORK_PASS");
    return 0;
}
