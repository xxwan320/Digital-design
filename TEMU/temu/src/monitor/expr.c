#include "expr.h"
#include "monitor.h"
#include <ctype.h>
#include <errno.h>

/* Precedence climbing. A short-circuited operand is parsed but never read. */
typedef struct { const char *p; const char *error; } Parser;
static void skip(Parser *p) { while (isspace((unsigned char)*p->p)) p->p++; }
static uint32_t parse(Parser *, int, bool, unsigned);
static uint32_t fail(Parser *p, const char *why) { p->error=why; return 0; }

static uint32_t atom(Parser *p, bool run, unsigned depth) {
    skip(p);
    char c=*p->p;
    if (c=='(') {
        p->p++;
        uint32_t v=parse(p,1,run,depth+1);
        skip(p);
        if (*p->p!=')') return fail(p,"expected )");
        p->p++;
        return v;
    }
    if (c && strchr("-+!*~",c)) {
        p->p++;
        uint32_t v=parse(p,11,run,depth+1);
        if (!run || p->error) return 0;
        if (c=='*') {
            if (!mapped(v,4)) return fail(p,"bad word address");
            return mem_read(v,4);
        }
        return c=='-' ? 0u-v : c=='!' ? !v : c=='~' ? ~v : v;
    }
    if (c=='$') {
        const char *s=++p->p;
        while (isalnum((unsigned char)*p->p)) p->p++;
        size_t len=(size_t)(p->p-s);
        if (len==2 && !strncmp(s,"pc",2)) return cpu.pc;
        if (len==2 && !strncmp(s,"s8",2)) return reg_w(30);
        for (unsigned i=0;i<32;i++) {
            char num[4]; snprintf(num,sizeof num,"%u",i);
            if ((strlen(regfile[i]+1)==len && !strncmp(s,regfile[i]+1,len)) ||
                (strlen(num)==len && !strncmp(s,num,len))) return reg_w(i);
        }
        return fail(p,"unknown register");
    }
    if (isdigit((unsigned char)c)) {
        char *end;
        errno=0;
        unsigned long long v=strtoull(p->p,&end,c=='0' && (p->p[1]=='x'||p->p[1]=='X')?16:10);
        if (errno || v>UINT32_MAX) return fail(p,"integer out of range");
        p->p=end;
        return (uint32_t)v;
    }
    return fail(p,"expected operand");
}

static const struct { const char *op; int prec; } ops[]={
    {"||",1},{"&&",2},{"==",6},{"!=",6},{"<=",7},{">=",7},{"<<",8},{">>",8},
    {"|",3},{"^",4},{"&",5},{"<",7},{">",7},{"+",9},{"-",9},{"*",10},{"/",10},{"%",10}
};
static uint32_t parse(Parser *p, int min, bool run, unsigned depth) {
    if (depth>96) return fail(p,"nesting limit");
    uint32_t x=atom(p,run,depth);
    while (!p->error) {
        skip(p);
        size_t i=0;
        for (;i<sizeof ops/sizeof ops[0];i++)
            if (!strncmp(p->p,ops[i].op,strlen(ops[i].op))) break;
        if (i==sizeof ops/sizeof ops[0] || ops[i].prec<min) break;
        p->p+=strlen(ops[i].op);
        bool rhs=run && !(i==0 && x) && !(i==1 && !x);
        uint32_t y=parse(p,ops[i].prec+1,rhs,depth+1);
        if (!run || p->error) continue;
        if ((i==16 || i==17) && !y) return fail(p,"division by zero");
        if ((i==6 || i==7) && y>=32) return fail(p,"bad shift count");
        switch (i) {
        case 0: x=x||y; break; case 1: x=x&&y; break;
        case 2: x=x==y; break; case 3: x=x!=y; break;
        case 4: x=x<=y; break; case 5: x=x>=y; break;
        case 6: x<<=y; break; case 7: x>>=y; break;
        case 8: x|=y; break; case 9: x^=y; break; case 10: x&=y; break;
        case 11: x=x<y; break; case 12: x=x>y; break;
        case 13: x+=y; break; case 14: x-=y; break; case 15: x*=y; break;
        case 16: x/=y; break; case 17: x%=y; break;
        }
    }
    return x;
}
uint32_t expr(const char *s, bool *ok) {
    Parser p={s,NULL};
    uint32_t v=parse(&p,1,true,0);
    skip(&p);
    *ok=!p.error && !*p.p;
    if (!*ok) printf("Expression error at %u: %s\n",(unsigned)(p.p-s),p.error?p.error:"trailing input");
    return v;
}
