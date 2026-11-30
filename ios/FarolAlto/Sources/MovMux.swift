import Foundation

/* Swift port of tools/livephoto_build.py.
   Takes our HEVC frames (raw.mov written by AVAssetWriter) and the Apple metadata tracks of
   molde.mov, and writes one Live Photo .MOV with every track rebuilt for our frame count at a
   uniform 30 fps. Boxes are handled as plain byte arrays (32-bit sizes are enough here). */
enum MovMux {
    struct Failure: LocalizedError { let errorDescription: String? }

    final class Box {
        let type: String
        var raw: [UInt8]
        var kids: [Box]?
        init(_ type: String, raw: [UInt8], kids: [Box]? = nil) { self.type = type; self.raw = raw; self.kids = kids }
        func kid(_ t: String) -> Box? { kids?.first { $0.type == t } }
        func path(_ ts: String...) -> Box? {
            var n: Box? = self
            for t in ts { n = n?.kid(t) }
            return n
        }
        func serialize() -> [UInt8] {
            guard let kids = kids else { return raw }
            var body: [UInt8] = []
            for k in kids { body += k.serialize() }
            return be32(UInt32(8 + body.count)) + Array(type.utf8) + body
        }
        var handler: String { // hdlr handler type of a trak
            guard let h = path("mdia", "hdlr"), h.raw.count >= 20 else { return "" }
            return String(decoding: h.raw[16..<20], as: UTF8.self)
        }
    }

    static let containers: Set<String> = ["moov", "trak", "mdia", "minf", "stbl", "edts", "dinf", "tref"]
    static let unit: UInt32 = 20 // 1/30 s in the 600 timescale

    static func rd32(_ b: [UInt8], _ i: Int) -> UInt32 {
        UInt32(b[i]) << 24 | UInt32(b[i+1]) << 16 | UInt32(b[i+2]) << 8 | UInt32(b[i+3])
    }
    static func rd64(_ b: [UInt8], _ i: Int) -> UInt64 { UInt64(rd32(b, i)) << 32 | UInt64(rd32(b, i+4)) }
    static func be32(_ v: UInt32) -> [UInt8] { [UInt8(v >> 24 & 0xff), UInt8(v >> 16 & 0xff), UInt8(v >> 8 & 0xff), UInt8(v & 0xff)] }
    static func box(_ t: String, _ payload: [UInt8]) -> Box { Box(t, raw: be32(UInt32(8 + payload.count)) + Array(t.utf8) + payload) }
    static func set32(_ n: Box, _ off: Int, _ v: UInt32) { n.raw.replaceSubrange(off..<off+4, with: be32(v)) }

    static func parse(_ b: [UInt8], _ s: Int, _ e: Int) -> [Box] {
        var out: [Box] = []
        var i = s
        while i + 8 <= e {
            var size = Int(rd32(b, i)), h = 8
            let t = String(decoding: b[(i+4)..<(i+8)], as: UTF8.self)
            if size == 1 { size = Int(rd64(b, i+8)); h = 16 }
            if size == 0 { size = e - i }
            if size < h || i + size > e { break }
            if t == "mdat" { out.append(Box(t, raw: [])) }
            else if containers.contains(t) { out.append(Box(t, raw: Array(b[i..<(i+size)]), kids: parse(b, i+h, i+size))) }
            else { out.append(Box(t, raw: Array(b[i..<(i+size)]))) }
            i += size
        }
        return out
    }

    /// (offset, size) of every sample of a track
    static func samples(_ stbl: Box) throws -> [(Int, Int)] {
        guard let stsz = stbl.kid("stsz"), let stsc = stbl.kid("stsc"), let co = stbl.kid("stco") ?? stbl.kid("co64") else {
            throw Failure(errorDescription: "Tabela de amostras incompleta.")
        }
        let z = stsz.raw, fixed = Int(rd32(z, 12)), count = Int(rd32(z, 16))
        let sizes = fixed > 0 ? Array(repeating: fixed, count: count) : (0..<count).map { Int(rd32(z, 20 + 4*$0)) }
        let c = co.raw, n = Int(rd32(c, 12)), wide = co.type == "co64"
        let offs = (0..<n).map { wide ? Int(rd64(c, 16 + 8*$0)) : Int(rd32(c, 16 + 4*$0)) }
        let sc = stsc.raw, m = Int(rd32(sc, 12))
        let ent = (0..<m).map { (Int(rd32(sc, 16 + 12*$0)), Int(rd32(sc, 20 + 12*$0))) }
        var out: [(Int, Int)] = [], si = 0
        for (ci, start) in offs.enumerated() {
            let spc = ent.last { $0.0 <= ci + 1 }?.1 ?? 1
            var o = start
            for _ in 0..<spc where si < sizes.count { out.append((o, sizes[si])); o += sizes[si]; si += 1 }
        }
        return out
    }

    static func table(stsd: Box, stts: [(UInt32, UInt32)], sizes: [Int], stss: Box? = nil) -> [Box] {
        var k: [Box] = [stsd]
        var p = be32(0) + be32(UInt32(stts.count))
        for e in stts { p += be32(e.0) + be32(e.1) }
        k.append(box("stts", p))
        if let s = stss { k.append(s) }
        if Set(sizes).count == 1 {
            k.append(box("stsz", be32(0) + be32(UInt32(sizes[0])) + be32(UInt32(sizes.count))))
        } else {
            var q = be32(0) + be32(0) + be32(UInt32(sizes.count))
            for s in sizes { q += be32(UInt32(s)) }
            k.append(box("stsz", q))
        }
        k.append(box("stsc", be32(0) + be32(1) + be32(1) + be32(UInt32(sizes.count)) + be32(1)))
        k.append(box("stco", []))
        return k
    }

