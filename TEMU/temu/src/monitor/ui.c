#include "helper.h"
#include "expr.h"
#include "watchpoint.h"
#include <ctype.h>
#include <errno.h>

static char *skip(char *s) {
    while (isspace((unsigned char)*s)) s++;
    return s;
}
static bool count(char **s, uint32_t *n, bool zero) {
    char *end;
    errno=0;
    unsigned long long val=strtoull(*s,&end,10);
    if (!isdigit((unsigned char)**s) || (*end && !isspace((unsigned char)*end)) ||
        errno || val>UINT32_MAX || (!val && !zero)) return false;
    *s=skip(end); *n=(uint32_t)val;
    return true;
}
static void scan(char *s, bool code) {
    bool ok;
    uint32_t n;
    if (!count(&s,&n,false) || n>32768) { puts("Expected N (1..32768) and address"); return; }
    uint32_t addr=expr(s,&ok);
    if (!ok) return;
    if (!mapped(addr,4) || n*4>IMAGE_SIZE-(addr&0x7fffffffu)) { puts("Bad address range"); return; }
    for (uint32_t i=0;i<n;i++,addr+=4) {
        if (code) {
            if (addr<ENTRY_START || addr-ENTRY_START>=text_size) break;
            decode(addr,true);
            printf("%08x  %08x  %s\n",addr,instr,assembly);
        } else printf("0x%08x: 0x%08x\n",addr,mem_read(addr,4));
    }
}
static bool command(char *line) {
    char *cmd=skip(line);
    char *s=cmd+strcspn(cmd," \t\r\n");
    if (*s) *s++=0;
    s=skip(s);
    if (!*cmd) return true;
    uint32_t n=1;
    bool ok;
    if (!strcmp(cmd,"help")) {
        puts("si [N]  step N instructions     c       continue\n"
             "info r  registers               info w  watches and breakpoints\n"
             "p EXPR  evaluate                x N EXPR  read N words\n"
             "w EXPR  watch a value           b EXPR    break at address\n"
             "d N     remove point N          dis N EXPR  disassemble\n"
             "reset   reload, clear points and trace      q  quit");
    } else if (!strcmp(cmd,"q")) return false;
    else if (!strcmp(cmd,"c")) cpu_exec(UINT32_MAX);
    else if (!strcmp(cmd,"si") || !strcmp(cmd,"run")) {
        if (*s && (!count(&s,&n,false) || *s)) puts("Expected positive step count");
        else cpu_exec_ex(n,!strcmp(cmd,"si") && n<=100);
    } else if (!strcmp(cmd,"info") && !strcmp(s,"r")) display_reg();
    else if (!strcmp(cmd,"info") && !strcmp(s,"w")) list_wp();
    else if (!strcmp(cmd,"w") || !strcmp(cmd,"b")) add_wp(s,*cmd=='b');
    else if (!strcmp(cmd,"d")) {
        if (count(&s,&n,true) && !*s) delete_wp(n);
        else puts("Expected point number");
    } else if (!strcmp(cmd,"x") || !strcmp(cmd,"dis")) scan(s,*cmd=='d');
    else if (!strcmp(cmd,"p")) {
        uint32_t v=expr(s,&ok);
        if (ok) printf("0x%08x (%u)\n",v,v);
    } else if (!strcmp(cmd,"reset")) (void)reload_images();
    else if (!strcmp(cmd,"state")) printf("%d %u %08x %u\n",temu_state,cycles,cpu.pc,text_size/4);
    else puts("Unknown command. Type help.");
    return true;
}
void ui_mainloop(void) {
    const char *prompt = getenv("TEMU_PIPE") ? "@ready\n" : "(temu) ";
    char buf[2048];
    for (;;) {
        fputs(prompt,stdout); fflush(stdout);
        if (!fgets(buf,sizeof buf,stdin)) break;
        if (!strchr(buf,'\n') && !feof(stdin)) {
            int ch; while ((ch=getchar())!='\n' && ch!=EOF) {}
            puts("Command too long"); continue;
        }
        size_t len=strlen(buf);
        while (len && isspace((unsigned char)buf[len-1])) buf[--len]=0;
        if (!command(buf)) break;
    }
}
