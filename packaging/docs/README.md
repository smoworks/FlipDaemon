# FlipDaemon

**Linux tablet mode for the Lenovo Yoga 500-14IBD (80N4)** · [Deutsche Anleitung](README.de.md)

Version 0.1.0-beta.1 is an experimental local build. The original prototype worked on one 80N4 with Ubuntu 26.04, GNOME 50, Wayland and Secure Boot. This revision has automated tests and still needs a hardware trial. No affiliation with Lenovo or Ubuntu.

When folding the laptop leaves the touchpad live and the accelerometer works, Linux may be missing a tablet-mode switch. FlipDaemon provides that signal. A native switch takes precedence. The service never requests EC write access and never reads keyboard input.

## Build and try

Use a trusted copy on Ubuntu x86-64 with Python 3.10+, dpkg and systemd. To build from source run the first two commands. If you already have the package, open a terminal in its directory and start with the apt command.

    sh build.sh
    cd dist
    sudo apt install ./FlipDaemon-0.1.0-beta1-amd64.deb
    flipdaemon detect
    flipdaemon status
    sudo flipdaemon test

The CLI prompts are in German. Installation leaves services alone. Start in laptop mode with an external keyboard available. A wrong switch state can suspend built-in input. Answer ja to begin. If the previous l2-yoga-tablet.service is running, the test pauses it with a four-minute recovery timer. No hostname change is required.

1. Follow the prompts to fold fully and unfold within 35 seconds. The first cycle checks the raw posture without a virtual input device.
2. Wait for the trial service. Repeat the fold and return within 90 seconds. Check rotation, touchpad suspension, touch input in a text field and normal typing after unfolding. Hold the final position for five seconds.
3. Verify that the previous service resumed if it was running. If needed, stop flipdaemon-test.service and start your original service manually. Do not activate if any part failed.

## Switch and roll back

If the manual checks passed, run the following before rebooting.

    sudo flipdaemon activate
    flipdaemon status

Activation saves the previous state and tries to undo a failed change. Check startup in both positions and resume on real hardware. To return to the previous setup run the following before removing the package.

    sudo flipdaemon rollback
    flipdaemon status

Direct removal does not restart a previous service. For a one-time recovery boot append systemd.mask=flipdaemon.service to the Linux kernel command line in GRUB. Before firmware updates run sudo flipdaemon reset and confirm to disable the beta and forget prior approvals without enabling a previous driver. Repeat the test after the update. A changed ACPI fingerprint can also block startup after an ordinary reboot. Never override hardware checks or disable Secure Boot to make a test pass.

## Design

- src/model.py loads the single trusted hardware profile from src/profiles and reports tablet switch capabilities. The profile is part of the package.
- src/acpi.py checks ACPI paths and fingerprints the profile and DSDT/SSDT bytes. It runs iasl and the layout parser with reduced privileges. Its parser deliberately accepts only a subset of ASL.
- src/lenovo.py guards EC access. The validated TRMD byte is read-only. State 1 means laptop and 2, 3 or 4 mean tablet. A new platform needs its own validated input source and hardware tests.
- src/daemon.py samples every 500 ms. Two consistent readings trigger a virtual SW_TABLET_MODE event via uinput. The worker drops root after opening the required devices. On errors it attempts to restore laptop mode before closing the switch.
- src/cli.py handles calibration, time limits, service migration and rollback. Trial authorization is stored in /run/flipdaemon until reboot. Persistent approval and recovery state live in /var/lib/flipdaemon. The service uses no network connections. Do not share these local files or raw firmware tables.

Run sh build.sh for the offline tests and unit validation. The tests simulate input and transitions. They cannot confirm hardware behavior. See [the hardware checklist](TESTING.md). MIT license.
