#!/usr/bin/python3
# SPDX-License-Identifier: MIT
"""Command-line setup. Installing the package never starts or switches services."""
import argparse
import contextlib
import fcntl
import json
import os
from pathlib import Path
import secrets
import signal
import subprocess as sp
import sys
import tempfile
import time

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import acpi
import model
from model import (OLD, MAIN, TEST, TRIAL, VERIFIED, PASSED, RUN, STATE, VERSION,
                   ROOT, require, ConfigurationError, check_model)

CTL = '/usr/bin/systemctl'
HISTORY = STATE/'previous.json'
LAPTOP = 'Laptop aktiv (TRMD 1)'


def command(*args, quiet=False, timeout=40):
    return sp.run(args, text=True, timeout=timeout, check=True,
                  stdout=sp.PIPE if quiet else None)


def ctl(*args):
    command(CTL, *args)


def prop(unit, key):
    result = sp.run([CTL, 'show', '-p', key, '--value', unit], text=True,
                    stdout=sp.PIPE, timeout=10)
    value = result.stdout.strip()
    if key == 'LoadState' and value == 'not-found':
        return value
    result.check_returncode()
    return value


def active(unit):
    return prop(unit, 'ActiveState') == 'active'


def original():
    load = prop(OLD, 'LoadState')
    if load == 'not-found':
        return {'running': False, 'enabled': False}
    require(load == 'loaded', 'Unklarer Zustand des bisherigen Dienstes.')
    enabled = prop(OLD, 'UnitFileState')
    state = prop(OLD, 'ActiveState')
    require(enabled in ('enabled', 'disabled') and state in ('active', 'inactive'),
            'Status des bisherigen Dienstes prüfen.')
    if state == 'active':
        require(prop(OLD, 'StatusText') == LAPTOP, 'Erst zum Laptop zurückklappen und kurz warten.')
    return {'running': state == 'active', 'enabled': enabled == 'enabled'}


def write_state(dest, text):
    fd, tmp = tempfile.mkstemp(dir=dest.parent)
    try:
        with os.fdopen(fd, 'w', encoding='ascii') as f:
            f.write(text + '\n')
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, dest)
    finally:
        Path(tmp).unlink(missing_ok=True)


def interrupt(signum, frame):
    raise KeyboardInterrupt


@contextlib.contextmanager
def finish():
    signals = [signal.SIGINT, signal.SIGHUP, signal.SIGTERM]
    prev = {sig: signal.signal(sig, signal.SIG_IGN) for sig in signals}
    try:
        yield
    finally:
        for sig, old_handler in prev.items():
            signal.signal(sig, old_handler)


@contextlib.contextmanager
def paused(old):
    """Stop only a previously running predecessor and arm a separate recovery timer."""
    timer = 'flipdaemon-return-' + secrets.token_hex(5)
    if old['running']:
        command('/usr/bin/systemd-run', '--quiet', '--collect', '--unit='+timer,
                '--on-active=4min', '--timer-property=AccuracySec=1s', CTL, 'start', OLD)
        require(active(timer+'.timer'), 'Kein aktiver Rückfall-Timer.')
    try:
        if old['running']:
            ctl('stop', OLD)
            require(not active(OLD), 'Der bisherige Schalter ist noch aktiv.')
            time.sleep(1)
        yield
    finally:
        with finish():
            try:
                ctl('stop', TEST)
            finally:
                if old['running']:
                    ctl('start', OLD)
                    require(active(OLD), 'Rückkehr zur alten Version nicht bestätigt.')
                    print('Bisheriger Dienst wieder aktiv.', prop(OLD, 'StatusText'))
                    ctl('stop', timer+'.timer')


