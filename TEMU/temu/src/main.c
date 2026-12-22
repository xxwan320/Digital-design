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
    /* Pair a course image with its sibling, even with an explicit path. */
    static char sibling[4096];
    data_path = i+1 < argc ? argv[i+1] : NULL;
    if (!data_path) {
        const char *base = code_path;
        for (const char *p = code_path; *p; ++p)
            if (*p == '/' || *p == '\\') base = p + 1;
        if (!strcmp(base, "inst.bin")) {
            size_t prefix = (size_t)(base - code_path);
            if (prefix > sizeof sibling - sizeof "data.bin") {
                fputs("Image path too long\n", stderr);
                return 2;
            }
            memcpy(sibling, code_path, prefix);
            memcpy(sibling + prefix, "data.bin", sizeof "data.bin");
            FILE *f = fopen(sibling, "rb");
            if (f) { fclose(f); data_path = sibling; }
            else if (errno != ENOENT) { perror(sibling); return 2; }
        }
    }
    if (!restart()) return 2;
    puts("TEMU MiniMIPS32 | help for commands");
    ui_mainloop();
    int status = temu_state == FAULT;
    if (trace && fclose(trace)) { perror("Closing Golden Trace"); status=2; }
    return status;
}
