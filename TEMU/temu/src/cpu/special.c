#include "helper.h"
make_helper(inv) {
    FORMAT(".word 0x%08x", instr);
    fault("invalid instruction");
}
make_helper(temu_trap) {
    if (instr != 0x4a000000u) { inv(pc); return; }
    FORMAT("HIT_GOOD_TRAP");
    printf("HIT GOOD TRAP at 0x%08x\n", pc);
    temu_state = END;
}
