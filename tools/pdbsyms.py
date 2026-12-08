"""Dump public symbols (RVA + mangled name) from a PDB (MSF 7.00).

usage: python -I pdbsyms.py file.pdb file.exe out.txt
"""
import mmap, struct, sys


def pe_sections(exe):
    d = open(exe, 'rb').read(4096)
    pe = struct.unpack_from('<I', d, 0x3C)[0]
    nsec = struct.unpack_from('<H', d, pe + 6)[0]
    optsz = struct.unpack_from('<H', d, pe + 20)[0]
    base = pe + 24 + optsz
    secs = []
    for i in range(nsec):
        o = base + 40 * i
        name = d[o:o + 8].rstrip(b'\0').decode()
        vsize, va = struct.unpack_from('<II', d, o + 8)
        secs.append((name, va, vsize))
    return secs


def main(pdb, exe, out):
    f = open(pdb, 'rb')
    m = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    assert m[:24] == b'Microsoft C/C++ MSF 7.00'
    bs, _fbm, nblocks, ndir, _unk, bmap = struct.unpack_from('<6I', m, 32)
    ndirblocks = (ndir + bs - 1) // bs
    dirblocks = struct.unpack_from('<%dI' % ndirblocks, m, bmap * bs)
    d = b''.join(m[b * bs:(b + 1) * bs] for b in dirblocks)[:ndir]
    nstreams = struct.unpack_from('<I', d, 0)[0]
    sizes = struct.unpack_from('<%dI' % nstreams, d, 4)
    pos = 4 + 4 * nstreams
    blocks = []
    for s in sizes:
        if s == 0xFFFFFFFF:
            s = 0
        n = (s + bs - 1) // bs
        blocks.append(struct.unpack_from('<%dI' % n, d, pos))
        pos += 4 * n

    def stream(i):
        s = sizes[i]
        return b''.join(m[b * bs:(b + 1) * bs] for b in blocks[i])[:s]

    dbi = stream(3)
    sym_idx = struct.unpack_from('<H', dbi, 20)[0]
    syms = stream(sym_idx)
    secs = pe_sections(exe)
    o = 0
    n = 0
    with open(out, 'w', encoding='utf-8') as w:
        while o + 4 <= len(syms):
            reclen, kind = struct.unpack_from('<HH', syms, o)
            if kind == 0x110E:  # S_PUB32
                flags, off, seg = struct.unpack_from('<IIH', syms, o + 4)
                e = syms.index(b'\0', o + 14)
                name = syms[o + 14:e].decode('utf-8', 'replace')
                if 1 <= seg <= len(secs):
                    w.write('%08X %s\n' % (secs[seg - 1][1] + off, name))
                    n += 1
            o += reclen + 2
    print('publics', n, 'sections', secs)


if __name__ == '__main__':
    main(*sys.argv[1:4])
