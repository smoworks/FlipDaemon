# FlipDaemon

**Automatic tablet mode for the Lenovo Yoga 500-14IBD on Linux**

[Deutsch](README.de.md) · [Download the beta](https://github.com/smoworks/FlipDaemon/releases/tag/v0.1.0-beta.1) · [Test results](TESTING.md) · [MIT license](LICENSE)

When we folded our Yoga into a tablet, touching the back still moved the pointer. The accelerometer tracked every turn, yet the display stayed in landscape. Linux was missing the signal that the keyboard had folded behind the screen.

FlipDaemon supplies that signal through a virtual `SW_TABLET_MODE` switch. On our test device, GNOME rotated the display and showed the on-screen keyboard when we tapped a text field. The touchpad stopped responding to accidental touches and worked again when we unfolded the laptop.

> **v0.1.0-beta.1** was tested on one Lenovo Yoga 500-14IBD, machine type **80N4**, with Ubuntu 26.04, GNOME 50 on Wayland and Secure Boot enabled. Other firmware versions and other models remain unverified. This is an independent project.

## Before you install

- Check whether Linux already switches modes correctly. If it does, you can skip FlipDaemon.
- This beta needs x86-64, systemd, a working touchscreen and orientation sensor for the full experience, plus kernel support for `ec_sys`, debugfs and `uinput`.
- Start in laptop mode with an external USB keyboard available. An incorrect mode can temporarily disable internal input. Avoid running other tablet-mode workarounds at the same time.
- Leave Secure Boot and kernel protections in place. If a hardware or access check fails, stop and investigate.

## Install on Ubuntu

Download **FlipDaemon-0.1.0-beta1-amd64.deb** and **SHA256SUMS** from the [pre-release](https://github.com/smoworks/FlipDaemon/releases/tag/v0.1.0-beta.1). Open a terminal in the folder containing both. The checksum detects changes to the package. Only install a copy from a trusted source.

```sh
sha256sum -c SHA256SUMS &&
sudo apt install ./FlipDaemon-0.1.0-beta1-amd64.deb
```

APT installs the required tools, including `acpica-tools`. Installing the package leaves the new service disabled. Run the following in a terminal.

```sh
flipdaemon detect
flipdaemon status
sudo flipdaemon test
```

## Two guided folds

The prompts in this beta are in German. Open a text editor with an empty document, then type **ja** in the terminal to begin. The test pauses the earlier `l2-yoga-tablet.service` if it is running and schedules a recovery timer.

1. **Sensor check, 35 seconds.** Wait for “Jetzt ganz zum Tablet umklappen”, fold fully and hold. When asked to return, unfold and hold. Allow two seconds per position. Rotation is not expected yet.
2. **Desktop check, 90 seconds.** Wait for “FlipDaemon aktiv”. Fold again, turn the screen upright, try the touchpad and tap a text field. Unfold and wait five seconds. Check that the keyboard and touchpad work again.

The trial ends automatically. If the previous service was running, the test attempts to restart it. Use `flipdaemon status` to confirm. The test checks the switch events. You must assess rotation and input yourself.

## Enable at startup

If all checks passed, run these commands **before rebooting**. The test approval expires on reboot.

```sh
sudo flipdaemon activate
flipdaemon status
```

Look for `flipdaemon.service active enabled`. Activation saves the previous service state. Test a normal restart, a restart in tablet mode and a suspend/resume cycle. For diagnostics use `journalctl -b -u flipdaemon.service -n 15 --no-pager`.

## Recovery and removal

Unfold the screen fully. If necessary use a USB keyboard. To return to the saved setup on unchanged hardware, run these commands while FlipDaemon is still installed.

```sh
sudo flipdaemon rollback
flipdaemon status
```

After checking the result, remove the package with `sudo apt purge flipdaemon` if desired. Direct removal does not restart an older service. For a single recovery boot, append `systemd.mask=flipdaemon.service` to the kernel command line in GRUB.

**Firmware changes.** Before updating firmware, run `sudo flipdaemon reset` and confirm. This disables the beta and forgets the saved service state without restarting the earlier driver. A changed ACPI fingerprint can also block startup after a reboot. Review the change and repeat the guided test before activating again.

## How it works

The Lenovo backend checks the model and ACPI layout and reads the validated `TRMD` byte twice per second. Two consecutive samples must agree on laptop or tablet mode. The service uses [uinput](https://docs.kernel.org/input/uinput.html) to report changes. [libinput](https://wayland.freedesktop.org/libinput/doc/latest/switches.html) and the desktop handle the response. The worker drops root privileges after opening the required devices. It never writes to the controller or records keystrokes.

## Build from source

On a Debian or Ubuntu development system with Python 3.10+, dpkg and systemd tools, run `sh build.sh` from the repository root. This runs the offline tests, validates the units and writes the package to `dist/`. The files under `packaging/docs/` preserve the manuals embedded in the tested binary. Use the root documentation for current instructions and test results.

If you encounter a problem, [open an issue](https://github.com/smoworks/FlipDaemon/issues) with the model, firmware version, kernel, desktop and failing step. Omit serial numbers, usernames, hostnames, raw firmware tables and local verification files.
