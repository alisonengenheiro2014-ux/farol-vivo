import SwiftUI
import WebKit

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

final class Bridge: NSObject, WKScriptMessageHandler {
    weak var webView: WKWebView?

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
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

    static func jsString(_ s: String) -> String {
        let data = (try? JSONSerialization.data(withJSONObject: [s])) ?? Data("[\"\"]".utf8)
        let arr = String(decoding: data, as: UTF8.self)
        return String(arr.dropFirst().dropLast())
    }
}