    static func build(template: URL, ours: URL, out: URL, id: String, keyFrame: Int) throws {
        let tb = [UInt8](try Data(contentsOf: template))
        let ob = [UInt8](try Data(contentsOf: ours))
        guard let moov = parse(tb, 0, tb.count).first(where: { $0.type == "moov" }),
              let ftyp = parse(tb, 0, tb.count).first(where: { $0.type == "ftyp" }),
              let omoov = parse(ob, 0, ob.count).first(where: { $0.type == "moov" }),
              let otrak = omoov.kids?.first(where: { $0.type == "trak" && $0.handler == "vide" }),
              let ostbl = otrak.path("mdia", "minf", "stbl"), let ostsd = ostbl.kid("stsd") else {
            throw Failure(errorDescription: "Vídeo ou molde ilegível.")
        }
        let osamp = try samples(ostbl)
        let N = osamp.count
        guard N > keyFrame else { throw Failure(errorDescription: "Vídeo curto demais (\(N) quadros).") }
        let D = UInt32(N) * unit, keyT = UInt32(keyFrame) * unit

        var kept: [(Box, [UInt8])] = []
        moov.kids = moov.kids?.filter { $0.type != "trak" || $0.handler != "auxv" }
        for trak in moov.kids ?? [] where trak.type == "trak" {
            guard let stbl = trak.path("mdia", "minf", "stbl"), let stsd = stbl.kid("stsd"),
                  let mdhd = trak.path("mdia", "mdhd"), let tkhd = trak.kid("tkhd") else { continue }
            if let tref = trak.kid("tref") {
                tref.kids = tref.kids?.filter { $0.type != "cdep" }
                if tref.kids?.isEmpty ?? true { trak.kids?.removeAll { $0 === tref } }
            }
            let tsmp = try samples(stbl)
            let isStill = contains(stsd.raw, "still-image-time")
            var data: [UInt8] = [], dur = D
            switch trak.handler {
            case "vide":
                stbl.kids = table(stsd: ostsd, stts: [(UInt32(N), unit)], sizes: osamp.map { $0.1 }, stss: ostbl.kid("stss"))
                for (o, s) in osamp { data += ob[o..<(o+s)] }
            case "soun":
                let fixed = Int(rd32(stbl.kid("stsz")!.raw, 12)), rate = Int(rd32(mdhd.raw, 20))
                let cnt = Int(D) * rate / 600
                stbl.kids = table(stsd: stsd, stts: [(UInt32(cnt), 1)], sizes: Array(repeating: fixed, count: cnt))
                data = Array(repeating: 0, count: fixed * cnt); dur = UInt32(cnt)
            default:
                guard let first = tsmp.first else { continue }
                var smp = Array(tb[first.0..<(first.0 + first.1)])
                if isStill {
                    stbl.kids = table(stsd: stsd, stts: [(1, 1)], sizes: [smp.count]); data = smp; dur = 1
                } else if tsmp.count == 1 {
                    stbl.kids = table(stsd: stsd, stts: [(1, D)], sizes: [smp.count]); data = smp
                } else {
                    stbl.kids = table(stsd: stsd, stts: [(UInt32(N), unit)], sizes: Array(repeating: smp.count, count: N))
                    for _ in 0..<N { data += smp }
                }
                smp = []
            }
            set32(mdhd, 24, dur)
            let elst = trak.path("edts", "elst")
            if isStill {
                set32(tkhd, 28, keyT + 1)
                elst?.raw = box("elst", be32(0) + be32(2) + be32(keyT) + be32(0xFFFF_FFFF) + be32(0x10000)
                                       + be32(1) + be32(0) + be32(0x10000)).raw
            } else {
                set32(tkhd, 28, D)
                elst?.raw = box("elst", be32(0) + be32(1) + be32(D) + be32(0) + be32(0x10000)).raw
            }
            kept.append((stbl, data))
        }
        if let mvhd = moov.kid("mvhd") { set32(mvhd, 24, D) }

        var pos = ftyp.raw.count + 8
        for (stbl, data) in kept {
            if let i = stbl.kids?.firstIndex(where: { $0.type == "stco" }) {
                stbl.kids?[i] = box("stco", be32(0) + be32(1) + be32(UInt32(pos)))
            }
            pos += data.count
        }
        var mv = moov.serialize()
        replaceUUIDs(&mv, with: Array(id.utf8))
        var file = ftyp.raw
        let total = kept.reduce(0) { $0 + $1.1.count }
        file += be32(UInt32(8 + total)) + Array("mdat".utf8)
        for (_, d) in kept { file += d }
        file += mv
        try Data(file).write(to: out)
    }

    static func contains(_ b: [UInt8], _ s: String) -> Bool {
        let n = Array(s.utf8)
        guard b.count >= n.count else { return false }
        for i in 0...(b.count - n.count) where b[i] == n[0] && Array(b[i..<(i+n.count)]) == n { return true }
        return false
    }

    /// every 36-char uppercase UUID string in the header becomes the new content identifier
    static func replaceUUIDs(_ b: inout [UInt8], with id: [UInt8]) {
        guard id.count == 36, b.count >= 36 else { return }
        let dash = UInt8(ascii: "-")
        func hex(_ c: UInt8) -> Bool { (48...57).contains(c) || (65...70).contains(c) }
        var i = 0
        while i + 36 <= b.count {
            var ok = true
            for k in 0..<36 {
                let c = b[i+k]
                if [8, 13, 18, 23].contains(k) { if c != dash { ok = false; break } } else if !hex(c) { ok = false; break }
            }
            if ok { b.replaceSubrange(i..<(i+36), with: id); i += 36 } else { i += 1 }
        }
    }
}
