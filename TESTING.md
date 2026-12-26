# FlipDaemon v0.1.0-beta.1 · Test report

## Reference hardware

One Lenovo Yoga 500-14IBD (80N4, x86-64) running Ubuntu 26.04, GNOME 50 on Wayland, with Secure Boot enabled. Results below describe this device. An identical model number alone cannot confirm a matching firmware layout.

## Hardware observations

| Scenario | Result |
| --- | --- |
| Local installation | APT installed FlipDaemon and acpica-tools. The original service stayed active. |
| Detection | Model matched. The ACPI check found the expected TRMD layout. |
| Guided fold | The read-only probe observed 1 → 3 → 4 → 2 → 3 → 1. |
| Temporary service | The trial reported tablet and laptop mode. The original service resumed afterward. |
| Desktop interaction | Rotation, touchpad suspension, on-screen keyboard on touch and normal input after unfolding were confirmed. |
| Activation | FlipDaemon started and was enabled. The predecessor was inactive and disabled. |
| Restart in laptop mode | The first reading was 1. A fold and return produced tablet and laptop events. |
| After a suspend request | A further fold and return produced tablet and laptop events under the same process ID. Sleep depth was not measured. |
| Restart while folded | The first reading was 2. Sign-in worked in tablet mode. Unfolding reported 1. |

States 2, 3 and 4 all map to tablet mode on this profile. The service logs a change of mode, so a transition between these values may not produce a separate line.

## Automated checks

Run `sh build.sh` from the repository root. The release build passed all 41 offline tests and systemd unit verification.

| Suite | Tests | Examples |
| --- | ---: | --- |
| tests/test_layout.py | 6 | Firmware parsing, incompatible layouts, privilege separation |
| tests/test_switch.py | 18 | Sensor traces, switch events, read errors, startup modes, watchdog |
| tests/test_cli.py | 17 | Trial interruption, previous service handling, activation failure and rollback |

The explicit rollback and reset commands, failure recovery paths and installation without a previous service were tested in simulation. The hardware trial exercised automatic restoration of the previous service. There is no long-term reliability claim.

The binary rebuilt with dpkg-deb 1.22.22 matched the tested package byte for byte. The expected digest is in [SHA256SUMS](SHA256SUMS). To compare a local build, run `(cd dist && sha256sum -c ../SHA256SUMS)`. Different build tools may produce different archive bytes.

## Weitere Tests melden

Gib für weitere Geräte Modell, BIOS-Version, Kernel, Desktop und das Ergebnis jedes Schritts an. Besonders hilfreich sind der erste Zustand nach dem Start, die Reaktion nach dem Aufwachen und die Rückkehr zur normalen Eingabe. Bitte entferne personenbezogene Angaben und veröffentliche keine Firmwaretabellen oder lokalen Prüfsummen deiner Geräte.
