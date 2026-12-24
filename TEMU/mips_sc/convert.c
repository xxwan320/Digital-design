/* Keep the course COE byte order, including a possible short final data row. */
#include <stdio.h>
#include <stdlib.h>

static int convert(const char *src, const char *dst, int code) {
    FILE *in = fopen(src, "rb");
    if (!in) { perror(src); return 1; }
    FILE *out = fopen(dst, "wb");
    if (!out) { perror(dst); fclose(in); return 1; }
    fputs("memory_initialization_radix = 16;\nmemory_initialization_vector =\n", out);
    unsigned char mem[4];
    size_t n;
    int bad = 0;
    while ((n = fread(mem, 1, sizeof mem, in))) {
        if (code && n != 4) {
            fprintf(stderr, "Incomplete instruction in %s\n", src);
            bad = 1;
            break;
        }
        for (size_t i = 0; i < n; ++i) fprintf(out, "%02x", (unsigned)mem[i]);
        if (n == 4) fputc('\n', out);
    }
    bad |= ferror(in) || ferror(out);
    if (fclose(in)) bad = 1;
    if (fclose(out)) bad = 1;
    return bad;
}

int main(int argc, char **argv) {
    if (argc != 3) {
        fputs("Usage: convert inst.bin data.bin\n", stderr);
        return EXIT_FAILURE;
    }
    return convert(argv[1], "inst_rom.coe", 1) || convert(argv[2], "data_ram.coe", 0);
}
