#include "monitor.h"
#include <errno.h>

int main(int argc, char **argv) {
    int i = 1;
    if (i < argc && !strcmp(argv[i], "--no-delay")) { delay_slots=false; i++; }
    if (argc-i > 2 || (i < argc && !strcmp(argv[i],"--help"))) {
        puts("temu [--no-delay] [inst.bin [data.bin]]");
        return argc-i > 2 ? 2 : 0;
    }
    code_path = i < argc ? argv[i] : "inst.bin";
    data_path = i+1 < argc ? argv[i+1] : (i == argc ? "data.bin" : NULL);
    if (i == argc) {
        FILE *f = fopen(data_path, "rb");
        if (f) fclose(f);
        else if (errno == ENOENT) data_path = NULL;
    }
    if (!restart()) return 2;
    puts("TEMU MiniMIPS32 | help for commands");
    ui_mainloop();
    int status = temu_state == FAULT;
    if (trace && fclose(trace)) { perror("golden_trace.txt"); status=2; }
    return status;
}
