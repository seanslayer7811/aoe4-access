"""Minimal reader for Age of Empires IV SGA v10 archives (read only).

usage: python -I sga.py ARCHIVE list [filter]
       python -I sga.py ARCHIVE extract OUTDIR [filter]
"""
import struct, sys, os, zlib, re


def read_archive(path):
    f = open(path, 'rb')
    h = f.read(0x1AC)
    assert h[:8] == b'_ARCHIVE', 'not an SGA archive'
    o = 12 + 128
    toc_pos, toc_size, data_pos, data_size = struct.unpack_from('<QIQQ', h, o)
    f.seek(toc_pos)
    t = f.read(toc_size)
    (drv_pos, drv_n, fld_pos, fld_n, fil_pos, fil_n,
     nam_pos, nam_n) = struct.unpack_from('<8I', t, 0)

    def name_at(off):
        s = nam_pos + off
        e = t.index(b'\0', s)
        return t[s:e].decode('utf-8', 'replace')

    folders = [struct.unpack_from('<5I', t, fld_pos + 20 * i) for i in range(fld_n)]
    files = []
    for i in range(fil_n):
        b = fil_pos + 30 * i
        noff, _hash, doff, clen, dlen, ver, stor, crc = struct.unpack_from('<IIQIIBBI', t, b)
        files.append([name_at(noff), doff, clen, dlen, stor])
    out = []
    for fo in folders:
        fname, ff, lf, f0, f1 = fo
        dname = name_at(fname)
        for i in range(f0, f1):
            nm, doff, clen, dlen, stor = files[i]
            out.append((dname.replace('\\', '/') + '/' + nm, data_pos + doff, clen, dlen, stor))
    return f, out


def read_file(f, ent):
    path, off, clen, dlen, stor = ent
    f.seek(off)
    raw = f.read(clen)
    if stor == 0 or clen == dlen:
        return raw
    return zlib.decompress(raw)


if __name__ == '__main__':
    f, ents = read_archive(sys.argv[1])
    cmd = sys.argv[2]
    if cmd == 'list':
        flt = re.compile(sys.argv[3], re.I) if len(sys.argv) > 3 else None
        for e in ents:
            if not flt or flt.search(e[0]):
                print(e[0], e[3], e[4])
    elif cmd == 'extract':
        outdir = sys.argv[3]
        flt = re.compile(sys.argv[4], re.I) if len(sys.argv) > 4 else None
        n = 0
        for e in ents:
            if flt and not flt.search(e[0]):
                continue
            dst = os.path.join(outdir, *e[0].split('/'))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            try:
                open(dst, 'wb').write(read_file(f, e))
                n += 1
            except Exception as ex:
                print('fail', e[0], ex)
        print('extracted', n)
