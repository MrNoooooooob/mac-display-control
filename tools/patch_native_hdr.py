#!/usr/bin/env python3
"""Integrate experimental native HDR control after patch_machidpi.py.

No original machidpi code or SIP settings are modified. Fails if anchors
change, to prevent silently shipping an app without HDR buttons.
"""
from pathlib import Path
import sys

root = Path(sys.argv[1]).resolve()
path = root / "Sources/machidpi/AppDelegate.swift"
if not path.is_file():
    raise SystemExit("AppDelegate.swift not found")
s = path.read_text()

def replace_one(old: str, new: str) -> None:
    global s
    found = s.count(old)
    if found != 1:
        raise SystemExit(f"Native HDR patch anchor mismatch ({found}): {old[:90]}")
    s = s.replace(old, new)

replace_one(
    '    private let health = DisplayHealthJournal()\n',
    '''    private let health = DisplayHealthJournal()
    private var nativeHDRStates: [String: NativeHDRState] = [:]
    private var nativeHDRDetails: [String: String] = [:]
    private var nativeHDRPollAt: [String: Date] = [:]
    private var nativeHDRPending: Set<String> = []
    private var nativeHDROperations: Set<String> = []
'''
)

replace_one(
    '            menu.addItem(hdr)\n',
    '''            hdr.isEnabled = hidpi.sessions[monitor.id] != nil
            menu.addItem(hdr)
            let actualHDR = nativeHDRState(for: monitor)
            let hdrControl = NSMenuItem(
                title: actualHDR == .on ? "HDR direkt deaktivieren" : "HDR direkt aktivieren",
                action: #selector(toggleNativeHDRFromMenu(_:)), keyEquivalent: "")
            hdrControl.target = self
            hdrControl.representedObject = monitor.uuid
            hdrControl.isEnabled = (actualHDR == .on || actualHDR == .off)
                && !nativeHDROperations.contains(monitor.uuid)
                && !hidpi.pending.contains(monitor.id)
            menu.addItem(hdrControl)
'''
)

replace_one(
    '    private func updateStatusBar() {\n',
    '''    // A native HDR query runs off the main thread. Display UUIDs and
    // mode states may change on reconnect/sleep, so results are short-lived.
    private func nativeHDRState(for monitor: PhysicalDisplay) -> NativeHDRState {
        guard hidpi.sessions[monitor.id] == nil,
              CGDisplayMirrorsDisplay(monitor.id) == kCGNullDirectDisplay,
              !hidpi.pending.contains(monitor.id) else { return .unavailable }
        let uuid = monitor.uuid
        let now = Date()
        if let last = nativeHDRPollAt[uuid], now.timeIntervalSince(last) < 12 {
            return nativeHDRStates[uuid] ?? .unavailable
        }
        if !nativeHDRPending.contains(uuid) && !nativeHDROperations.contains(uuid) {
            nativeHDRPending.insert(uuid)
            let nativeID = monitor.id
            DispatchQueue.global(qos: .utility).async { [weak self] in
                let result = NativeHDRController.status(displayID: nativeID)
                DispatchQueue.main.async { [weak self] in
                    guard let self else { return }
                    self.nativeHDRPending.remove(uuid)
                    let stillPresent = Displays.external(excluding: self.hidpi.virtualIDs)
                        .contains { $0.uuid == uuid && $0.id == nativeID }
                    guard stillPresent else { return }
                    self.nativeHDRStates[uuid] = result.state
                    self.nativeHDRDetails[uuid] = result.detail
                    self.nativeHDRPollAt[uuid] = Date()
                    self.rebuildMenu()
                }
            }
        }
        return nativeHDRStates[uuid] ?? .unavailable
    }

    private func dashboardSetNativeHDR(uuid: String, enabled: Bool) {
        guard let display = Displays.external(excluding: hidpi.virtualIDs)
                .first(where: { $0.uuid == uuid }) else { return }
        guard hidpi.sessions[display.id] == nil,
              CGDisplayMirrorsDisplay(display.id) == kCGNullDirectDisplay,
              !hidpi.pending.contains(display.id),
              !refreshChangesInProgress.contains(uuid),
              !nativeHDROperations.contains(uuid) else {
            dashboard?.model.lastNotice = "HDR nicht während HiDPI-Spiegelung oder Bildratenwechsel umschalten."
            updateDashboard()
            return
        }
        nativeHDROperations.insert(uuid)
        let nativeID = display.id
        DispatchQueue.global(qos: .userInitiated).async { [weak self] in
            let result = NativeHDRController.setEnabled(enabled, displayID: nativeID)
            DispatchQueue.main.async { [weak self] in
                guard let self else { return }
                self.nativeHDROperations.remove(uuid)
                self.nativeHDRStates[uuid] = result.state
                self.nativeHDRDetails[uuid] = result.detail
                self.nativeHDRPollAt[uuid] = Date()
                self.dashboard?.model.lastNotice = result.detail
                self.health.record(.note, id: uuid, message:
                    "HDR direkt: \(result.detail)")
                self.rebuildMenu()
            }
        }
    }

    @objc private func toggleNativeHDRFromMenu(_ sender: NSMenuItem) {
        guard let uuid = sender.representedObject as? String,
              let display = Displays.external(excluding: hidpi.virtualIDs)
                .first(where: { $0.uuid == uuid }) else { return }
        let state = nativeHDRState(for: display)
        guard state == .on || state == .off else { return }
        dashboardSetNativeHDR(uuid: uuid, enabled: state == .off)
    }

    private func applyAutomaticNativeHDRIfAllowed() {
        for display in Displays.external(excluding: hidpi.virtualIDs) {
            guard HDRAutomation.enabled(for: display.uuid) else { continue }
            // dashboardSetNativeHDR enforces: native, unmirrored, no pending
            // refresh or virtual session. Never change resolution/refresh.
            dashboardSetNativeHDR(uuid: display.uuid, enabled: true)
        }
    }

    private func updateStatusBar() {
'''
)

