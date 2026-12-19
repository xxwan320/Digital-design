#include "trap.h"
.set noreorder
.set noat
.globl main
.text
main:
    lui   $s0, 0x8001
    ori   $t0, $zero, 0x81
    addiu $t1, $zero, -1
    add   $t2, $t0, $t1       # 129 - 1 = 128
    sw    $t2, 0($s0)
    sb    $t1, 1($s0)         # bytes 80 ff 00 00
    lb    $t3, 0($s0)
    lw    $t4, 0($s0)
    andi  $t5, $t4, 0xff
    sll   $t6, $t5, 8
    or    $t7, $t6, $t0
    xor   $s1, $t7, $t0
    ori   $s2, $zero, 36
    srlv  $s3, $t1, $s2       # low five bits = 4
    addu  $s4, $t2, $t5
    bne   $s1, $t6, fail
    nop
    beq   $t2, $t5, call
    nop
fail:
    ori   $v0, $zero, 0xdead
    HIT_GOOD_TRAP
call:
    lui   $t9, 0x8000
    ori   $t9, $t9, 0x70      # subroutine at 0x80000070
    jalr  $ra, $t9
    nop
    ori   $v0, $zero, 1
    HIT_GOOD_TRAP
    nop
subroutine:
    add   $s5, $s4, $t1
    jalr  $zero, $ra
    nop
.data
    .word 0, 0x12345678
