// Copyright © 2026 MrNoooooooob. MIT.
import Foundation

@main
struct HDRAutomationTests {
    static func main() {
        let suite = "io.github.MrNoooooooob.mdc.tests.\(UUID().uuidString)"
        guard let defaults = UserDefaults(suiteName: suite) else { fatalError("Missing test defaults") }
        defer { defaults.removePersistentDomain(forName: suite) }

        let id = "test-external-display-uuid"
        assert(!HDRAutomation.enabled(for: id, defaults: defaults), "Default must be OFF")
        HDRAutomation.setEnabled(true, for: id, defaults: defaults)
        assert(HDRAutomation.enabled(for: id, defaults: defaults))
        assert(!HDRAutomation.enabled(for: "different-monitor", defaults: defaults))
        HDRAutomation.setEnabled(false, for: id, defaults: defaults)
        assert(!HDRAutomation.enabled(for: id, defaults: defaults))
        print("PASS: HDR automation is opt-in and per-display")
    }
}