replace_one(
    '        let hdr = hdrConfirmed(for: monitor) ? "HDR ✓*" : "HDR ?"\n',
    '''        let nativeHDR = nativeHDRState(for: monitor)
        let hdr = nativeHDR == .on ? "HDR ✓" :
            (nativeHDR == .off ? "HDR aus" :
                (hdrConfirmed(for: monitor) ? "HDR ✓*" : "HDR ?"))
        let hdrCompact = nativeHDR == .on ? "H✓" :
            (nativeHDR == .off ? "H–" : (hdrConfirmed(for: monitor) ? "H*" : "H?"))
'''
)
replace_one(
    '            ? "\\(retina ? "2×" : "1×") · \\(hdrConfirmed(for: monitor) ? "H*" : "H?") · \\(Int(hz.rounded()))Hz"\n',
    '            ? "\\(retina ? "2×" : "1×") · \\(hdrCompact) · \\(Int(hz.rounded()))Hz"\n'
)
replace_one(
    '        statusItem.button?.toolTip = "\\(monitor.name) | HDR ✓*: Schalter für diesen Modus manuell bestätigt (keine Signalmessung). Virtuelle Spiegelung kann HDR begrenzen."\n',
    '        statusItem.button?.toolTip = "\\(monitor.name) | \\(hdr): nativer macOS-Schalter oder nur manuell bestätigt*. Keine HDMI-Signalmessung."\n'
)

replace_one(
    '''            ui.model.setHDRConfirmed = { [weak self] uuid, enabled in
                self?.dashboardSetHDRConfirmed(uuid: uuid, enabled: enabled)
            }
''',
    '''            ui.model.setHDRConfirmed = { [weak self] uuid, enabled in
                self?.dashboardSetHDRConfirmed(uuid: uuid, enabled: enabled)
            }
            ui.model.setNativeHDR = { [weak self] uuid, enabled in
                self?.dashboardSetNativeHDR(uuid: uuid, enabled: enabled)
            }
            ui.model.setAutoHDR = { [weak self] uuid, enabled in
                HDRAutomation.setEnabled(enabled, for: uuid)
                self?.health.record(.note, id: uuid, message:
                    enabled ? "HDR-Automatik aktiviert" : "HDR-Automatik deaktiviert")
                self?.rebuildMenu()
            }
'''
)

replace_one(
    '                hdrConfirmedByUser: hdrConfirmed(for: physical),\n',
    '''                hdrConfirmedByUser: hdrConfirmed(for: physical),
                nativeHDRState: nativeHDRState(for: physical),
                nativeHDRDetail: (session != nil || foreignMirror) ? "HDR-Umschaltung wegen aktiver Spiegelung gesperrt" : (nativeHDRDetails[physical.uuid] ?? "HDR-Abfrage läuft …"),
                nativeHDRCanToggle: session == nil && !foreignMirror
                    && !hidpi.pending.contains(physical.id)
                    && !nativeHDROperations.contains(physical.uuid)
                    && (nativeHDRStates[physical.uuid] == .on
                        || nativeHDRStates[physical.uuid] == .off),
'''
)

# Opt-in HDR on start/wake AFTER any automatic profile request has settled.
# Two occurrences in the pinned app: launch and resume. No auto action
# occurs if the user did not enable HDRAutomation for this display.
auto_anchor = '            self?.applyAutomaticProfilesIfAllowed()\n'
if s.count(auto_anchor) != 2:
    raise SystemExit(f"HDR auto-start anchors changed ({s.count(auto_anchor)})")
s = s.replace(auto_anchor, auto_anchor +
    '''        DispatchQueue.main.asyncAfter(deadline: .now() + 16.0) { [weak self] in
            self?.applyAutomaticNativeHDRIfAllowed()
        }
''')

path.write_text(s)
print("Integrated direct native HDR menu action, dashboard callback and readback.")
