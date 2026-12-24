#include "helper.h"
#include "watchpoint.h"

int temu_state;
uint32_t next_pc, cycles;
bool in_slot;
static bool pending, resume_break;
static uint32_t destination;
static unsigned wb;

void reset_pipeline(void) {
    pending = resume_break = in_slot = false;
    cycles = 0;
    temu_state = STOP;
}

void fault(const char *why) {
    printf("Fault at 0x%08x: %s\n",cpu.pc,why);
    temu_state = FAULT;
}

void write_reg(unsigned reg, uint32_t value) {
    if (reg) { reg_w(reg)=value; wb=reg; }
}

void transfer(uint32_t target, bool taken) {
    if (in_slot) { fault("branch in delay slot"); return; }
    if (delay_slots) {
        pending=true;
        destination=taken ? target : cpu.pc+8;
    } else if (taken) next_pc=target;
}

#define MAX_INSTR_TO_PRINT 10
void cpu_exec(uint32_t n) {
    cpu_exec_ex(n, n < MAX_INSTR_TO_PRINT);
}

/* Break before fetch. Watch expressions only after architectural commit.
   Preserve a scheduled branch even if the debugger stops in its delay slot. */
void cpu_exec_ex(uint32_t n, bool verbose) {
    if (temu_state == END || temu_state == FAULT) { puts("Stopped. Use reset."); return; }
    temu_state=RUNNING;
    while (n-- && temu_state==RUNNING) {
        uint32_t pc = cpu.pc;
        if (!resume_break && check_wp(true)) { resume_break=true; break; }
        resume_break=false;
        if (pc == ENTRY_START + text_size) { puts("End of text"); temu_state=END; break; }
        if ((pc&3) || pc < ENTRY_START || pc-ENTRY_START >= text_size) {
            fault("invalid instruction address"); break;
        }
        in_slot=pending;
        next_pc=pending ? destination : pc+4;
        pending=false;
        wb=0;
        exec(pc);
        if (verbose) printf("%08x  %08x  %s\n",pc,instr,assembly);
        if (temu_state!=RUNNING) break;
        cycles++;
        cpu.pc=next_pc;
        if (wb && fprintf(trace,"%08x %02x %08x\n",pc,wb,reg_w(wb))<0) {
            fault("trace write failed"); break;
        }
        if (check_wp(false)) break;
    }
    if (fflush(trace)) fault("trace flush failed");
    if (temu_state==RUNNING) temu_state=STOP;
}
