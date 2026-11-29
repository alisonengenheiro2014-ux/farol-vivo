"""Usage: python3 livephoto_transplant.py CAMERA.MOV OURS.mp4 OUT.MOV NEW-UUID [simple]

Transplant: camera Live Photo MOV as template, our HEVC frames as the main video.
Keeps the Apple timed-metadata tracks (live-photo-info, still-image-time, orientation...),
drops the auxiliary picture tracks, silences the audio, sets a new content identifier."""
import struct, sys, uuid

CONT = {'moov', 'trak', 'mdia', 'minf', 'stbl', 'edts', 'dinf', 'tref'}

def parse(b, s, e):
    out, i = [], s
    while i + 8 <= e:
        sz, t = struct.unpack('>I4s', b[i:i+8]); h = 8
        if sz == 1: sz = struct.unpack('>Q', b[i+8:i+16])[0]; h = 16
        if sz == 0: sz = e - i
        t = t.decode('latin1')
        node = {'t': t, 'raw': b[i:i+sz]}
        if t in CONT: node['kids'] = parse(b, i+h, i+sz)
        out.append(node); i += sz
    return out

def ser(n):
    if 'kids' in n:
        body = b''.join(ser(k) for k in n['kids'])
        return struct.pack('>I4s', 8 + len(body), n['t'].encode('latin1')) + body
    return n['raw']

def box(t, payload): return struct.pack('>I4s', 8 + len(payload), t.encode()) + payload
def kid(n, t): return next((k for k in n['kids'] if k['t'] == t), None)
def path(n, *ts):
    for t in ts:
        n = kid(n, t)
        if n is None: return None
    return n
def body(n): return n['raw'][8:]

def samples_info(b, stbl):
    """returns list of chunks: (file_offset, byte_len) and per-sample sizes"""
    stsz = body(kid(stbl, 'stsz')); fixed, cnt = struct.unpack('>II', stsz[4:12])
    sizes = [fixed]*cnt if fixed else list(struct.unpack('>%dI' % cnt, stsz[12:12+4*cnt]))
    co = kid(stbl, 'stco') or kid(stbl, 'co64'); cb = body(co); n = struct.unpack('>I', cb[4:8])[0]
    offs = struct.unpack('>%d%s' % (n, 'I' if co['t'] == 'stco' else 'Q'), cb[8:])
    sc = body(kid(stbl, 'stsc')); m = struct.unpack('>I', sc[4:8])[0]
    ent = [struct.unpack('>III', sc[8+12*k:20+12*k]) for k in range(m)]
    chunks, si = [], 0
    for ci in range(n):
        spc = [e[1] for e in ent if e[0] <= ci+1][-1]
        ln = sum(sizes[si:si+spc]); si += spc
        chunks.append((offs[ci], ln))
    return chunks, sizes

def main(cam_path, ours_path, out_path, new_id):
    cam = open(cam_path, 'rb').read(); ours = open(ours_path, 'rb').read()
    top = parse(cam, 0, len(cam)); moov = next(n for n in top if n['t'] == 'moov')
    otop = parse(ours, 0, len(ours)); omoov = next(n for n in otop if n['t'] == 'moov')
    otrak = kid(omoov, 'trak'); ostbl = path(otrak, 'mdia', 'minf', 'stbl')
    ochunks, osizes = samples_info(ours, ostbl)
    odata = b''.join(ours[o:o+l] for o, l in ochunks)
    assert len(osizes) == 73, len(osizes)

    keep, payloads = [], []   # (stco-node-owner stbl, [chunk bytes])
    new_kids = []
    for k in moov['kids']:
        if k['t'] != 'trak': new_kids.append(k); continue
        tid = struct.unpack('>I', body(kid(k, 'tkhd'))[12:16])[0]
        hdlr = body(path(k, 'mdia', 'hdlr'))[8:12].decode()
        if hdlr == 'auxv': continue                      # drop depth/matte tracks
        if SIMPLE and hdlr == 'meta' and b'still-image-time' not in k['raw']: continue
        tref = kid(k, 'tref')
        if tref: tref['kids'] = [x for x in tref['kids'] if x['t'] != 'cdep']
        if tref is not None and not tref['kids']: k['kids'].remove(tref)
        stbl = path(k, 'mdia', 'minf', 'stbl')
        if tid == 1:   # main video: our frames
            stsd = kid(ostbl, 'stsd'); stss = kid(ostbl, 'stss')
            n = len(osizes)
            stsz = box('stsz', struct.pack('>III', 0, 0, n) + struct.pack('>%dI' % n, *osizes))
            stsc = box('stsc', struct.pack('>IIIII', 0, 1, 1, n, 1))
            kids = [stsd, kid(stbl, 'stts'), stss, {'t': 'stsc', 'raw': stsc}, {'t': 'stsz', 'raw': stsz}, {'t': 'stco', 'raw': b''}]
            stbl['kids'] = kids
            chunks = [odata]
        else:
            ch, _ = samples_info(cam, stbl)
            chunks = [cam[o:o+l] for o, l in ch]
            if hdlr == 'soun': chunks = [bytes(len(c)) for c in chunks]   # silence
            stbl['kids'] = [x for x in stbl['kids'] if x['t'] not in ('stco', 'co64')] + [{'t': 'stco', 'raw': b''}]
        keep.append((stbl, chunks)); new_kids.append(k)
    moov['kids'] = new_kids

    ftyp = next(n for n in top if n['t'] == 'ftyp')['raw']
    def build(base):
        pos = base; for_stco = []
        for stbl, chunks in keep:
            offs = []
            for c in chunks: offs.append(pos); pos += len(c)
            st = next(x for x in stbl['kids'] if x['t'] == 'stco')
            st['raw'] = box('stco', struct.pack('>II', 0, len(offs)) + struct.pack('>%dI' % len(offs), *offs))
        return ser(moov)
    data = b''.join(c for _, cs in keep for c in cs)
    mdat = struct.pack('>I4s', 8 + len(data), b'mdat') + data
    mv = build(len(ftyp) + 8)
    import re
    # content identifier of the template (a UUID next to the key) -> new one
    for old_id in set(re.findall(rb'[0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{12}', mv)):
        mv = mv.replace(old_id, new_id.encode())
    # never carry the template's GPS position: blank every ISO6709 value (same length)
    mv = re.sub(rb'[+-]\d+\.\d+[+-]\d+\.\d+(?:[+-]\d+\.\d+)?/', lambda m: re.sub(rb'\d', b'0', m.group(0)), mv)
    open(out_path, 'wb').write(ftyp + mdat + mv)

SIMPLE = False
if __name__ == '__main__':
    SIMPLE = len(sys.argv) > 5 and sys.argv[5] == 'simple'
    main(*sys.argv[1:5])
