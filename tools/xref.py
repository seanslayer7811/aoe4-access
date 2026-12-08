"""Find rip-relative references to an RVA in the unprotected exe's .text.

usage: python xref.py EXE PUBLICS.txt RVA [RVA...]
"""
import bisect, re, struct, sys

exe, pub = sys.argv[1:3]
targets = {int(a, 16) for a in sys.argv[3:]}
d = open(exe, 'rb').read()
pe = struct.unpack_from('<I', d, 0x3C)[0]
optsz = struct.unpack_from('<H', d, pe + 20)[0]
base = pe + 24 + optsz
vs, va, rs, raw = struct.unpack_from('<IIII', d, base + 8)
text = d[raw:raw + rs]
syms = []
for line in open(pub, encoding='utf-8'):
    a, n = line.rstrip('\n').split(' ', 1)
    syms.append((int(a, 16), n))
syms.sort()
addrs = [a for a, _ in syms]


def name(r):
    i = bisect.bisect_right(addrs, r) - 1
    return '%s+%X' % (syms[i][1][:170], r - addrs[i])


# any 4-byte displacement at position p such that va+p+4+disp(+k) hits the target,
# for instruction ends 0..5 bytes after the displacement (imm operands)
mv = memoryview(text)
n = len(text) - 4
for p in range(n):
    disp = struct.unpack_from('<i', text, p)[0]
    for extra in (0, 1, 4):
        t = va + p + 4 + extra + disp
        if t in targets:
            # require a plausible ModRM with rip addressing just before
            modrm = text[p - 1]
            if modrm & 0xC7 == 0x05:
                print('%08X %s -> %08X' % (va + p - 3, name(va + p), t))
