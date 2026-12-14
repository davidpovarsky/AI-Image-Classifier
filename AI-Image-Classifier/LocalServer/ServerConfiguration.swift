import Foundation

nonisolated struct LocalServerConfiguration: Sendable {
    static let host = "127.0.0.1"
    static let modelName = "MobileCLIP2-S2"
    // Downstream apps can bundle a different conversion of the same checkpoint.
    static let modelPrecision: String = {
        guard let url = Bundle.main.url(forResource: "MobileCLIP2S2ModelManifest", withExtension: "json"),
              let data = try? Data(contentsOf: url),
              let manifest = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              let precision = manifest["precision"] as? String else { return "unknown" }
        return precision
    }()

    static let serverVersion = 6
    static let inferenceMode: InferenceMode = .mobileCLIPPersonClassifier

    let port: UInt16
    let maximumImageBytes: Int
    let bearerToken: String

    static func makeDefault(defaults: UserDefaults = .standard) -> LocalServerConfiguration {
        LocalServerConfiguration(
            port: 8765,
            maximumImageBytes: 10 * 1024 * 1024,
            bearerToken: loadOrCreateToken(defaults: defaults)
        )
    }

    private static let tokenDefaultsKey = "localInferenceServerBearerToken"

    private static func loadOrCreateToken(defaults: UserDefaults) -> String {
        if let existing = defaults.string(forKey: tokenDefaultsKey), !existing.isEmpty {
            return existing
        }

        let token = UUID().uuidString
        defaults.set(token, forKey: tokenDefaultsKey)
        return token
    }
}
