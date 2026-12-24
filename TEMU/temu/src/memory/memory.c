#include "memory.h"

bool mapped(uint32_t addr, size_t len) {
    uint32_t offset = addr & 0x7fffffffu;
    return (len == 1 || len == 2 || len == 4) &&
           offset <= IMAGE_SIZE - len && offset % len == 0;
}

uint32_t mem_read(uint32_t addr, size_t len) {
    assert(mapped(addr, len));
    return dram_read(addr & 0x7fffffffu, len);
}

void mem_write(uint32_t addr, size_t len, uint32_t value) {
    assert(mapped(addr, len));
    dram_write(addr & 0x7fffffffu, len, value);
}

static uint8_t image[IMAGE_SIZE];
uint32_t text_size;

static int read_segment(const char *path, uint8_t *dst) {
    FILE *f = fopen(path, "rb");
    if (!f) { perror(path); return -1; }
    size_t n = fread(dst, 1, SEG_SIZE, f);
    int ok = fgetc(f) == EOF && !ferror(f);
    fclose(f);
    if (!ok) { fprintf(stderr, "Bad or oversized segment: %s\n", path); return -1; }
    return (int)n;
}

bool load_images(const char *code, const char *data) {
    memset(image, 0, sizeof image);
    int n = read_segment(code, image);
    if (n <= 0 || n % 4) {
        fprintf(stderr, "Expected nonempty, word-aligned little-endian instructions\n");
        return false;
    }
    if (data && read_segment(data, image + SEG_SIZE) < 0) return false;
    memcpy(hw_mem, image, sizeof image);
    init_ddr3();  /* A reload invalidates previously cached rows. */
    text_size = (uint32_t)n;
    return true;
}
