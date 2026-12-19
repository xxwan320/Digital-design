#include "memory.h"

bool mapped(uint32_t addr, size_t len) {
    uint32_t offset = addr & 0x7fffffffu;
    return (len == 1 || len == 2 || len == 4) &&
           offset <= HW_MEM_SIZE - len && offset % len == 0;
}

uint32_t mem_read(uint32_t addr, size_t len) {
    assert(mapped(addr, len));
    uint32_t v = 0;
    for (size_t i = 0; i < len; ++i)
        v |= (uint32_t)hw_mem[(addr & 0x7fffffffu) + i] << (8*i);
    return v;
}

void mem_write(uint32_t addr, size_t len, uint32_t value) {
    assert(mapped(addr, len));
    for (size_t i = 0; i < len; ++i)
        hw_mem[(addr & 0x7fffffffu) + i] = (uint8_t)(value >> (8*i));
}
