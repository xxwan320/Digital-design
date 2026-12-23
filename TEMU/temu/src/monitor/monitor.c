/* Classic MinGW hides _fdopen and _fileno in strict C11 headers.
   Request CRT extensions only in this file, before any system header. */
#if defined(__MINGW32__) && defined(__STRICT_ANSI__)
#undef __STRICT_ANSI__
#endif
#ifndef _WIN32
#define _POSIX_C_SOURCE 200809L
#endif
#include "monitor.h"
#include "watchpoint.h"
#include <errno.h>
#include <fcntl.h>
#ifdef _WIN32
#include <io.h>
#include <share.h>
#else
#include <sys/file.h>
#include <unistd.h>
#endif

const char *code_path, *data_path;
FILE *trace;
bool delay_slots = true;
static char trace_name[64];

/* Open without truncation. The writer owns this descriptor across resets.
   Readers (the debugger) can still open the file. */
static FILE *claim_trace(void) {
    for (unsigned i = 0; i < 1024; ++i) {
        if (i) snprintf(trace_name, sizeof trace_name, "golden_trace_%u.txt", i);
        else strcpy(trace_name, "golden_trace.txt");
#ifdef _WIN32
        int fd = _sopen(trace_name, _O_CREAT | _O_RDWR | _O_BINARY | _O_NOINHERIT,
                        _SH_DENYWR, 0600);
        if (fd < 0) {
            if (errno == EACCES) continue;
            break;
        }
        FILE *out = _fdopen(fd, "r+b");
        if (!out) _close(fd);
#else
        int fd = open(trace_name, O_CREAT | O_RDWR | O_CLOEXEC | O_NOFOLLOW, 0600);
        if (fd < 0) break;
        if (flock(fd, LOCK_EX | LOCK_NB) < 0) {
            int err = errno;
            close(fd);
            if (err == EWOULDBLOCK || err == EAGAIN) continue;
            errno = err;
            break;
        }
        FILE *out = fdopen(fd, "r+b");
        if (!out) close(fd);
#endif
        if (out) return out;
        break;
    }
    perror("Cannot reserve a Golden Trace file");
    exit(2);
}

static void clear_trace(void) {
    if (!trace) trace = claim_trace();
    if (fflush(trace) || fseek(trace, 0, SEEK_SET) ||
#ifdef _WIN32
        _chsize(_fileno(trace), 0)
#else
        ftruncate(fileno(trace), 0)
#endif
    ) {
        perror(trace_name);
        exit(2);
    }
    clearerr(trace);
    printf("Trace: %s\n", trace_name);
}

bool restart(void) {
    if (!load_images(code_path,data_path)) return false;
    clear_trace();
    memset(&cpu,0,sizeof cpu);
    cpu.pc = ENTRY_START;
    reset_pipeline();
    init_wp_pool();
    printf("Reset PC=0x%08x | %u words | delay slot %s\n",cpu.pc,text_size/4,delay_slots?"on":"off");
    return true;
}