def watch():
    require(prop(TEST, 'StatusText') == LAPTOP, 'Test bitte im Laptopmodus beginnen.')
    print('2/2 · FlipDaemon aktiv. Noch einmal ganz zum Tablet klappen.')
    print('Drehen, Touchpad testen, Textfeld per Finger antippen und wieder aufklappen.')
    print('Du hast 90 Sekunden. Nach dem Aufklappen bitte 5 Sekunden warten.')
    start = time.monotonic()
    was_tablet = False
    last = LAPTOP
    returned = None
    while time.monotonic() - start < 90:
        require(active(TEST), 'Der Testdienst wurde unerwartet beendet.')
        info = prop(TEST, 'StatusText')
        if info != last:
            print(info)
            last = info
        if info.startswith('Tablet aktiv'):
            was_tablet, returned = True, None
        elif info == LAPTOP and was_tablet:
            if returned is None:
                returned = time.monotonic()
            if time.monotonic()-returned >= 5:
                return
        time.sleep(0.6)
    raise ConfigurationError('Wechsel hin und zurück nicht innerhalb von 90 Sekunden bestätigt.')


def idle():
    require(prop(MAIN, 'UnitFileState') == 'disabled' and
            prop(MAIN, 'ActiveState') in ('inactive', 'failed') and
            prop(TEST, 'ActiveState') in ('inactive', 'failed'),
            'FlipDaemon läuft bereits oder ist aktiviert. Zuerst Status prüfen.')
    require(not HISTORY.exists(), 'Frühere Umstellung vorhanden. Zuerst flipdaemon rollback prüfen.')


def test():
    check_model()
    idle()
    old = original()
    PASSED.unlink(missing_ok=True)
    print('FlipDaemon', VERSION, '· Test mit automatischer Rückkehr.')
    print('Laptopstellung beibehalten, Textfeld vorbereiten und USB-Tastatur bereithalten.')
    print('Im Tabletmodus können interne Tastatur und Touchpad pausieren.')
    if input('Test mit ja starten: ').strip().lower() != 'ja':
        print('Kein Dienst geändert.')
        return
    print('Prüfe Modell und ACPI-Tabellen …')
    stamp = acpi.inspect()
    require(original() == old, 'Ausgangszustand geändert.')
    try:
        write_state(TRIAL, stamp)
        with paused(old):
            print('1/2 · 35 Sekunden für den Klapptest. Die Drehung ist noch nicht aktiv.')
            command('/usr/bin/python3', '-ISBu', ROOT/'daemon.py', 'probe', timeout=55)
            ctl('start', TEST)
            watch()
    finally:
        TRIAL.unlink(missing_ok=True)
    require(acpi.fingerprint(acpi.TABLES) == stamp and original() == old,
            'Firmware oder Zustand des Ausgangsdienstes hat sich geändert.')
    write_state(PASSED, json.dumps({'stamp': stamp, 'old': old, 'version': VERSION}))
    print('Klapptest bestanden. Der Autostart ist unverändert.')
    print('Nur wenn auch Drehung, Touchpad und Bildschirmtastatur wie gewünscht funktionieren,')
    print('vor dem nächsten Neustart dauerhaft wechseln mit sudo flipdaemon activate')


def restore(previous):
    ctl('disable', '--now', MAIN)
    require(not active(MAIN), 'FlipDaemon konnte nicht angehalten werden.')
    old = previous['old']
    if old['running'] or old['enabled']:
        check_model()
        require(previous['stamp'] == acpi.fingerprint(acpi.TABLES),
                'Firmware oder Profil geändert. Frühere Version bleibt aus. Belegung erneut prüfen.')
        require(prop(OLD, 'LoadState') == 'loaded', 'Bisheriges Paket fehlt. Sicherung verwenden.')
        if old['enabled']:
            ctl('enable', OLD)
        if old['running']:
            ctl('start', OLD)
            require(active(OLD), 'Frühere Version konnte nicht gestartet werden.')
    for f in (VERIFIED, HISTORY, PASSED):
        f.unlink(missing_ok=True)
    print('FlipDaemon deaktiviert. Bisheriger Dienst wiederhergestellt.' if old['running']
          else 'FlipDaemon deaktiviert. Vorherigen Autostart wiederhergestellt.')


