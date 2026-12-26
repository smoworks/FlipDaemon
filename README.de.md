# FlipDaemon

**Automatischer Tabletmodus für das Lenovo Yoga 500-14IBD unter Linux**

[English](README.md) · [Beta herunterladen](https://github.com/smoworks/FlipDaemon/releases/tag/v0.1.0-beta.1) · [Testergebnisse](TESTING.md) · [MIT-Lizenz](LICENSE)

Auf unserem Yoga bewegte jede Berührung des Touchpads an der Rückseite den Mauszeiger. Der Lagesensor erkannte jede Drehung, der Bildschirm blieb aber im Querformat. Linux fehlte die Meldung, dass wir die Tastatur nach hinten geklappt hatten.

FlipDaemon meldet die Stellung über einen virtuellen Schalter. Auf unserem Gerät dreht GNOME jetzt das Bild und öffnet beim Antippen eines Textfelds die Bildschirmtastatur. Das Touchpad pausiert, bis wir das Gerät wieder aufklappen.

> **v0.1.0-beta.1** wurde auf einem Lenovo Yoga 500-14IBD, Typ **80N4**, mit Ubuntu 26.04, GNOME 50 unter Wayland und aktiviertem Secure Boot getestet. Andere Modelle und Firmwarevarianten sind ungeprüft. FlipDaemon ist ein unabhängiges Projekt.

## Voraussetzungen

- Wenn Linux bereits zuverlässig zwischen Laptop und Tablet umschaltet, brauchst du FlipDaemon nicht.
- Die Beta benötigt x86-64, systemd und die Kernel-Funktionen `ec_sys`, debugfs und `uinput`. Für Drehung und Touchbedienung müssen Lagesensor und Touchscreen funktionieren.
- Starte im Laptopmodus und halte eine USB-Tastatur bereit. Eine fehlerhafte Erkennung kann die integrierte Tastatur und das Touchpad vorübergehend sperren. Beende andere Testprogramme für den Tabletmodus.
- Lass Secure Boot und die Schutzmechanismen des Kernels aktiviert. Bei einer fehlgeschlagenen Hardwareprüfung zuerst die Ursache klären.

## Installation unter Ubuntu

Lade **FlipDaemon-0.1.0-beta1-amd64.deb** und **SHA256SUMS** aus der [Vorabversion](https://github.com/smoworks/FlipDaemon/releases/tag/v0.1.0-beta.1) in denselben Ordner. Öffne dort ein Terminal. Die Prüfsumme erkennt Änderungen am Paket. Installiere nur Dateien aus einer vertrauenswürdigen Quelle.

```sh
sha256sum -c SHA256SUMS &&
sudo apt install ./FlipDaemon-0.1.0-beta1-amd64.deb
```

APT installiert die benötigten Werkzeuge einschließlich `acpica-tools`. Der neue Dienst bleibt zunächst ausgeschaltet.

```sh
flipdaemon detect
flipdaemon status
sudo flipdaemon test
```

## Zwei Klappvorgänge

Öffne einen Texteditor mit einem leeren Dokument und bestätige im Terminal mit **ja**. Läuft der Vorgänger `l2-yoga-tablet.service`, pausiert ihn der Test. Ein separater Timer fordert nach vier Minuten seinen Start an, falls das Terminal ausfällt.

1. **Sensor prüfen, 35 Sekunden.** Warte auf die Aufforderung. Klappe ganz zum Tablet und anschließend wieder zum Laptop. Halte jede Stellung mindestens zwei Sekunden. In diesem Schritt ist die Drehung noch aus.
2. **Bedienung prüfen, 90 Sekunden.** Warte auf „FlipDaemon aktiv“. Klappe erneut um, drehe das Gerät aufrecht, teste das Touchpad und tippe auf ein Textfeld. Klappe wieder auf und warte fünf Sekunden. Probiere Tastatur und Touchpad aus.

Der Test endet automatisch und versucht, den zuvor laufenden Dienst wieder zu starten. Prüfe das mit `flipdaemon status`. Das Programm erkennt die Umschaltung. Ob Drehung, Touchpad und Bildschirmtastatur wie gewünscht reagieren, beurteilst du selbst.

## Dauerhaft aktivieren

Führe die folgenden Befehle nach erfolgreichem Test **vor dem nächsten Neustart** aus. Beim Neustart verfällt die Testfreigabe.

```sh
sudo flipdaemon activate
flipdaemon status
```

Erwartet wird `flipdaemon.service active enabled`. FlipDaemon speichert den Zustand des Vorgängers. Teste danach den Neustart in beiden Stellungen sowie den Wechsel in den Standby und zurück. Die letzten Meldungen zeigt `journalctl -b -u flipdaemon.service -n 15 --no-pager`.

## Rückkehr und Deinstallation

Klappe das Gerät vollständig auf. Verwende bei Bedarf eine USB-Tastatur. Bei unveränderter Firmware kannst du den gespeicherten Zustand vor dem Entfernen des Pakets wiederherstellen.

```sh
sudo flipdaemon rollback
flipdaemon status
```

Prüfe das Ergebnis. Danach kannst du das Paket bei Bedarf mit `sudo apt purge flipdaemon` entfernen. Das Entfernen allein reaktiviert keinen Vorgänger. Für einen einzelnen Start ohne den Dienst kannst du im GRUB-Menü `systemd.mask=flipdaemon.service` an die Linux-Startzeile anhängen.

**Bei Firmwareänderungen** vor dem Update `sudo flipdaemon reset` ausführen und bestätigen. Das deaktiviert die Beta und löscht die gespeicherte Freigabe und den Zustand des Vorgängers. Der alte Dienst bleibt aus. Auch veränderte ACPI-Tabellen nach einem Neustart können den Start verhindern. Die Änderung prüfen und den vollständigen Test vor der Aktivierung wiederholen.

## Technik und Quellcode

Nach Prüfung von Modell und Firmware liest FlipDaemon zweimal pro Sekunde das Feld `TRMD`. Zwei aufeinanderfolgende Messungen müssen denselben Modus ergeben. Über `uinput` meldet der Dienst den Zustand an Linux. Er gibt nach dem Öffnen der Geräte seine Root-Rechte ab, schreibt keine Daten in den Controller und zeichnet keine Tastatureingaben auf.

Auf einem Debian- oder Ubuntu-Entwicklungssystem mit Python ab 3.10, dpkg und systemd-Werkzeugen startet `sh build.sh` im Projektordner die Tests und legt das Paket unter `dist/` ab. Die Dateien unter `packaging/docs/` erhalten die im getesteten Paket mitgelieferten Anleitungen. Den aktuellen Stand beschreiben die Dokumente im Hauptverzeichnis.

Bei Problemen bitte Modell, BIOS-Version, Kernel, Desktop und betroffenen Schritt in einem [Issue](https://github.com/smoworks/FlipDaemon/issues) angeben. Seriennummern, persönliche Daten, Rechnernamen, lokale Prüfdateien und vollständige Firmwaretabellen bitte weglassen.
