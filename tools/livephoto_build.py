"""Build a Live Photo video (.MOV) of ANY length on top of a camera Live Photo template.

Usage: python3 livephoto_build.py TEMPLATE.MOV OURS.mp4 OUT.MOV NEW-UUID KEYFRAME

- OURS.mp4: our frames, HEVC, coded 1920x1440 (portrait content rotated 90 deg CCW),
  constant 30 fps, no B-frames. Any number of frames.
- The template's Apple timed-metadata tracks are kept but rebuilt for that many frames at a
  uniform 30 fps: live-photo-info / smartstyle-info / texturestyle-info repeat the template's
  sample (constant = no camera shake), video-orientation stretches over the whole clip,
  still-image-time points at KEYFRAME with an identity still-image transform.
- Auxiliary picture tracks (depth/mattes) are dropped, the audio becomes silence,
  every UUID becomes NEW-UUID and every GPS position is blanked.
"""
import re, struct, sys

CONT = {'moov', 'trak', 'mdia', 'minf', 'stbl', 'edts', 'dinf', 'tref'}
FPS_UNITS = 20          # 1/30 s in the template's 600 timescale


def parse(b, s, e):
    out, i = [], s
    while i + 8 <= e:
        sz, t = struct.unpack('>I4s', b[i:i+8]); h = 8
        if sz == 1: sz = struct.unpack('>Q', b[i+8:i+16])[0]; h = 16
        if sz == 0: sz = e - i
        t = t.decode('latin1'); n = {'t': t, 'raw': b[i:i+sz]}
        if t in CONT: n['kids'] = parse(b, i+h, i+sz)
        out.append(n); i += sz
    return out


def ser(n):
    if 'kids' in n:
        body = b''.join(ser(k) for k in n['kids'])
        return struct.pack('>I4s', 8 + len(body), n['t'].encode('latin1')) + body
    return n['raw']


def box(t, payload): return {'t': t, 'raw': struct.pack('>I4s', 8 + len(payload), t.encode()) + payload}
def kid(n, t): return next((k for k in n['kids'] if k['t'] == t), None)
def path(n, *ts):
    for t in ts:
        n = kid(n, t)
        if n is None: return None
    return n


def samples(b, stbl):
    """list of (offset, size) for every sample of a track"""
    sz = kid(stbl, 'stsz')['raw'][8:]; fixed, cnt = struct.unpack('>II', sz[4:12])
    sizes = [fixed]*cnt if fixed else list(struct.unpack('>%dI' % cnt, sz[12:12+4*cnt]))
    co = kid(stbl, 'stco') or kid(stbl, 'co64'); cb = co['raw'][8:]; n = struct.unpack('>I', cb[4:8])[0]
    offs = struct.unpack('>%d%s' % (n, 'I' if co['t'] == 'stco' else 'Q'), cb[8:8+(4 if co['t'] == 'stco' else 8)*n])
    sc = kid(stbl, 'stsc')['raw'][8:]; m = struct.unpack('>I', sc[4:8])[0]
    ent = [struct.unpack('>III', sc[8+12*k:20+12*k]) for k in range(m)]
    out, si = [], 0
    for ci, o in enumerate(offs):
        spc = [e[1] for e in ent if e[0] <= ci+1][-1]
        for _ in range(spc):
            out.append((o, sizes[si])); o += sizes[si]; si += 1
    return out


def set_u32(node, off, val):
    r = bytearray(node['raw']); r[off:off+4] = struct.pack('>I', val); node['raw'] = bytes(r)


def table(stsd, stts_entries, sizes, stss=None):
    """sample table with every sample in one chunk (stco filled in later)"""
    kids = [stsd, box('stts', struct.pack('>II', 0, len(stts_entries)) + b''.join(struct.pack('>II', *e) for e in stts_entries))]
    if stss is not None: kids.append(stss)
    if len(set(sizes)) == 1:
        kids.append(box('stsz', struct.pack('>III', 0, sizes[0], len(sizes))))
    else:
        kids.append(box('stsz', struct.pack('>III', 0, 0, len(sizes)) + struct.pack('>%dI' % len(sizes), *sizes)))
    kids.append(box('stsc', struct.pack('>IIIII', 0, 1, 1, len(sizes), 1)))
    kids.append(box('stco', b''))
    return kids


