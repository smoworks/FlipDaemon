# SPDX-License-Identifier: MIT
"""Trusted built-in profile. Detect never reads firmware tables or EC registers."""
import json
import os
from pathlib import Path

VERSION = '0.1.0-beta.1'
DMI = Path('/sys/class/dmi/id')
ROOT = Path(__file__).resolve().parent
PROFILE = json.loads((ROOT/'profiles/lenovo-yoga-500-14ibd.json').read_text(encoding='utf-8'))
STATE = Path('/var/lib/flipdaemon')
RUN = Path('/run/flipdaemon')
VERIFIED = STATE/'verified'
TRIAL = RUN/'trial'
PASSED = RUN/'passed'
OLD = 'l2-yoga-tablet.service'
MAIN = 'flipdaemon.service'
TEST = 'flipdaemon-test.service'


class ConfigurationError(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise ConfigurationError(message)


def read_text(path):
    return Path(path).read_text(encoding='ascii').strip()


def matches(vendor, product, machine):
    return (vendor, product, machine) == (PROFILE['vendor'], PROFILE['product'], PROFILE['arch'])


def check_model():
    require(matches(read_text(DMI/'sys_vendor'), read_text(DMI/'product_name'), os.uname().machine),
            'Kein freigegebenes Hardwareprofil. Nur Lenovo 80N4 auf x86-64.')
    require((PROFILE['backend'], PROFILE['field'], PROFILE['offset'], PROFILE['shift'], PROFILE['width'])
            == ('lenovo-trmd', 'TRMD', 0xC4, 0, 8), 'Das installierte Profil passt nicht zum Treiber.')


def switches():
    found = []
    for path in Path('/sys/class/input').glob('event*/device/capabilities/sw'):
        try:
            if int(read_text(path).split()[-1], 16) & 2:
                found.append(path.parents[2].name)
        except FileNotFoundError:
            continue
    return found


def detect():
    def dmi(key):
        try:
            return read_text(DMI/key)
        except (OSError, UnicodeError):
            return '?'
    vendor, product, arch = dmi('sys_vendor'), dmi('product_name'), os.uname().machine
    print('FlipDaemon', VERSION)
    print('Hardware:', vendor, product, arch)
    known = matches(vendor, product, arch)
    print('Modellprofil:', PROFILE['model'] if known else 'keines')
    print('Tablet-Schalter:', ', '.join(switches()) or 'keiner erkannt')
    print('ACPI-Werkzeug iasl:', 'vorhanden' if Path('/usr/bin/iasl').is_file() else 'fehlt')
    print('Nur Modellabgleich. Keine Prüfung der Firmware und kein Zugriff auf den Controller.')
    return known
