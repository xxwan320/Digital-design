#include "expr.h"
#include "monitor.h"
#include <ctype.h>
#include <errno.h>

/* Register tokens follow the course POSIX lexer. MinGW has no regex.h. */
#ifndef _WIN32
#include <regex.h>
static regex_t reg_token;
static bool ready;
static void release_regex(void) { regfree(&reg_token); ready=false; }
#endif

void init_regex(void) {
#ifndef _WIN32
    if (ready) return;
    if (regcomp(&reg_token,"^[[:alnum:]]+",REG_EXTENDED)) {
        fputs("Cannot initialize register lexer\n",stderr);
        exit(2);
    }
    ready=true;
    atexit(release_regex);
#endif
}

static size_t register_length(const char *s) {
#ifdef _WIN32
    size_t n=0;
    while (isalnum((unsigned char)s[n])) ++n;
    return n;
#else
    regmatch_t m;
    init_regex();
    return regexec(&reg_token,s,1,&m,0) ? 0 : (size_t)m.rm_eo;
#endif
}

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
        p->p+=register_length(s);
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

enum Op { OP_LOR, OP_LAND, OP_EQ, OP_NE, OP_LE, OP_GE, OP_SHL, OP_SHR, OP_BOR, OP_BXOR, OP_BAND, OP_LT, OP_GT, OP_PLUS, OP_MINUS, OP_MUL, OP_DIV, OP_MOD };
static const struct { const char *op; int prec; } ops[]={
    [OP_LOR]={"||",1},
    [OP_LAND]={"&&",2},
    [OP_EQ]={"==",6},
    [OP_NE]={"!=",6},
    [OP_LE]={"<=",7},
    [OP_GE]={">=",7},
    [OP_SHL]={"<<",8},
    [OP_SHR]={">>",8},
    [OP_BOR]={"|",3},
    [OP_BXOR]={"^",4},
    [OP_BAND]={"&",5},
    [OP_LT]={"<",7},
    [OP_GT]={">",7},
    [OP_PLUS]={"+",9},
    [OP_MINUS]={"-",9},
    [OP_MUL]={"*",10},
    [OP_DIV]={"/",10},
    [OP_MOD]={"%",10}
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
        bool rhs=run && !(i==OP_LOR && x) && !(i==OP_LAND && !x);
        uint32_t y=parse(p,ops[i].prec+1,rhs,depth+1);
        if (!run || p->error) continue;
        if ((i==OP_DIV || i==OP_MOD) && !y) return fail(p,"division by zero");
        if ((i==OP_SHL || i==OP_SHR) && y>=32) return fail(p,"bad shift count");
        switch (i) {
        case OP_LOR: x=x||y; break;
        case OP_LAND: x=x&&y; break;
        case OP_EQ: x=x==y; break;
        case OP_NE: x=x!=y; break;
        case OP_LE: x=x<=y; break;
        case OP_GE: x=x>=y; break;
        case OP_SHL: x<<=y; break;
        case OP_SHR: x>>=y; break;
        case OP_BOR: x|=y; break;
        case OP_BXOR: x^=y; break;
        case OP_BAND: x&=y; break;
        case OP_LT: x=x<y; break;
        case OP_GT: x=x>y; break;
        case OP_PLUS: x+=y; break;
        case OP_MINUS: x-=y; break;
        case OP_MUL: x*=y; break;
        case OP_DIV: x/=y; break;
        case OP_MOD: x%=y; break;
        }
    }
    return x;
}
uint32_t eval_expr(const char *s, bool *ok) {
    Parser p={s,NULL};
    uint32_t v=parse(&p,1,true,0);
    skip(&p);
    *ok=!p.error && !*p.p;
    if (!*ok) printf("Expression error at %u: %s\n",(unsigned)(p.p-s),p.error?p.error:"trailing input");
    return v;
}

uint32_t expr(char *s, bool *ok) {
    return eval_expr(s,ok);
}
