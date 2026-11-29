import Capacitor
import Foundation
import Photos
import UniformTypeIdentifiers

final class FarolViewController: CAPBridgeViewController {
    override func capacitorDidLoad() {
        bridge?.registerPluginInstance(FarolLivePhotoPlugin())
    }
}

@objc(FarolLivePhotoPlugin)
public final class FarolLivePhotoPlugin: CAPPlugin, CAPBridgedPlugin {
    public let identifier = "FarolLivePhotoPlugin"
    public let jsName = "FarolLivePhoto"
    public let pluginMethods: [CAPPluginMethod] = [
        CAPPluginMethod(name: "save", returnType: CAPPluginReturnPromise)
    ]

    @objc func save(_ call: CAPPluginCall) {
        guard let photo = call.getString("photo").flatMap({ Data(base64Encoded: $0) }),
              let video = call.getString("video").flatMap({ Data(base64Encoded: $0) }),
              !photo.isEmpty, !video.isEmpty else {
            call.reject("A imagem ou o vídeo da Live Photo está inválido.", "INVALID_MEDIA")
            return
        }

        PHPhotoLibrary.requestAuthorization(for: .addOnly) { status in
            guard status == .authorized || status == .limited else {
                call.reject("Permita que o Farol Alto adicione fotos em Ajustes.", "PHOTO_ACCESS")
                return
            }

            PHPhotoLibrary.shared().performChanges {
                let request = PHAssetCreationRequest.forAsset()
                let photoOptions = PHAssetResourceCreationOptions()
                photoOptions.originalFilename = "FarolAlto.jpg"
                photoOptions.uniformTypeIdentifier = UTType.jpeg.identifier
                request.addResource(with: .photo, data: photo, options: photoOptions)
                let videoOptions = PHAssetResourceCreationOptions()
                videoOptions.originalFilename = "FarolAlto.mov"
                videoOptions.uniformTypeIdentifier = UTType.quickTimeMovie.identifier
                request.addResource(with: .pairedVideo, data: video, options: videoOptions)
            } completionHandler: { success, error in
                if success {
                    call.resolve()
                } else {
                    call.reject(error?.localizedDescription ?? "O Fotos recusou a Live Photo.", "PHOTO_SAVE", error)
                }
            }
        }
    }
}