def activate():
    idle()
    check_model()
    require(PASSED.is_file(), 'Zuerst sudo flipdaemon test erfolgreich abschließen.')
    proof = json.loads(PASSED.read_text())
    require(proof['version'] == VERSION and proof['stamp'] == acpi.fingerprint(acpi.TABLES),
            'Prüfung nicht mehr gültig. Klapptest wiederholen.')
    old = original()
    require(proof['old'] == old, 'Dienstzustand geändert. Klapptest wiederholen.')
    write_state(HISTORY, json.dumps(proof))
    try:
        write_state(VERIFIED, proof['stamp'])
        if old['running']:
            ctl('stop', OLD)
            time.sleep(1)
        ctl('start', MAIN)
        require(active(MAIN) and prop(MAIN, 'StatusText') == LAPTOP, 'Start nicht bestätigt.')
        ctl('enable', MAIN)
        if old['enabled']:
            ctl('disable', OLD)
        require(prop(MAIN, 'UnitFileState') == 'enabled' and active(MAIN),
                'Autostart nicht bestätigt.')
        if old['enabled']:
            require(prop(OLD, 'UnitFileState') == 'disabled', 'Alter Autostart noch aktiv.')
        PASSED.unlink(missing_ok=True)
    except BaseException:
        print('Umstellung fehlgeschlagen. Stelle den vorherigen Zustand wieder her …')
        with finish():
            restore(proof)
        raise
    print('FlipDaemon aktiv. Autostart eingerichtet. Rückweg mit sudo flipdaemon rollback')


def rollback():
    if HISTORY.is_file():
        with finish():
            restore(json.loads(HISTORY.read_text()))
    else:
        require(not active(MAIN), 'Kein gesicherter Ausgangszustand. Dienststatus prüfen.')
        PASSED.unlink(missing_ok=True)
        print('Keine dauerhafte Umstellung vorhanden.')


def reset():
    require(not active(TEST), 'Bitte erst den Test beenden.')
    print('FlipDaemon wird deaktiviert. Lokale Prüfdaten und die Zuordnung zum alten Dienst werden gelöscht.')
    print('Die frühere Version wird nicht automatisch wieder aktiviert.')
    if input('Zurücksetzen mit ja bestätigen: ').strip().lower() != 'ja':
        print('Unverändert.')
        return
    with finish():
        ctl('disable', '--now', MAIN)
        require(not active(MAIN), 'Dienst konnte nicht gestoppt werden.')
        for f in (VERIFIED, HISTORY, PASSED, TRIAL):
            f.unlink(missing_ok=True)
    print('Zurückgesetzt. Erneute Prüfung mit sudo flipdaemon test möglich.')


def main():
    parser = argparse.ArgumentParser(prog='flipdaemon', description='Automatischer Linux-Tabletmodus')
    parser.add_argument('--version', action='version', version='FlipDaemon '+VERSION)
    parser.add_argument('action', choices=['detect','test','activate','status','rollback','reset'])
    action = parser.parse_args().action
    if action == 'detect':
        return 0 if model.detect() else 2
    if action == 'status':
        print('FlipDaemon', VERSION)
        for unit in (MAIN, TEST, OLD):
            if prop(unit, 'LoadState') == 'loaded':
                print(unit, prop(unit,'ActiveState'), prop(unit,'UnitFileState'), prop(unit,'StatusText'))
        return 0
    require(os.geteuid() == 0, 'Bitte mit sudo ausführen.')
    os.umask(0o077)
    for path in (RUN, STATE):
        path.mkdir(mode=0o700, exist_ok=True)
        require(not path.is_symlink() and path.is_dir() and path.stat().st_uid == 0 and
                not path.stat().st_mode & 0o077, 'Unerwartete Rechte für '+str(path))
    for sig in (signal.SIGINT, signal.SIGHUP, signal.SIGTERM):
        signal.signal(sig, interrupt)
    with (RUN/'lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        {'test': test, 'activate': activate, 'rollback': rollback, 'reset': reset}[action]()
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (KeyboardInterrupt, EOFError):
        sys.exit('Abgebrochen. Status mit flipdaemon status prüfen.')
    except (OSError, RuntimeError, sp.SubprocessError, ValueError, KeyError) as err:
        sys.exit(f'FlipDaemon beendet. {err}')
