import SwiftUI
import Photos
import UniformTypeIdentifiers

/* Farol Teste: saves a photo + video pair into Photos as ONE Live Photo
   (PHAssetCreationRequest with .photo + .pairedVideo), the same way the Camera
   and the converter apps do. Used to find out which kind of file iOS accepts
   as a moving Lock Screen wallpaper. */

@main
struct FarolTesteApp: App {
    var body: some Scene { WindowGroup { ContentView() } }
}

struct ContentView: View {
    @State private var status = "Toque em um botão para salvar a Live Photo no app Fotos."
    @State private var picking = false

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                Text("Farol Teste").font(.largeTitle).bold()
                Text("Cada botão salva uma Live Photo no Fotos. Depois: Fotos › abrir a foto › Compartilhar › Usar como Imagem de Fundo.")
                    .foregroundStyle(.secondary)

                Button { saveBundled("FarolTeste") } label: {
                    label("1. Farol com as trilhas da câmera", "O teste principal")
                }
                Button { saveBundled("FarolSimples") } label: {
                    label("2. Farol simples (sem as trilhas)", "Comparação: igual a um conversor")
                }
                Button { picking = true } label: {
                    label("3. Escolher foto + vídeo nos Arquivos", "Para os próximos testes (selecione os 2 arquivos)")
                }

                Text(status).font(.callout).padding(.top, 8)
            }
            .padding()
        }
        .fileImporter(isPresented: $picking,
                      allowedContentTypes: [.image, .movie, .quickTimeMovie, .mpeg4Movie],
                      allowsMultipleSelection: true) { result in
            switch result {
            case .failure(let e): status = "Erro ao escolher: \(e.localizedDescription)"
            case .success(let urls): savePicked(urls)
            }
        }
    }

    private func label(_ title: String, _ sub: String) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(title).font(.headline)
            Text(sub).font(.caption).foregroundStyle(.secondary)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding()
        .background(RoundedRectangle(cornerRadius: 14).fill(Color.blue.opacity(0.15)))
    }

    private func saveBundled(_ name: String) {
        guard let photo = Bundle.main.url(forResource: name, withExtension: "JPG"),
              let video = Bundle.main.url(forResource: name, withExtension: "MOV") else {
            status = "Arquivos de teste não encontrados no app."; return
        }
        save(photo: photo, video: video, what: name)
    }

    private func savePicked(_ urls: [URL]) {
        let tmp = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try? FileManager.default.createDirectory(at: tmp, withIntermediateDirectories: true)
        var photo: URL?, video: URL?
        for u in urls {
            let ok = u.startAccessingSecurityScopedResource()
            defer { if ok { u.stopAccessingSecurityScopedResource() } }
            let dst = tmp.appendingPathComponent(u.lastPathComponent)
            try? FileManager.default.removeItem(at: dst)
            guard (try? FileManager.default.copyItem(at: u, to: dst)) != nil else { continue }
            let ext = u.pathExtension.lowercased()
            if ["mov", "mp4", "m4v"].contains(ext) { video = dst } else { photo = dst }
        }
        guard let p = photo, let v = video else {
            status = "Escolha 2 arquivos: uma foto (JPG/HEIC) e um vídeo (MOV)."; return
        }
        save(photo: p, video: v, what: p.deletingPathExtension().lastPathComponent)
    }

    private func save(photo: URL, video: URL, what: String) {
        status = "Salvando \(what)…"
        PHPhotoLibrary.requestAuthorization(for: .addOnly) { auth in
            guard auth == .authorized || auth == .limited else {
                DispatchQueue.main.async { status = "Sem permissão para salvar no Fotos. Libere em Ajustes › Privacidade › Fotos." }
                return
            }
            PHPhotoLibrary.shared().performChanges({
                let req = PHAssetCreationRequest.forAsset()
                let opt = PHAssetResourceCreationOptions()
                opt.shouldMoveFile = false
                req.addResource(with: .photo, fileURL: photo, options: opt)
                req.addResource(with: .pairedVideo, fileURL: video, options: opt)
            }) { ok, err in
                DispatchQueue.main.async {
                    status = ok
                        ? "✅ \(what) salva no Fotos. Veja se tem o selo LIVE e tente como papel de parede."
                        : "❌ Não salvou: \(err?.localizedDescription ?? "erro desconhecido")"
                }
            }
        }
    }
}
