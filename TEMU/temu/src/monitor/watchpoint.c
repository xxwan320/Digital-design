#include "watchpoint.h"
#include "expr.h"
#include "monitor.h"

#define NR_WP 32

static WP wp_pool[NR_WP];
static WP *head, *free_;

void init_wp_pool(void) {
	int i;
	for(i = 0; i < NR_WP; i ++) {
		wp_pool[i].NO = i;
		wp_pool[i].next = &wp_pool[i + 1];
	}
	wp_pool[NR_WP - 1].next = NULL;

	head = NULL;
	free_ = wp_pool;
}

/* Both lists stay sorted so allocation, printing and trigger order are stable. */
static void insert(WP **link, WP *wp) {
    while (*link && (*link)->NO < wp->NO) link = &(*link)->next;
    wp->next = *link;
    *link = wp;
}

WP *new_wp(void) {
    if (!free_) return NULL;
    WP *wp = free_;
    free_ = wp->next;
    int id = wp->NO;
    *wp = (WP){ .NO = id };
    insert(&head, wp);
    return wp;
}

void free_wp(WP *wp) {
    WP **link = &head;
    while (*link && *link != wp) link = &(*link)->next;
    if (*link) {
        *link = wp->next;
        insert(&free_, wp);
    }
}

void add_wp(const char *s, bool breakpoint) {
    bool ok;
    uint32_t v=eval_expr(s,&ok);
    if (!ok) return;
    if (strlen(s)>=sizeof wp_pool[0].text) { puts("Expression too long"); return; }
    if (breakpoint && ((v&3) || v<ENTRY_START || v-ENTRY_START>=text_size)) {
        puts("Invalid breakpoint address"); return;
    }
    WP *w = new_wp();
    if (!w) { puts("No free watchpoints"); return; }
    w->breakpoint = breakpoint;
    w->value = v;
    strcpy(w->text,s);
    printf("%s %d: %s = 0x%08x\n",breakpoint?"Breakpoint":"Watchpoint",w->NO,s,v);
}

void delete_wp(unsigned id) {
    for (WP *w=head; w; w=w->next) {
        if ((unsigned)w->NO == id) {
            free_wp(w);
            printf("Deleted %u\n",id);
            return;
        }
    }
    puts("No such watchpoint");
}

void list_wp(void) {
    if (!head) puts("No watchpoints");
    for (WP *w=head; w; w=w->next)
        printf("%02d %s 0x%08x %s\n",w->NO,w->breakpoint?"break":"watch",w->value,w->text);
}

bool check_wp(bool before) {
    bool stop=false;
    for (WP *w=head, *next; w; w=next) {
        next=w->next;  /* An invalid expression may release this node. */
        unsigned i=(unsigned)w->NO;
        if (w->breakpoint!=before) continue;
        if (before) {
            if (cpu.pc==w->value) { printf("Breakpoint %u hit at 0x%08x\n",i,cpu.pc); stop=true; }
        } else {
            bool ok;
            uint32_t v=expr(w->text,&ok);
            if (!ok) {
                printf("Watchpoint %u disabled\n",i);
                free_wp(w); stop=true;
            } else if (v!=w->value) {
                printf("Watchpoint %u changed: %s 0x%08x -> 0x%08x\n",i,w->text,w->value,v);
                w->value=v; stop=true;
            }
        }
    }
    return stop;
}
