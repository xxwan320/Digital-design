#include "memory.h"

/* Two 64 KiB segments. Commit a new image only after both files passed checks. */
static uint8_t ram[HW_MEM_SIZE], image[HW_MEM_SIZE];
uint8_t *hw_mem = ram;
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
    memcpy(ram, image, sizeof ram);
    text_size = (uint32_t)n;
    return true;
}
