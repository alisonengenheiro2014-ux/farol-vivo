import Foundation
import AVFoundation
import CoreImage
import ImageIO
import Photos
import UniformTypeIdentifiers

/* The recipe found by testing on iOS 27 (ios-teste/LEIA-ME.md):
   - video HEVC, coded 1920x1440 "lying down" with the camera's rotation, on top of the
     camera Live Photo metadata tracks (molde.mov, built by tools/livephoto_build.py);
   - photo JPEG 4032x3024 "lying down" + Orientation 6 + the content identifier;
   - the 9:16 picture centred on a 3:4 canvas, sides filled with the blurred picture;
   - P10 timing: headlights off, switch on in one frame (frame 68), key photo at frame 74. */
enum LivePhotoMaker {
    static let totalFrames = 79
    static let switchOnFrame = 68
    static let keyFrame = 74

    enum Failure: LocalizedError {
        case step(String)
        var errorDescription: String? { if case .step(let s) = self { return s }; return nil }
    }

    static func make(off: CGImage, on: CGImage, done: @escaping (Result<Void, Error>) -> Void) {
        do {
            let id = UUID().uuidString
            let tmp = FileManager.default.temporaryDirectory.appendingPathComponent("farol-\(id)")
            try FileManager.default.createDirectory(at: tmp, withIntermediateDirectories: true)
            let raw = tmp.appendingPathComponent("raw.mov")
            let movie = tmp.appendingPathComponent("FarolAlto.MOV")
            let photo = tmp.appendingPathComponent("FarolAlto.JPG")

            guard let offV = canvas(off, width: 1440, height: 1920).flatMap(lyingDown),
                  let onV = canvas(on, width: 1440, height: 1920).flatMap(lyingDown),
                  let onP = canvas(on, width: 3024, height: 4032).flatMap(lyingDown) else {
                throw Failure.step("Falha ao montar as imagens.")
            }
            try encode(off: offV, on: onV, to: raw)
            guard let molde = Bundle.main.url(forResource: "molde", withExtension: "mov") else {
                throw Failure.step("Molde da Live Photo não encontrado no app.")
            }
            try MovMux.build(template: molde, ours: raw, out: movie, id: id, keyFrame: keyFrame)
            try writePhoto(onP, id: id, to: photo)
            savePair(photo: photo, video: movie) { result in
                try? FileManager.default.removeItem(at: tmp)
                done(result)
            }
        } catch {
            done(.failure(error))
        }
    }

    /// saves a photo + paired video into Photos as one Live Photo, files untouched
    static func savePair(photo: URL, video: URL, done: @escaping (Result<Void, Error>) -> Void) {
        PHPhotoLibrary.requestAuthorization(for: .addOnly) { status in
            guard status == .authorized || status == .limited else {
                done(.failure(Failure.step("Sem permissão para salvar no Fotos (Ajustes › Privacidade › Fotos)."))); return
            }
            PHPhotoLibrary.shared().performChanges({
                let req = PHAssetCreationRequest.forAsset()
                let opt = PHAssetResourceCreationOptions()
                opt.shouldMoveFile = false
                req.addResource(with: .photo, fileURL: photo, options: opt)
                req.addResource(with: .pairedVideo, fileURL: video, options: opt)
            }) { ok, err in
                if ok { done(.success(())) } else { done(.failure(err ?? Failure.step("O Fotos recusou o arquivo."))) }
            }
        }
    }

    // MARK: images

    private static let ci = CIContext(options: [.useSoftwareRenderer: false])

    /// portrait canvas (3:4): the whole 9:16 picture in the middle, sides = blurred picture
    static func canvas(_ img: CGImage, width: Int, height: Int) -> CGImage? {
        let W = CGFloat(width), H = CGFloat(height)
        let src = CIImage(cgImage: img)
        let iw = src.extent.width, ih = src.extent.height
        let fill = max(W / iw, H / ih)
        var bg = src.transformed(by: CGAffineTransform(scaleX: fill, y: fill))
        bg = bg.transformed(by: CGAffineTransform(translationX: (W - iw * fill) / 2, y: (H - ih * fill) / 2))
        bg = bg.clampedToExtent()
            .applyingGaussianBlur(sigma: Double(W) * 0.02)
            .applyingFilter("CIColorControls", parameters: [kCIInputBrightnessKey: -0.05])
            .cropped(to: CGRect(x: 0, y: 0, width: W, height: H))
        let fit = H / ih
        let fg = src.transformed(by: CGAffineTransform(scaleX: fit, y: fit))
            .transformed(by: CGAffineTransform(translationX: (W - iw * fit) / 2, y: 0))
        let out = fg.composited(over: bg).cropped(to: CGRect(x: 0, y: 0, width: W, height: H))
        return ci.createCGImage(out, from: CGRect(x: 0, y: 0, width: W, height: H),
                                format: .RGBA8, colorSpace: CGColorSpace(name: CGColorSpace.sRGB))
    }

