"""Disassemble a function of the unprotected game exe with symbol names for calls.

usage: python -I dis.py EXE PUBLICS.txt RVA_or_symbol_substring [max_instructions]
"""
import bisect, struct, sys, capstone


def load_pe(exe):
    d = open(exe, 'rb').read()
    pe = struct.unpack_from('<I', d, 0x3C)[0]
    nsec = struct.unpack_from('<H', d, pe + 6)[0]
    optsz = struct.unpack_from('<H', d, pe + 20)[0]
    base = pe + 24 + optsz
    secs = []
    for i in range(nsec):
        o = base + 40 * i
        vsize, va, rsize, raw = struct.unpack_from('<IIII', d, o + 8)
        secs.append((va, max(vsize, rsize), raw, rsize))
    imagebase = struct.unpack_from('<Q', d, pe + 24 + 24)[0]
    return d, secs, imagebase


def rva_bytes(d, secs, rva, n):
    for va, size, raw, rsize in secs:
        if va <= rva < va + size:
            o = rva - va
            return d[raw + o: raw + min(o + n, rsize)]
    return b''


def main():
    exe, pub, target = sys.argv[1:4]
    maxn = int(sys.argv[4]) if len(sys.argv) > 4 else 200
    syms = []
    for line in open(pub, encoding='utf-8'):
        a, n = line.rstrip('\n').split(' ', 1)
        syms.append((int(a, 16), n))
    syms.sort()
    addrs = [a for a, _ in syms]
    try:
        rva = int(target, 16)
    except ValueError:
        c = [s for s in syms if target in s[1]]
        for s in c[:10]:
            print('cand %08X %s' % s)
        rva = c[0][0]
    d, secs, ib = load_pe(exe)

    def name(r):
        i = bisect.bisect_right(addrs, r) - 1
        if i >= 0 and r - addrs[i] < 0x4000:
            return syms[i][1] + ('+%X' % (r - addrs[i]) if r != addrs[i] else '')
        return ''

    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    code = rva_bytes(d, secs, rva, maxn * 15)
    print('==', name(rva))
    for k, ins in enumerate(md.disasm(code, rva)):
        if k >= maxn:
            break
        extra = ''
        if ins.mnemonic in ('call', 'jmp') or ins.mnemonic.startswith('j'):
            try:
                t = int(ins.op_str, 16)
                extra = name(t)
            except ValueError:
                pass
        if 'rip' in ins.op_str:
            import re
            m = re.search(r'rip \+ (0x[0-9a-f]+)', ins.op_str)
            if m:
                t = ins.address + ins.size + int(m.group(1), 16)
                extra = '%08X %s' % (t, name(t))
                s = rva_bytes(d, secs, t, 80)
                if s and all(32 <= b < 127 for b in s[:4]):
                    extra += ' "%s"' % s.split(b'\0')[0].decode('latin1')
        print('%08X %-8s %-50s %s' % (ins.address, ins.mnemonic, ins.op_str, extra))
        if ins.mnemonic == 'int3':
            break


main()
