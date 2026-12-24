#include "monitor.h"

int main(int argc, char *argv[]) {
    init_monitor(argc, argv);
    restart();
    puts("TEMU MiniMIPS32 | help for commands");
    ui_mainloop();
    int status = temu_state == FAULT;
    if (trace && fclose(trace)) { perror("Closing Golden Trace"); status=2; }
    return status;
}