    /// stored the way the camera stores it: rotated 90 deg counter-clockwise (shown upright by Orientation 6 / the track matrix)
    static func lyingDown(_ img: CGImage) -> CGImage? {
        let w = img.width, h = img.height
        guard let ctx = CGContext(data: nil, width: h, height: w, bitsPerComponent: 8, bytesPerRow: 0,
                                  space: CGColorSpace(name: CGColorSpace.sRGB)!,
                                  bitmapInfo: CGImageAlphaInfo.premultipliedFirst.rawValue | CGBitmapInfo.byteOrder32Little.rawValue)
        else { return nil }
        ctx.translateBy(x: CGFloat(h), y: 0)
        ctx.rotate(by: .pi / 2)
        ctx.draw(img, in: CGRect(x: 0, y: 0, width: w, height: h))
        return ctx.makeImage()
    }

    static func writePhoto(_ img: CGImage, id: String, to url: URL) throws {
        guard let dest = CGImageDestinationCreateWithURL(url as CFURL, UTType.jpeg.identifier as CFString, 1, nil) else {
            throw Failure.step("Falha ao criar a foto.")
        }
        let props: [CFString: Any] = [
            kCGImagePropertyOrientation: 6,
            kCGImageDestinationLossyCompressionQuality: 0.92,
            kCGImagePropertyMakerAppleDictionary: ["17": id],
            kCGImagePropertyTIFFDictionary: [kCGImagePropertyTIFFMake: "Apple", kCGImagePropertyTIFFOrientation: 6],
        ]
        CGImageDestinationAddImage(dest, img, props as CFDictionary)
        guard CGImageDestinationFinalize(dest) else { throw Failure.step("Falha ao gravar a foto.") }
    }

    // MARK: video

    static func pixelBuffer(_ img: CGImage) -> CVPixelBuffer? {
        var pb: CVPixelBuffer?
        let attrs: [CFString: Any] = [kCVPixelBufferCGImageCompatibilityKey: true, kCVPixelBufferCGBitmapContextCompatibilityKey: true]
        CVPixelBufferCreate(kCFAllocatorDefault, img.width, img.height, kCVPixelFormatType_32BGRA, attrs as CFDictionary, &pb)
        guard let buf = pb else { return nil }
        CVPixelBufferLockBaseAddress(buf, [])
        defer { CVPixelBufferUnlockBaseAddress(buf, []) }
        guard let ctx = CGContext(data: CVPixelBufferGetBaseAddress(buf), width: img.width, height: img.height,
                                  bitsPerComponent: 8, bytesPerRow: CVPixelBufferGetBytesPerRow(buf),
                                  space: CGColorSpace(name: CGColorSpace.sRGB)!,
                                  bitmapInfo: CGImageAlphaInfo.premultipliedFirst.rawValue | CGBitmapInfo.byteOrder32Little.rawValue)
        else { return nil }
        ctx.draw(img, in: CGRect(x: 0, y: 0, width: img.width, height: img.height))
        return buf
    }

    static func encode(off: CGImage, on: CGImage, to url: URL) throws {
        try? FileManager.default.removeItem(at: url)
        let writer = try AVAssetWriter(outputURL: url, fileType: .mov)
        let settings: [String: Any] = [
            AVVideoCodecKey: AVVideoCodecType.hevc,
            AVVideoWidthKey: off.width,
            AVVideoHeightKey: off.height,
            AVVideoCompressionPropertiesKey: [
                AVVideoAverageBitRateKey: 10_000_000,
                AVVideoAllowFrameReorderingKey: false,
                AVVideoMaxKeyFrameIntervalKey: 20,
                AVVideoExpectedSourceFrameRateKey: 30,
            ] as [String: Any],
        ]
        let input = AVAssetWriterInput(mediaType: .video, outputSettings: settings)
        input.expectsMediaDataInRealTime = false
        let adaptor = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: input, sourcePixelBufferAttributes: [
            kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA,
            kCVPixelBufferWidthKey as String: off.width,
            kCVPixelBufferHeightKey as String: off.height,
        ])
        writer.add(input)
        guard writer.startWriting() else { throw writer.error ?? Failure.step("Falha ao iniciar o vídeo.") }
        writer.startSession(atSourceTime: .zero)
        guard let offB = pixelBuffer(off), let onB = pixelBuffer(on) else { throw Failure.step("Falha ao preparar os quadros.") }
        for i in 0..<totalFrames {
            while !input.isReadyForMoreMediaData { Thread.sleep(forTimeInterval: 0.005) }
            if !adaptor.append(i < switchOnFrame ? offB : onB, withPresentationTime: CMTime(value: CMTimeValue(i), timescale: 30)) {
                throw writer.error ?? Failure.step("Falha ao gravar o quadro \(i).")
            }
        }
        input.markAsFinished()
        let sem = DispatchSemaphore(value: 0)
        writer.finishWriting { sem.signal() }
        sem.wait()
        if writer.status != .completed { throw writer.error ?? Failure.step("Falha ao terminar o vídeo.") }
    }
}
