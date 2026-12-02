## v1.1.2-beta – HDR/HiDPI transition (experimental)
- Temporarily pause owned mirror, request native HDR, restore prior rung and read back HDR status.
- Immediate opt-in activation and bounded retries for busy display.
- Preserve app icon; no changes to foreign mirrors.

## v1.1.0-beta – Direct HDR (in development)
- Direct native HDR on/off button and menu bar action
- Read back system HDR switch after action; report failure
- Optional on-launch / wake HDR enable per monitor (default OFF)
- Safety guards for native unmirrored displays, mode changes, unavailable HDR
- Isolated ObjC helper, Swift bridge and tested integration patch

# Changelog

## 1.0.0 – Source Preview (nicht als stabil getestet)
- Die Funktionen der bisherigen Beta-Planung zusammengeführt: 120-Hz-Schutz, Profile, erweiterte Menüleiste, lokale Display-Health-Ereignisse, opt-in Profilautomatik, native Modusdiagnose, Material-Dashboard und manuelle Update-Prüfung.
- Eigenständige Swift-Core-Module, ausführbare Foundation-Tests und automatische GitHub-Checks.
- Transparenter HDR-Status; keine vorgetäuschte HDR-Verifizierung oder vollständige Ablösung des machidpi-Spiegelungs-Kerns.

## 0.0.4-beta
- Schnellprofile in der Menüleiste.

## 0.0.3
- Lokal gespeicherte Displayprofile.

## 0.0.2-beta
- Konservative 120-Hz-Umschaltung mit Messung und Rückstellung.
