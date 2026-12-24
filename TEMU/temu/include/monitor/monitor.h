#pragma once
#include "temu.h"
enum { STOP, RUNNING, END, FAULT };
extern int temu_state;
extern bool delay_slots;
extern FILE *trace;
extern uint32_t cycles;
extern char assembly[96];
extern const char *code_path, *data_path;
void init_monitor(int argc, char *argv[]);
void restart(void);
bool reload_images(void);
void reset_pipeline(void);
void cpu_exec(uint32_t n);
void cpu_exec_ex(uint32_t n, bool verbose);
void fault(const char *reason);
void display_reg(void);
void ui_mainloop(void);
