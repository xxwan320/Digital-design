#include "watchpoint.h"
#include "monitor.h"
#include "expr.h"
#define COUNT 32
typedef struct {
    bool used, breakpoint;
    char text[256];
    uint32_t value;
} WP;
static WP pool[COUNT];

void init_wp_pool(void) { memset(pool,0,sizeof pool); }

void add_wp(const char *s, bool breakpoint) {
    bool ok;
    uint32_t v=expr(s,&ok);
    if (!ok) return;
    if (strlen(s)>=sizeof pool[0].text) { puts("Expression too long"); return; }
    if (breakpoint && ((v&3) || v<ENTRY_START || v-ENTRY_START>=text_size)) {
        puts("Invalid breakpoint address"); return;
    }
    for (unsigned i=0;i<COUNT;i++) if (!pool[i].used) {
        pool[i].used=true;
        pool[i].breakpoint=breakpoint;
        pool[i].value=v;
        strcpy(pool[i].text,s);
        printf("%s %u: %s = 0x%08x\n",breakpoint?"Breakpoint":"Watchpoint",i,s,v);
        return;
    }
    puts("No free watchpoints");
}
void delete_wp(unsigned id) {
    if (id>=COUNT || !pool[id].used) { puts("No such watchpoint"); return; }
    pool[id].used=false;
    printf("Deleted %u\n",id);
}
void list_wp(void) {
    int n=0;
    for (unsigned i=0;i<COUNT;i++) if (pool[i].used) {
        printf("%02u %s 0x%08x %s\n",i,pool[i].breakpoint?"break":"watch",pool[i].value,pool[i].text);
        n++;
    }
    if (!n) puts("No watchpoints");
}
bool check_wp(bool before) {
    bool stop=false;
    for (unsigned i=0;i<COUNT;i++) {
        WP *w=&pool[i];
        if (!w->used || w->breakpoint!=before) continue;
        if (before) {
            if (cpu.pc==w->value) { printf("Breakpoint %u hit at 0x%08x\n",i,cpu.pc); stop=true; }
        } else {
            bool ok;
            uint32_t v=expr(w->text,&ok);
            if (!ok) {
                printf("Watchpoint %u disabled\n",i);
                w->used=false; stop=true;
            } else if (v!=w->value) {
                printf("Watchpoint %u changed: %s 0x%08x -> 0x%08x\n",i,w->text,w->value,v);
                w->value=v; stop=true;
            }
        }
    }
    return stop;
}
