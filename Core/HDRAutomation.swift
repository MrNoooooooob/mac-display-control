// Copyright © 2026 MrNoooooooob. MIT.
// Opt-in only: never change HDR on launch/wake unless the user enabled it.
import Foundation

enum HDRAutomation {
    private static let key = "io.github.MrNoooooooob.mdc.autoNativeHDR.v1"

    static func enabled(for displayUUID: String, defaults: UserDefaults = .standard) -> Bool {
        defaults.dictionary(forKey: key)?[displayUUID] as? Bool ?? false
    }

    static func setEnabled(_ enabled: Bool, for displayUUID: String, defaults: UserDefaults = .standard) {
        guard !displayUUID.isEmpty else { return }
        var values = defaults.dictionary(forKey: key) as? [String: Bool] ?? [:]
        values[displayUUID] = enabled
        defaults.set(values, forKey: key)
    }
}
