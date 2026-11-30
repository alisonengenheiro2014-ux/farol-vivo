import SwiftUI
import WebKit
import UniformTypeIdentifiers

/* Farol Alto for iPhone: the web app (same files as the site) inside a WKWebView,
   plus a native bridge that turns two frames (headlights off / on) into a Live Photo
   that iOS accepts as a moving Lock Screen wallpaper. */

@main
struct FarolAltoApp: App {
    var body: some Scene {
        WindowGroup {
            WebAppView().ignoresSafeArea(.container, edges: .bottom)
        }
    }
}

struct WebAppView: UIViewRepresentable {
    func makeCoordinator() -> Bridge { Bridge() }

    func makeUIView(context: Context) -> WKWebView {
        let config = WKWebViewConfiguration()
        config.userContentController.add(context.coordinator, name: "livePhoto")
        config.allowsInlineMediaPlayback = true
        config.preferences.setValue(true, forKey: "allowFileAccessFromFileURLs")
        let web = WKWebView(frame: .zero, configuration: config)
        web.isOpaque = false
        web.backgroundColor = UIColor(red: 0.04, green: 0.05, blue: 0.06, alpha: 1)
        web.scrollView.contentInsetAdjustmentBehavior = .never
        context.coordinator.webView = web
        if let index = Bundle.main.url(forResource: "index", withExtension: "html", subdirectory: "Web") {
            web.loadFileURL(index, allowingReadAccessTo: index.deletingLastPathComponent())
        }
        return web
    }

    func updateUIView(_ uiView: WKWebView, context: Context) {}
}

final class Bridge: NSObject, WKScriptMessageHandler, UIDocumentPickerDelegate {
    weak var webView: WKWebView?

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        if message.name == "livePhoto", let body = message.body as? [String: Any], body["pick"] as? Bool == true {
            presentPicker(); return
        }
        guard message.name == "livePhoto",
              let body = message.body as? [String: Any],
              let off = Bridge.image(fromDataURL: body["off"] as? String),
              let on = Bridge.image(fromDataURL: body["on"] as? String) else {
            reply(false, "Não deu para ler as imagens do farol."); return
        }
        DispatchQueue.global(qos: .userInitiated).async {
            LivePhotoMaker.make(off: off, on: on) { result in
                switch result {
                case .success:
                    self.reply(true, "Pronto! Abra o app Fotos › a Live Photo nova › Compartilhar › Usar como Imagem de Fundo.")
                case .failure(let error):
                    self.reply(false, "Não deu para criar: \(error.localizedDescription)")
                }
            }
        }
    }

    // MARK: "Juntar foto + vídeo dos Arquivos": save a ready-made pair as one Live Photo, untouched

    private func presentPicker() {
        DispatchQueue.main.async {
            let picker = UIDocumentPickerViewController(forOpeningContentTypes: [.image, .movie, .quickTimeMovie, .mpeg4Movie], asCopy: true)
            picker.allowsMultipleSelection = true
            picker.delegate = self
            var top = self.webView?.window?.rootViewController
            while let next = top?.presentedViewController { top = next }
            top?.present(picker, animated: true)
        }
    }

    private func reply(_ ok: Bool, _ text: String) {
        let js = "window.farolNativeResult && window.farolNativeResult(\(ok), \(Bridge.jsString(text)))"
        DispatchQueue.main.async { self.webView?.evaluateJavaScript(js, completionHandler: nil) }
    }

    static func image(fromDataURL s: String?) -> CGImage? {
        guard let s = s, let comma = s.firstIndex(of: ",") else { return nil }
        guard let data = Data(base64Encoded: String(s[s.index(after: comma)...])),
              let src = CGImageSourceCreateWithData(data as CFData, nil) else { return nil }
        return CGImageSourceCreateImageAtIndex(src, 0, nil)
    }

    func documentPicker(_ controller: UIDocumentPickerViewController, didPickDocumentsAt urls: [URL]) {
        let videos = urls.filter { ["mov", "mp4", "m4v"].contains($0.pathExtension.lowercased()) }
        let photos = urls.filter { !videos.contains($0) }
        guard let photo = photos.first, let video = videos.first else {
            reply(false, "Escolha 2 arquivos juntos: a foto (JPG/HEIC) e o vídeo (MOV)."); return
        }
        LivePhotoMaker.savePair(photo: photo, video: video) { result in
            switch result {
            case .success: self.reply(true, "Pronto! A Live Photo está no app Fotos.")
            case .failure(let e): self.reply(false, "Não deu para juntar: \(e.localizedDescription)")
            }
        }
    }

    func documentPickerWasCancelled(_ controller: UIDocumentPickerViewController) {
        reply(false, "Cancelado.")
    }

    static func jsString(_ s: String) -> String {
        let data = (try? JSONSerialization.data(withJSONObject: [s])) ?? Data("[\"\"]".utf8)
        let arr = String(decoding: data, as: UTF8.self)
        return String(arr.dropFirst().dropLast())
    }
}
