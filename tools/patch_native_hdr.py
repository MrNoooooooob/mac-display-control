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
            hdrControl.isEnabled = (hidpi.sessions[monitor.id] != nil
                || CGDisplayMirrorsDisplay(monitor.id) == kCGNullDirectDisplay)
                && !nativeHDROperations.contains(monitor.uuid)
                && !refreshChangesInProgress.contains(monitor.uuid)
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
                    guard stillPresent, !self.nativeHDROperations.contains(uuid) else { return }
                    self.nativeHDRStates[uuid] = result.state
                    self.nativeHDRDetails[uuid] = result.detail
                    self.nativeHDRPollAt[uuid] = Date()
                    self.rebuildMenu()
                }
            }
        }
        return nativeHDRStates[uuid] ?? .unavailable
    }

    private func hdrNotice(_ uuid: String, _ detail: String) {
        nativeHDRDetails[uuid] = detail
        dashboard?.model.lastNotice = detail
        health.record(.note, id: uuid, message: detail)
        rebuildMenu()
    }

    private func dashboardSetNativeHDR(uuid: String, enabled: Bool) {
        guard let display = Displays.external(excluding: hidpi.virtualIDs)
                .first(where: { $0.uuid == uuid }),
              !hidpi.pending.contains(display.id),
              !refreshChangesInProgress.contains(uuid),
              !nativeHDROperations.contains(uuid) else { return }
        let session = hidpi.sessions[display.id]
        guard session != nil || CGDisplayMirrorsDisplay(display.id) == kCGNullDirectDisplay else {
            hdrNotice(uuid, "Fremde Spiegelung aktiv – HDR nicht verändert.")
            return
        }
        // Keep the original preferences. Reconcile is interlocked during
        // this transaction; a reconnect can still restore the saved mode.
        nativeHDROperations.insert(uuid)
        nativeHDRPollAt.removeValue(forKey: uuid)
        nativeHDRStates.removeValue(forKey: uuid)
        hdrConfirmations.removeValue(forKey: uuid)
        let oldRung = session?.currentRung
        let oldHz = CGDisplayCopyDisplayMode(display.id)?.refreshRate ?? display.refreshRate
        let restore = session != nil
        if restore { hidpi.disable(physicalID: display.id) }
        hdrNotice(uuid, restore ? "HiDPI kurz pausiert – HDR wird nativ aktiviert …" : "HDR wird nativ geschaltet …")
        waitForNativeHDR(uuid: uuid, enabled: enabled, restore: restore,
                         rung: oldRung, oldHz: oldHz, remaining: 12)
    }

    private func waitForNativeHDR(uuid: String, enabled: Bool, restore: Bool,
                                  rung: Rung?, oldHz: Double, remaining: Int) {
        guard nativeHDROperations.contains(uuid) else { return }
        guard let fresh = Displays.external(excluding: hidpi.virtualIDs)
                .first(where: { $0.uuid == uuid }),
              CGDisplayMirrorsDisplay(fresh.id) == kCGNullDirectDisplay,
              !hidpi.pending.contains(fresh.id) else {
            if remaining > 0 {
                DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) { [weak self] in
                    self?.waitForNativeHDR(uuid: uuid, enabled: enabled, restore: restore,
                        rung: rung, oldHz: oldHz, remaining: remaining - 1)
                }
            } else {
                finishHDRChange(uuid: uuid, result: NativeHDRResponse(state: .error,
                    detail: "Monitor wurde nicht rechtzeitig ungespiegelt."),
                    restore: restore, rung: rung, oldHz: oldHz)
            }
            return
        }
        let nativeID = fresh.id
        DispatchQueue.global(qos: .userInitiated).async { [weak self] in
            let result = NativeHDRController.setEnabled(enabled, displayID: nativeID)
            DispatchQueue.main.async { [weak self] in
                self?.finishHDRChange(uuid: uuid, result: result, restore: restore,
                                      rung: rung, oldHz: oldHz)
            }
        }
    }

    private func finishHDRChange(uuid: String, result: NativeHDRResponse,
                                 restore: Bool, rung: Rung?, oldHz: Double) {
        nativeHDRStates[uuid] = result.state
        nativeHDRPollAt[uuid] = Date()
        if restore {
            // Restore the exact previous rung, even after HDR failure.
            // No forced Hz change: report a system-selected change instead.
            restoreHiDPISafely(uuid: uuid, rung: rung)
            hdrNotice(uuid, "Nativ: \(result.detail). HiDPI wird wiederhergestellt …")
            verifyRestoredHDR(uuid: uuid, nativeResult: result, oldHz: oldHz, remaining: 16)
        } else {
            nativeHDROperations.remove(uuid)
            hdrNotice(uuid, result.detail)
        }
    }

    private func verifyRestoredHDR(uuid: String, nativeResult: NativeHDRResponse,
                                   oldHz: Double, remaining: Int) {
        guard let fresh = Displays.external(excluding: hidpi.virtualIDs)
                .first(where: { $0.uuid == uuid }),
              let session = hidpi.sessions[fresh.id],
              CGDisplayMirrorsDisplay(fresh.id) == session.virtualID,
              !hidpi.pending.contains(fresh.id) else {
            if remaining > 0 {
                DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) { [weak self] in
                    self?.verifyRestoredHDR(uuid: uuid, nativeResult: nativeResult,
                        oldHz: oldHz, remaining: remaining - 1)
                }
            } else {
                nativeHDROperations.remove(uuid)
                hdrNotice(uuid, "Nativ: \(nativeResult.detail). HiDPI-Wiederherstellung nicht bestätigt; gespeichertes Profil bleibt erhalten.")
            }
            return
        }
        let physicalID = fresh.id
        let measured = CGDisplayCopyDisplayMode(physicalID)?.refreshRate ?? fresh.refreshRate
        DispatchQueue.global(qos: .utility).async { [weak self] in
            // Read only: private helper refuses writes on mirrored displays.
            let after = NativeHDRController.status(displayID: physicalID)
            DispatchQueue.main.async { [weak self] in
                guard let self else { return }
                self.nativeHDROperations.remove(uuid)
                let stillMirrored = self.hidpi.sessions[physicalID] != nil
                let hzNote = abs(measured - oldHz) >= 0.8 ? " Bildrate jetzt \(Int(measured.rounded())) Hz statt \(Int(oldHz.rounded())) Hz." : ""
                let note = stillMirrored
                    ? "HiDPI wiederhergestellt. Nativ: \(nativeResult.detail). Danach: \(after.detail). Kein Nachweis der HDR-Ausgabe." + hzNote
                    : "HiDPI-Spiegelung hat sich während der Prüfung geändert."
                self.hdrNotice(uuid, note)
            }
        }
    }

    @objc private func toggleNativeHDRFromMenu(_ sender: NSMenuItem) {
        guard let uuid = sender.representedObject as? String,
              let display = Displays.external(excluding: hidpi.virtualIDs)
                .first(where: { $0.uuid == uuid }) else { return }
        dashboardSetNativeHDR(uuid: uuid, enabled: nativeHDRState(for: display) != .on)
    }

    private func applyAutomaticNativeHDRIfAllowed(remaining: Int = 3) {
        var waiting = false
        for display in Displays.external(excluding: hidpi.virtualIDs) {
            guard HDRAutomation.enabled(for: display.uuid) else { continue }
            if nativeHDROperations.contains(display.uuid) { continue }
            if hidpi.pending.contains(display.id) || refreshChangesInProgress.contains(display.uuid) {
                waiting = true
                continue
            }
            if nativeHDRState(for: display) != .on {
                dashboardSetNativeHDR(uuid: display.uuid, enabled: true)
            }
        }
        if waiting && remaining > 0 {
            DispatchQueue.main.asyncAfter(deadline: .now() + 4) { [weak self] in
                self?.applyAutomaticNativeHDRIfAllowed(remaining: remaining - 1)
            }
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
                if enabled {
                    self?.dashboardSetNativeHDR(uuid: uuid, enabled: true)
                }
                self?.rebuildMenu()
            }
'''
)

replace_one(
    '                hdrConfirmedByUser: hdrConfirmed(for: physical),\n',
    '''                hdrConfirmedByUser: hdrConfirmed(for: physical),
                nativeHDRState: nativeHDRState(for: physical),
                nativeHDRDetail: foreignMirror ? "Fremde Spiegelung – keine Umschaltung" : (nativeHDRDetails[physical.uuid] ?? "HDR-Schalter bei HiDPI nicht direkt nachweisbar"),
                nativeHDRCanToggle: !foreignMirror
                    && !hidpi.pending.contains(physical.id)
                    && !refreshChangesInProgress.contains(physical.uuid)
                    && !nativeHDROperations.contains(physical.uuid),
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

# Prevent reconcile and simultaneous dashboard mode changes from interfering.
replace_one('            && enableRetries.allows(display.uuid)\n',
            '            && enableRetries.allows(display.uuid)\n            && !nativeHDROperations.contains(display.uuid)\n')
for method in ['dashboardSetHiDPI(uuid: String, enabled: Bool)',
               'dashboardSetRung(uuid: String, rung: Rung)',
               'dashboardSetRefreshRate(uuid: String, hz: Int)']:
    anchor = '    private func ' + method + ' {\n'
    replace_one(anchor, anchor + '        guard !nativeHDROperations.contains(uuid) else { return }\n')
replace_one('            toggle.isEnabled = !externalMirror\n',
            '            toggle.isEnabled = !externalMirror && !nativeHDROperations.contains(display.uuid)\n')

path.write_text(s)
print("Integrated direct native HDR menu action, dashboard callback and readback.")
