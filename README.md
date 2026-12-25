# FlipDaemon

**Automatic tablet mode for the Lenovo Yoga 500-14IBD on Linux** · [Deutsch](#deutsch)

When we folded our Yoga into a tablet, touching the back still moved the pointer. The display stayed in landscape even though the accelerometer tracked every turn. Linux never told GNOME that the laptop had become a tablet.

FlipDaemon supplies that missing signal.

> **Project preview** · A local prototype works on one Lenovo Yoga 500-14IBD (80N4). This repository currently contains documentation only. Source code and installation packages are not available yet.

## What worked on the test device

| Action | Observed behavior |
| --- | --- |
| Fold the screen back | The touchpad stops responding to accidental touches. |
| Turn the tablet upright | GNOME rotates the display between landscape and portrait. |
| Tap a text field | The on-screen keyboard appears. |
| Return to laptop mode | The built-in keyboard and touchpad work again. |

We tested the prototype on Ubuntu 26.04 with GNOME 50 on Wayland, kernel `7.0.0-56-generic` and Secure Boot enabled. The installed service reported both mode changes after a restart.

## How it works

The accelerometer reports which way the screen is facing. A separate switch tells Linux whether the keyboard is folded behind it. On our device, the firmware exposed that information through the embedded controller, but Linux had no tablet-mode switch.

FlipDaemon reads the controller’s `TRMD` field twice a second. Once two consecutive readings agree on the mode, it reports the change through a virtual [Linux input device](https://docs.kernel.org/input/uinput.html) using `SW_TABLET_MODE`. [libinput](https://wayland.freedesktop.org/libinput/doc/latest/switches.html) and the desktop handle the response. The daemon does not write to the controller or record keystrokes.

## What still needs testing

The version intended for distribution adds firmware checks and a guided fold test. It has passed 18 simulated tests. The next step is to verify that version on hardware, including startup with the screen folded and recovery after suspend.

The controller layout can vary with the firmware. A matching model number alone cannot establish compatibility. If Linux already detects tablet mode on your device, you do not need FlipDaemon.

---

## Deutsch

**Automatischer Tabletmodus für das Lenovo Yoga 500-14IBD unter Linux**

Auf unserem Yoga erkannte der Bewegungssensor jede Drehung. Trotzdem blieb das Bild im Querformat, das Touchpad reagierte auf Berührungen an der Rückseite und beim Antippen eines Textfelds fehlte die Bildschirmtastatur.

GNOME fehlte die Meldung, dass wir die Tastatur nach hinten geklappt hatten. FlipDaemon liest die Stellung aus dem eingebetteten Controller und meldet sie Linux über einen virtuellen Schalter.

**Im Praxistest** drehte sich der Bildschirm, das Touchpad pausierte und die Bildschirmtastatur erschien beim Antippen eines Textfelds. Nach dem Aufklappen ließen sich Tastatur und Touchpad wieder normal bedienen. Auch nach einem Neustart erkannte der installierte Dienst den Wechsel in beide Richtungen.

**Stand der Entwicklung** · Der lokale Prototyp wurde auf einem Lenovo Yoga 500-14IBD (80N4) unter Ubuntu 26.04 mit GNOME 50, Wayland und aktiviertem Secure Boot getestet. Für die Fassung mit zusätzlicher Firmwareprüfung und geführtem Klapptest steht der Praxistest noch aus. Andere Modelle und Firmwarevarianten sind bisher ungeprüft.

Dieses Repository enthält vorerst nur die Dokumentation. Quellcode und Installationspakete folgen nach weiteren Tests.
