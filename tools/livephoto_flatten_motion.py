"""Make the live-photo-info timed metadata constant (every frame = the key frame's sample),
so iOS sees no camera motion to 'stabilize'."""
import struct, sys
src, dst, keyidx = sys.argv[1], sys.argv[2], int(sys.argv[3])
b = bytearray(open(src, 'rb').read())
def atoms(s, e):
    j = s
    while j + 8 <= e:
        sz, t = struct.unpack('>I4s', b[j:j+8]); yield t.decode('latin1'), j+8, j+sz; j += sz
def find(s, e, p):
    for t, a, z in atoms(s, e):
        if t == p[0]: return (a, z) if len(p) == 1 else find(a, z, p[1:])
moov = [(s, e) for t, s, e in atoms(0, len(b)) if t == 'moov'][0]
for s, e in [(s, e) for t, s, e in atoms(*moov) if t == 'trak']:
    if b'live-photo-info' not in b[s:e]: continue
    stbl = find(s, e, ['mdia', 'minf', 'stbl'])
    sz = find(*stbl, ['stsz']); fixed, cnt = struct.unpack('>II', b[sz[0]+4:sz[0]+12]); assert fixed
    co = find(*stbl, ['stco']); n = struct.unpack('>I', b[co[0]+4:co[0]+8])[0]
    offs = struct.unpack('>%dI' % n, b[co[0]+8:co[0]+8+4*n])
    sc = find(*stbl, ['stsc']); m = struct.unpack('>I', b[sc[0]+4:sc[0]+8])[0]
    ent = [struct.unpack('>III', b[sc[0]+8+12*k:sc[0]+20+12*k]) for k in range(m)]
    pos = []
    for ci, o in enumerate(offs):
        spc = [x[1] for x in ent if x[0] <= ci+1][-1]
        pos += [o + q*fixed for q in range(spc)]
    key = bytes(b[pos[keyidx]:pos[keyidx]+fixed])
    for p in pos: b[p:p+fixed] = key
    print('flattened', len(pos), 'samples')
open(dst, 'wb').write(bytes(b))
