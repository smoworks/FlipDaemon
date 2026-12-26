# FlipDaemon für Linux

**0.1.0-beta.1 · Lokaler Teststand für Lenovo Yoga 500-14IBD (80N4) unter Ubuntu auf x86-64**

Die Automatik meldet Linux über einen virtuellen Schalter, ob die Tastatur zurückgeklappt ist. Das hilft bei Geräten, deren Lagesensor funktioniert, während der Tablet-Schalter fehlt. Auf dem Referenzgerät hat der Vorläufer unter Ubuntu 26.04 mit GNOME 50, Wayland und aktiviertem Secure Boot funktioniert. Diese Beta muss noch auf echter Hardware geprüft werden.

## Installation

Starte im Laptopmodus und halte eine USB-Tastatur bereit. Bei einer falschen Erkennung können interne Tastatur und Touchpad vorübergehend ausfallen. Beende ältere Demos. Falls ein anderer Treiber das Umschalten bereits übernimmt, brauchst du FlipDaemon nicht.

Öffne im Ordner der heruntergeladenen DEB-Datei ein Terminal. Installiere nur eine vertrauenswürdige Kopie. APT installiert auch acpica-tools für die Prüfung. Das Paket startet beim Installieren keinen Dienst. Der bisherige Dienst l2-yoga-tablet.service bleibt installiert und aktiv, sofern er zuvor lief.

    sudo apt install ./FlipDaemon-0.1.0-beta1-amd64.deb
    flipdaemon detect
    flipdaemon status

Auf dem bisherigen Rechner kann detect bereits einen Tablet-Schalter anzeigen. Das ist bei laufender alter Version richtig. detect gleicht das Modell ab und prüft noch keine Firmware.

## Geführter Test

    sudo flipdaemon test

Öffne vorher einen Texteditor mit einem leeren Dokument. Bestätige im Terminal mit ja. Die Prüfung läuft lokal. Während des Tests bitte wach bleiben lassen und weder den Deckel schließen noch das Gerät abschalten.

1. FlipDaemon prüft die Firmware und pausiert gegebenenfalls den bisherigen Dienst. Ein separater Timer fordert nach vier Minuten dessen Start an, falls das Terminal ausfällt.
2. **Erster Klappvorgang** – zunächst warten. Dann auf Aufforderung ganz zum Tablet und wieder zurück zum Laptop klappen. Jede Stellung mindestens zwei Sekunden halten. Der Test hat 35 Sekunden Zeit. Die automatische Drehung ist in diesem Schritt noch aus.
3. **Zweiter Klappvorgang** – auf die Meldung „FlipDaemon aktiv“ warten. Innerhalb von 90 Sekunden ganz umklappen, aufrecht drehen, Touchpad prüfen und mit dem Finger in das Textfeld tippen. Wieder aufklappen und fünf Sekunden in Laptopstellung bleiben.
4. Der Testdienst endet. Wenn der Vorgänger zuvor lief, wird er erneut gestartet. Kontrolliere die Ausgabe und prüfe mit flipdaemon status, welcher Dienst läuft. Die Software kann den Schaltvorgang erkennen. Drehung, Touchpad und Bildschirmtastatur musst du selbst beurteilen.

Bei Abbruch oder einer Fehlermeldung nicht aktivieren. Wenn der ursprüngliche Dienst auf dem bisherigen Gerät ausnahmsweise nicht zurückkehrt, ganz aufklappen und bei Bedarf per USB-Tastatur ausführen.

    sudo systemctl stop flipdaemon-test.service
    sudo systemctl start l2-yoga-tablet.service

## Dauerhaft wechseln

Nur bei bestandenem Test und funktionierender Bedienung im selben Systemstart ausführen. Die Freigabe aus dem Test verfällt beim Neustart.

    sudo flipdaemon activate
    flipdaemon status

Der neue Dienst muss active und enabled melden. Der alte Dienst bleibt installiert, sein Autostart wird deaktiviert. Bei einem Fehler versucht FlipDaemon, den vorherigen Zustand wiederherzustellen. Nach dem nächsten regulären Neustart erneut prüfen. Weitere Praxistests sind Start im Tabletmodus, Aufwachen aus Bereitschaft und die Bedienung mit einem zweiten Benutzerkonto.

    journalctl -b -u flipdaemon.service -n 15 --no-pager
    journalctl -b -u flipdaemon-test.service -n 15 --no-pager

Drehung und Bildschirmtastatur hängen von GNOME und der verwendeten Anwendung ab. Die Rotationssperre muss aus sein. Schalte die dauerhaft erzwungene Bildschirmtastatur in den Bedienungshilfen aus, wenn sie im Laptopmodus stört. FlipDaemon verändert keine Einstellungen des Benutzers.

## Zum früheren Stand zurückkehren

    sudo flipdaemon rollback
    flipdaemon status

Die Umkehrung benötigt dieselbe geprüfte Firmware und das weiterhin installierte Vorgängerpaket, sofern zuvor eines aktiv war. Auf einem neuen System stoppt rollback die aktivierte Beta und entfernt ihren Autostart. Zur vollständigen Entfernung erst die Rückkehr prüfen, dann bei Bedarf sudo apt purge flipdaemon ausführen. Ein direktes Entfernen allein reaktiviert den Vorgänger nicht.

Bei blockierten Eingabegeräten das Gerät aufklappen. Eine externe Tastatur kann die Bedienung wieder ermöglichen. Für einen einzelnen Start im GRUB-Menü systemd.mask=flipdaemon.service an die Linux-Startzeile anhängen.

## Änderungen an der Firmware

Die Freigabe berücksichtigt das Geräteprofil und die ACPI-Tabellen DSDT und SSDT. Schon veränderte Tabellen nach einem Neustart können eine erneute Prüfung erfordern. Niemals den alten Dienst nach einer BIOS-Änderung ungeprüft starten. Vor einem BIOS-Update bei aktivierter Beta die Automatik gezielt zurücksetzen.

    sudo flipdaemon reset

Das löscht nach Bestätigung die Freigabe und den gespeicherten Zustand des Vorgängers, ohne diesen zu starten. Danach die Tests wiederholen. Bei einer nicht mehr passenden Belegung, deaktiviertem debugfs oder gesperrtem Zugriff auf ec_sys abbrechen. Keine Schutzmechanismen oder Secure Boot abschalten.

## Entwicklung

Im ausgepackten Quellcode mit sh build.sh bauen. Das Paket wird in dist/ abgelegt. Dieses Archiv enthält keine Firmwareauszüge, persönlichen Protokolle oder Freigabedateien. Das einzige freigegebene Profil verwendet EC0.TRMD bei Offset 0xC4, Breite 8 Bit. Eine weitere Modellnummer allein genügt nicht für die Unterstützung eines anderen Geräts.