def main(tpl_path, ours_path, out_path, new_id, keyframe):
    keyframe = int(keyframe)
    tb = open(tpl_path, 'rb').read(); ob = open(ours_path, 'rb').read()
    moov = next(n for n in parse(tb, 0, len(tb)) if n['t'] == 'moov')
    omoov = next(n for n in parse(ob, 0, len(ob)) if n['t'] == 'moov')
    ostbl = path(kid(omoov, 'trak'), 'mdia', 'minf', 'stbl')
    osamp = samples(ob, ostbl); N = len(osamp)
    assert 0 < keyframe < N, (keyframe, N)
    D = N * FPS_UNITS                       # clip duration in the 600 timescale
    key_t = keyframe * FPS_UNITS
    kept, chunks = [], []
    for k in moov['kids']:
        if k['t'] != 'trak': continue
        hdlr = path(k, 'mdia', 'hdlr')['raw'][16:20].decode()
        if hdlr == 'auxv': continue
        stbl = path(k, 'mdia', 'minf', 'stbl'); stsd = kid(stbl, 'stsd')
        tref = kid(k, 'tref')
        if tref:
            tref['kids'] = [x for x in tref['kids'] if x['t'] != 'cdep']
            if not tref['kids']: k['kids'].remove(tref)
        tsmp = samples(tb, stbl)
        dur = D
        if hdlr == 'vide':
            stbl['kids'] = table(kid(ostbl, 'stsd'), [(N, FPS_UNITS)], [s for _, s in osamp], kid(ostbl, 'stss'))
            data = b''.join(ob[o:o+s] for o, s in osamp)
        elif hdlr == 'soun':
            fixed = struct.unpack('>I', kid(stbl, 'stsz')['raw'][12:16])[0]
            rate = struct.unpack('>I', path(k, 'mdia', 'mdhd')['raw'][20:24])[0]
            cnt = D * rate // 600
            stbl['kids'] = table(stsd, [(cnt, 1)], [fixed]*cnt)
            data = bytes(fixed * cnt); dur = cnt
        else:
            raw = stsd['raw']
            if b'still-image-time' in raw:
                o, s = tsmp[0]; smp = bytearray(tb[o:o+s])
                h = struct.pack('>II', 0x50, 2); i = smp.find(h)
                if i >= 0: smp[i+8:i+80] = struct.pack('>9d', 1, 0, 0, 0, 1, 0, 0, 0, 1)
                stbl['kids'] = table(stsd, [(1, 1)], [len(smp)]); data = bytes(smp); dur = 1
            elif len(tsmp) == 1:            # video-orientation: one sample for the whole clip
                o, s = tsmp[0]
                stbl['kids'] = table(stsd, [(1, D)], [s]); data = tb[o:o+s]
            else:                           # per-frame info: repeat the template's sample (constant)
                o, s = tsmp[min(61, len(tsmp)-1)]; smp = tb[o:o+s]
                stbl['kids'] = table(stsd, [(N, FPS_UNITS)], [s]*N); data = smp * N
        # durations
        mdhd = path(k, 'mdia', 'mdhd'); set_u32(mdhd, 24, dur)
        tkhd = kid(k, 'tkhd')
        elst = path(k, 'edts', 'elst')
        if b'still-image-time' in stsd['raw']:
            set_u32(tkhd, 28, key_t + 1)
            elst['raw'] = box('elst', struct.pack('>II', 0, 2) + struct.pack('>IiI', key_t, -1, 0x10000)
                              + struct.pack('>IiI', 1, 0, 0x10000))['raw']
        else:
            set_u32(tkhd, 28, D)
            if elst is not None:
                elst['raw'] = box('elst', struct.pack('>II', 0, 1) + struct.pack('>IiI', D, 0, 0x10000))['raw']
        kept.append((stbl, data)); chunks.append(data)
    moov['kids'] = [n for n in moov['kids']
                    if n['t'] != 'trak' or path(n, 'mdia', 'hdlr')['raw'][16:20] != b'auxv']
    set_u32(kid(moov, 'mvhd'), 24, D)
    ftyp = next(n for n in parse(tb, 0, len(tb)) if n['t'] == 'ftyp')['raw']
    pos = len(ftyp) + 8
    for stbl, data in kept:
        st = kid(stbl, 'stco'); st['raw'] = box('stco', struct.pack('>III', 0, 1, pos))['raw']; pos += len(data)
    mv = ser(moov)
    for u in set(re.findall(rb'[0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{12}', mv)):
        mv = mv.replace(u, new_id.encode())
    mv = re.sub(rb'[+-]\d+\.\d+[+-]\d+\.\d+(?:[+-]\d+\.\d+)?/', lambda m: re.sub(rb'\d', b'0', m.group(0)), mv)
    data = b''.join(chunks)
    open(out_path, 'wb').write(ftyp + struct.pack('>I4s', 8 + len(data), b'mdat') + data + mv)


if __name__ == '__main__':
    main(*sys.argv[1:6])
