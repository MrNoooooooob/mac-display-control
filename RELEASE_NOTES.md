# Mac Display Control v1.1.0-beta – Direct HDR Control (experimental)

© 2026 MrNoooooooob

## Neue Funktionen
- **HDR direkt aktivieren/deaktivieren**: Ein Button in der App und ein Menüleisten-Eintrag versuchen den nativen macOS-HDR-Schalter umzulegen.
- **Automatische HDR-Erkennung**: Native HDR-Schalterstatus-Abfrage über einen mitgelieferten MonitorPanel-Hilfsprozess.
- **Bestätigte Rückmeldung**: Der Zustand wird nach dem Schalten erneut ausgelesen; ein fehlgeschlagener Wechsel wird als Fehler gemeldet.
- **HDR-Automatik auf Wunsch**: Pro Monitor ausdrücklich einschaltbar; HDR nach Appstart oder Aufwachen aktivieren. Voreinstellung AUS.
- **Sicherheitsregeln**: Keine Änderungen von Bildrate, Auflösung, SIP oder Systemberechtigungen; keine HDR-Umschaltung während virtueller HiDPI-Spiegelung, fremder Spiegelung oder laufender Bildratenwechsel.
- **Diagnose**: HiDPI und HDR-Schalterstatus werden getrennt angezeigt.

## Bekannte Einschränkungen
- Nutzt die **private, undokumentierte** macOS MonitorPanel.framework. Apple kann diese in späteren macOS-Versionen ändern. Keine Garantie für App-Store-Zulassung.
- HDR ist nur verfügbar, wenn macOS im **aktuellen nativen Anzeigemodus** HDR anbietet. Die App wechselt weder Bildrate noch Auflösung, um HDR zu erzwingen.
- **Während virtueller machidpi-HiDPI-Spiegelung ist direkte HDR-Umschaltung gesperrt.** HDR-Ausgabe über den virtuellen Renderpfad ist nicht verifiziert.
- Ein eingeschalteter HDR-Schalter bestätigt **nicht** das physische HDR-Signal am HDMI-Ausgang.
- Beta-Quellcode. Erst nach erfolgreichem macOS-CI-Build und Tests mit echtem HDR-Monitor als installierbare Beta empfehlen.

## Lizenz
Eigene HDR-Implementierung, Benutzeroberfläche und Module: © 2026 MrNoooooooob, MIT. Der verwendete virtuelle HiDPI-Kern stammt von ac50 (machidpi, MIT), Originalhinweise bleiben erhalten.
