#include "monitor.h"
#include "watchpoint.h"

const char *code_path, *data_path;
FILE *trace;
bool delay_slots = true;

bool restart(void) {
    if (!load_images(code_path,data_path)) return false;
    if (trace) fclose(trace);
    trace = fopen("golden_trace.txt","wb");
    if (!trace) { perror("golden_trace.txt"); exit(2); }
    memset(&cpu,0,sizeof cpu);
    cpu.pc = ENTRY_START;
    reset_pipeline();
    init_wp_pool();
    printf("Reset PC=0x%08x | %u words | delay slot %s\n",cpu.pc,text_size/4,delay_slots?"on":"off");
    return true;
}
