#!/usr/bin/python3
# SPDX-License-Identifier: MIT
"""FlipDaemon switch service and guided probe."""
import fcntl
import os
from pathlib import Path
import re
import signal
import socket
import struct
import subprocess
import sys
import time

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from model import ConfigurationError, PROFILE, TRIAL, VERIFIED, read_text, require
from acpi import fingerprint, TABLES
import lenovo as backend

UINPUT = '/dev/uinput'
NAME = 'FlipDaemon Tablet Switch'
EV = struct.Struct('@llHHi')
SAMPLE_INTERVAL = PROFILE['interval_ms'] / 1000
EXIT_CONFIG = 78
NOTIFY = os.getenv('NOTIFY_SOCKET', '')
STOPPING = False


def notify(message):
    if not NOTIFY:
        return
    address = ('\0' + NOTIFY[1:]) if NOTIFY.startswith('@') else NOTIFY
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sock:
        sock.settimeout(1)
        sock.sendto(message.encode('utf-8'), address)


def status(text):
    print(text, flush=True)
    notify('STATUS=' + text)


def stop(*unused):
    global STOPPING
    STOPPING = True


def verify_firmware(expected):
    if not re.fullmatch('[a-f0-9]{64}', expected) or fingerprint(TABLES) != expected:
        raise ConfigurationError('Firmware oder Geräteprofil geändert. Vor erneuter Nutzung prüfen.')


def create_switch():
    backend.load_module('uinput')
    for _ in range(25):
        if os.path.exists(UINPUT):
            break
        time.sleep(0.08)
    fd = os.open(UINPUT, os.O_WRONLY | os.O_NONBLOCK | os.O_CLOEXEC)
    try:
        # Constants checked against x86-64 <linux/uinput.h> and the reference demo.
        fcntl.ioctl(fd, 0x40045564, 5)  # UI_SET_EVBIT EV_SW
        fcntl.ioctl(fd, 0x4004556d, 1)  # UI_SET_SWBIT SW_TABLET_MODE
        setup = struct.pack('@HHHH80sI', 0x19, 0, 0, 1, NAME.encode('ascii'), 0)
        fcntl.ioctl(fd, 0x405c5503, setup)  # UI_DEV_SETUP
        fcntl.ioctl(fd, 0x5501)            # UI_DEV_CREATE
        return fd
    except BaseException:
        os.close(fd)
        raise


def emit(fd, on):
    for event in ((5, 1, int(on)), (0, 0, 0)):
        if os.write(fd, EV.pack(0, 0, *event)) != EV.size:
            raise OSError('Unvollständige Schalter-Meldung.')


def drop_privileges():
    # The Ubuntu nobody/nogroup IDs. Keep only the two pre-opened devices.
    os.setgroups([])
    os.setresgid(65534, 65534, 65534)
    os.setresuid(65534, 65534, 65534)
    if os.geteuid() != 65534 or os.getegid() != 65534:
        raise ConfigurationError('Rechte konnten nicht abgegeben werden.')


class Mode:
    def __init__(self):
        self.current = None
        self.pending = None
        self.count = 0

    def change(self, value):
        # Debounce the target state, not the position. 3 -> 4 -> 2 keeps
        # tablet mode active without intermediate laptop events.
        candidate = backend.tablet(value)
        if candidate != self.pending:
            self.pending = candidate
            self.count = 0
        self.count = min(2, self.count + 1)
        if self.count >= 2 and candidate != self.current:
            self.current = candidate
            return candidate
        return None


def loop(ec, ui):
    mode = Mode()
    ready = False
    last_ping = time.monotonic()
    # Allow device discovery by udev and libinput. Sample the live state
    # after this delay, including when started with the display folded back.
    time.sleep(1.3)
    while not STOPPING:
        value = backend.read_mode(ec)
        new = mode.change(value)
        if new is not None:
            emit(ui, new)
            status(('Tablet' if new else 'Laptop') + f' aktiv (TRMD {value})')
            if not ready:
                notify('READY=1')
                ready = True
        now = time.monotonic()
        if ready and now - last_ping >= 4:
            notify('WATCHDOG=1')
            last_ping = now
        time.sleep(SAMPLE_INTERVAL)


def release(ui):
    # Even on a sensor error, try reporting laptop before device removal.
    try:
        emit(ui, False)
        time.sleep(0.35)
    finally:
        try:
            fcntl.ioctl(ui, 0x5502)  # UI_DEV_DESTROY
        finally:
            os.close(ui)


def run(mode='service'):
    require(mode in ('service', 'probe', 'trial'), 'Unbekannter Modus.')
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, stop)
    marker = VERIFIED if mode == 'service' else TRIAL
    require(marker.is_file(), 'Freigabe fehlt. Bitte zuerst flipdaemon test ausführen.')
    backend.device_guard()
    verify_firmware(read_text(marker))
    ec = backend.readonly_ec()
    try:
        if mode == 'probe':
            drop_privileges()
            backend.verify_probe(lambda: backend.read_mode(ec), time.sleep, lambda: STOPPING)
            return
        if mode == 'trial':
            require(not backend.tablet(backend.read_mode(ec)), 'In Laptopstellung starten.')
        ui = create_switch()
        try:
            drop_privileges()
            loop(ec, ui)
        finally:
            release(ui)
    finally:
        os.close(ec)


if __name__ == '__main__':
    try:
        require(len(sys.argv) == 2, 'Als systemd-Dienst starten.')
        run(sys.argv[1])
    except ConfigurationError as e:
        print(e, file=sys.stderr)
        sys.exit(EXIT_CONFIG)
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        sys.exit(f'FlipDaemon gestoppt. {e}')
