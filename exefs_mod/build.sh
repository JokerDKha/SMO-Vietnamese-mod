#!/bin/sh
# Build the subsdk9 module (needs clang, ld.lld, python3 with lz4 + pyelftools).
set -e
cd "$(dirname "$0")"
mkdir -p build
CFLAGS="--target=aarch64-none-elf -march=armv8-a -fPIC -O2 -ffreestanding -fno-builtin \
 -fno-stack-protector -mgeneral-regs-only -fno-asynchronous-unwind-tables -fno-unwind-tables -Wall"
clang $CFLAGS -c src/hook.c -o build/hook.o
clang $CFLAGS -I. -c src/start.S -o build/start.o
ld.lld -shared -z now -z norelro --hash-style=both --no-undefined-version -init=smo_vi_init \
 -T src/link.ld -o build/subsdk9.elf build/start.o build/hook.o
python3 elf2nso.py build/subsdk9.elf build/subsdk9
