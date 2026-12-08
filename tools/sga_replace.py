"""Write a copy of an SGA v10 archive with some files replaced.

The original data region is copied byte for byte. Each replacement is stored
the way the game stores its own files: zlib (level 9) with the entry's
original storage type, and SHA-1 hashes per block (verification type 4)
appended to the TOC's hash table. The data goes after the original data; the
TOC follows. The header signature is cleared, as in mod archives.

Storing a file any other way (e.g. uncompressed) makes the game report the
install as corrupt to Steam, which then re-downloads the archive.

usage (as a module): replace(src, dst, {"ui/hud/controls/x.xaml": b"..."})
"""
import hashlib, shutil, struct, zlib


def replace(src, dst, files):
    files = {k.lower().replace('\\', '/'): v for k, v in files.items()}
    with open(src, 'rb') as f:
        h = bytearray(f.read(0x1AC))
        assert h[:8] == b'_ARCHIVE' and struct.unpack_from('<H', h, 8)[0] == 10, 'not SGA v10'
        toc_pos, toc_size, data_pos, data_size = struct.unpack_from('<QIQQ', h, 140)
        assert toc_pos == data_pos + data_size, 'unexpected layout'
        f.seek(toc_pos)
        t = bytearray(f.read(toc_size))

    (drv_pos, drv_n, fld_pos, fld_n, fil_pos, fil_n, nam_pos, nam_n,
     hash_pos, hash_size, block) = struct.unpack_from('<11I', t, 0)
    assert hash_pos + hash_size == len(t), 'hash table is not at the end of the TOC'
    block = block or 0x40000

    def name_at(off):
        s = nam_pos + off
        return t[s:t.index(b'\0', s)].decode('utf-8')

    index = {}
    for i in range(fld_n):
        fname, _ff, _lf, f0, f1 = struct.unpack_from('<5I', t, fld_pos + 20 * i)
        d = name_at(fname).replace('\\', '/')
        for j in range(f0, f1):
            noff = struct.unpack_from('<I', t, fil_pos + 30 * j)[0]
            index[(d + '/' + name_at(noff)).lower()] = j
    missing = [k for k in files if k not in index]
    assert not missing, 'not in archive: %s' % missing

    appended = bytearray()
    for path, data in files.items():
        e = fil_pos + 30 * index[path]
        noff, _hh, _doff, _cl, _dl, ver, stor, _crc = struct.unpack_from('<IIQIIBBI', t, e)
        assert ver == 4 and stor == 1, 'unexpected storage %d/%d for %s' % (ver, stor, path)
        packed = zlib.compress(data, 9)
        hh = len(t) - hash_pos
        for k in range(0, len(packed), block):
            t += hashlib.sha1(packed[k:k + block]).digest()
        doff = data_size + len(appended)
        struct.pack_into('<IIQIIBBI', t, e, noff, hh, doff, len(packed), len(data), ver, stor,
                         zlib.crc32(packed) & 0xFFFFFFFF)
        appended += packed

    struct.pack_into('<I', t, 36, len(t) - hash_pos)  # hash table size
    new_data_size = data_size + len(appended)
    struct.pack_into('<QIQQ', h, 140, data_pos + new_data_size, len(t), data_pos, new_data_size)
    h[172:428] = bytes(256)  # signature cleared (unsigned, like mod archives)

    tmp = dst + '.tmp'
    with open(src, 'rb') as fi, open(tmp, 'wb') as fo:
        fo.write(h)
        fi.seek(data_pos)
        left = data_size
        while left:
            b = fi.read(min(left, 1 << 24))
            assert b, 'short read'
            fo.write(b)
            left -= len(b)
        fo.write(appended)
        fo.write(t)
    shutil.move(tmp, dst)
