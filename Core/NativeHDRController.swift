// Copyright © 2026 MrNoooooooob. MIT.
// Calls a bundled, isolated macOS helper. Never reports EDR as confirmed HDR.
import Foundation
import CoreGraphics

enum NativeHDRState: String {
    case on, off, unsupported, unavailable, error
    var description: String {
        switch self {
        case .on: return "HDR-Schalter EIN"
        case .off: return "HDR-Schalter AUS"
        case .unsupported: return "HDR in diesem Modus nicht verfügbar"
        case .unavailable: return "HDR-Steuerung nicht verfügbar"
        case .error: return "HDR-Umschaltung fehlgeschlagen"
        }
    }
}

struct NativeHDRResponse {
    let state: NativeHDRState
    let detail: String
}

enum NativeHDRController {
    static func status(displayID: CGDirectDisplayID) -> NativeHDRResponse {
        execute(action: "status", displayID: displayID)
    }

    static func setEnabled(_ enabled: Bool, displayID: CGDirectDisplayID) -> NativeHDRResponse {
        execute(action: enabled ? "on" : "off", displayID: displayID)
    }

    private static func execute(action: String, displayID: CGDirectDisplayID) -> NativeHDRResponse {
        guard CGDisplayIsBuiltin(displayID) == 0,
              (action == "status" || CGDisplayMirrorsDisplay(displayID) == kCGNullDirectDisplay) else {
            return NativeHDRResponse(state: .unavailable, detail: "Nur ungespiegelte externe Monitore")
        }
        guard let helper = Bundle.main.executableURL?.deletingLastPathComponent()
            .appendingPathComponent("mdc-hdr-helper"),
              FileManager.default.isExecutableFile(atPath: helper.path) else {
            return NativeHDRResponse(state: .unavailable, detail: "HDR-Hilfsprozess fehlt im App-Bundle")
        }

        let process = Process()
        process.executableURL = helper
        process.arguments = [action, String(displayID)]
        let output = Pipe()
        let errors = Pipe()
        process.standardOutput = output
        process.standardError = errors
        let finished = DispatchSemaphore(value: 0)
        process.terminationHandler = { _ in finished.signal() }
        do {
            try process.run()
            if finished.wait(timeout: .now() + 8) == .timedOut {
                if process.isRunning { process.terminate() }
                return NativeHDRResponse(state: .error,
                    detail: "HDR-Hilfsprozess hat nach 8 Sekunden nicht geantwortet")
            }
        } catch {
            return NativeHDRResponse(state: .error, detail: "HDR-Hilfsprozess konnte nicht starten: \(error.localizedDescription)")
        }
        let value = String(data: output.fileHandleForReading.readDataToEndOfFile(),
                           encoding: .utf8)?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
        let reason = String(data: errors.fileHandleForReading.readDataToEndOfFile(),
                            encoding: .utf8)?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
        if process.terminationStatus == 0, let state = NativeHDRState(rawValue: value) {
            return NativeHDRResponse(state: state, detail: state.description)
        }
        let detail = reason.isEmpty ? "macOS hat die HDR-Änderung nicht bestätigt" : reason
        return NativeHDRResponse(state: .error, detail: detail)
    }
}
