# SPDX-License-Identifier: MIT
"""Lenovo EC0 backend. No fallback offsets or EC writes."""
from pathlib import Path
import os
import subprocess
from model import PROFILE, check_model, require, ConfigurationError, read_text, switches
from acpi import check_wmi

MODULE = Path('/sys/module')
NODE = '/sys/kernel/debug/ec/ec0/io'
UINPUT = '/dev/uinput'
TRMD = PROFILE['offset']


def device_guard():
    check_model()
    check_wmi()
    acpi = Path('/sys/bus/acpi/devices')
    ecs = list(acpi.glob('PNP0C09:*'))
    require(len(ecs) == 1, 'EC0 ist nicht eindeutig verfügbar.')
    path = read_text(ecs[0] / 'path').lstrip('\\').split('.')
    require('.'.join(x.rstrip('_') for x in path) == PROFILE['ec_path'], 'Unerwarteter EC-Pfad.')
    if (ecs[0]/'status').is_file():
        require(int(read_text(ecs[0]/'status')) & 1, 'EC0 nicht aktiv.')
    require(not switches(), 'Bereits ein Tablet-Schalter vorhanden. Kein zweiter Anbieter erlaubt.')


def load_module(name):
    if name not in ('ec_sys', 'uinput'):
        raise ConfigurationError('Unbekanntes Modul.')
    if (MODULE / name).is_dir() or (name == 'uinput' and os.path.exists(UINPUT)):
        return
    command = ['/usr/sbin/modprobe']
    preview = subprocess.run(command+['-n', '-v', name], text=True,
                             stdout=subprocess.PIPE, timeout=4, check=True)
    if 'write_support' in preview.stdout or 'install ' in preview.stdout:
        raise ConfigurationError('Unerwartete modprobe-Konfiguration für ' + name)
    subprocess.run(command+[name], check=True, timeout=5)


def readonly_ec():
    load_module('ec_sys')
    if read_text(MODULE/'ec_sys/parameters/write_support') not in ('N', '0'):
        raise ConfigurationError('ec_sys ist nicht im Lesemodus.')
    return os.open(NODE, os.O_RDONLY | os.O_CLOEXEC)


def read_mode(fd):
    b = os.pread(fd, 1, TRMD)
    if len(b) != 1:
        raise OSError('TRMD hat kein vollständiges Byte geliefert.')
    return b[0]


def tablet(value):
    if value in PROFILE['laptop']:
        return False
    if value in PROFILE['tablet']:
        return True
    raise OSError(f'Unerwarteter TRMD-Wert {value}. Messung gestoppt.')


def verify_probe(read, wait, cancelled=lambda:False):
    # A stable laptop position, then a full fold, then a stable return.
    phase, last, count = 0, None, 0
    print('In Laptopstellung bleiben und auf den nächsten Hinweis warten.', flush=True)
    for i in range(70):
        if cancelled():
            raise ConfigurationError('Messung abgebrochen.')
        state = read()
        if state not in PROFILE["laptop"] + PROFILE["tablet"] or (i == 0 and state != 1):
            raise ConfigurationError('Unerwarteter Wert oder Start außerhalb der Laptopstellung.')
        if state != last:
            print('TRMD', state, flush=True)
            last, count = state, 0
        count += 1
        if state == PROFILE['fold_sequence'][phase] and count >= 3:
            phase += 1
            if phase == 3:
                return
            print('Jetzt ganz zum Tablet umklappen und kurz halten.' if phase == 1 else 'Jetzt ganz zum Laptop zurückklappen und kurz halten.', flush=True)
            count = 0
        wait(0.5)
    raise ConfigurationError('Keine vollständige Folge 1 → 2 → 1 innerhalb von 35 Sekunden.')


