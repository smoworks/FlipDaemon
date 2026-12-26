# SPDX-License-Identifier: MIT
"""Read only the DSDT and SSDTs. Disassemble and parse in an unprivileged process."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess as sp
import sys
import tempfile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from model import PROFILE, check_model, require

TABLES = Path('/sys/firmware/acpi/tables')
EC = PROFILE['ec_path']
EVENT = Path('/sys/bus/wmi/devices') / PROFILE['wmi_guid']
WMI = Path('/sys/bus/acpi/devices') / PROFILE['wmi_device'] / 'path'


def snapshot(root):
    tables = []
    for directory in (root, root/'dynamic'):
        if directory.is_dir():
            for src in sorted(directory.iterdir()):
                if re.fullmatch(r'(?:DSDT|SSDT)[0-9]*', src.name) and not src.is_symlink():
                    raw = src.read_bytes()
                    require(raw[:4] == src.name[:4].encode('ascii') and len(raw) >= 36,
                            'Unerwartete ACPI-Tabelle.')
                    tables.append(raw)
    require(sum(t[:4] == b'DSDT' for t in tables) == 1, 'DSDT ist nicht eindeutig.')
    return tables


def digest(tables):
    token = hashlib.sha256()
    token.update(json.dumps(PROFILE, sort_keys=True).encode('ascii'))
    for raw in tables:
        token.update(len(raw).to_bytes(8, 'big'))
        token.update(raw)
    return token.hexdigest()


def fingerprint(root):
    return digest(snapshot(root))


def decode(work, iasl, files):
    def run(*args):
        return sp.run([iasl, *args], cwd=work, timeout=60, stdout=sp.PIPE, stderr=sp.STDOUT)
    result = run('-da', *(p.name for p in files))
    for src in files:
        dest = src.with_suffix('.dsl')
        if not dest.exists() or dest.stat().st_size == 0:
            result = run('-d', src.name)
            if result.returncode or not dest.exists():
                raise RuntimeError('Einzelanalyse fehlgeschlagen für ' + src.name)
    output = sorted(work.glob('*.dsl'))
    if not output:
        raise RuntimeError(f'iasl konnte keine Tabelle umwandeln (Status {result.returncode}).')
    return output


def fail(reason):
    raise RuntimeError(reason)


def path_of(name, current=''):
    name = name.strip()
    if name.startswith('\\'):
        name, current = name[1:], ''
    while name.startswith('^'):
        if not current:
            fail('Unklare relative ACPI-Adresse.')
        name, current = name[1:], current.rpartition('.')[0]
    return '.'.join(p.rstrip('_') for p in (current+'.'+name).split('.') if p)


def const(literal):
    literal = literal.strip()
    if literal in ('Zero', 'One'):
        return int(literal == 'One')
    if not re.fullmatch(r'0x[0-9A-Fa-f]+|[0-9]+', literal):
        fail('Die Firmware berechnet eine Adresse dynamisch.')
    return int(literal, 16 if literal.startswith('0x') else 10)


def to_bits(block):
    """ACPI FieldList: Offset in Bytes, Feldlängen in Bits. Unbekannte Syntax sperrt die Messung."""
    bit, seen, found = 0, set(), []
    items = block.replace('\n', ' ').split(',')
    while items:
        item = items.pop(0).strip()
        off = re.fullmatch(r'Offset\s*\(([^()]*)\)', item)
        if off:
            target = 8 * const(off[1])
            if target < bit:
                fail('Rückwärts laufender ACPI-Offset.')
            bit = target
            continue
        if not item and not items:
            break
        if not re.fullmatch(r'(?:[A-Z_][A-Z_0-9]{0,3})?', item) or not items or item in seen:
            fail('Nicht eindeutig lesbares EC-Feld.')
        if item:
            seen.add(item)
        length = const(items.pop(0))
        if length == 0:
            fail('EC-Feld der Länge 0.')
        if item == 'TRMD':
            found.append((bit, length))
        bit += length
    if len(found) != 1:
        fail('TRMD wurde nicht eindeutig als Feld gefunden.')
    return found[0]


def stripped(text):
    # Keine in Zeichenketten oder Kommentaren aufgeführten Felder als Register deuten.
    remove = r'"(?:\\.|[^"\\])*"|/\*.*?\*/|//[^\n]*'
    return re.sub(remove, lambda m: ' ' + '\n' * m[0].count('\n'), text, flags=re.S)


def blocks(text):
    # Namensraum der von iasl erzeugten, normal eingerückten ASL-Tabellen.
    start = re.compile(r'^\s*(Device|Scope|Method|Processor|PowerResource|ThermalZone)\s*\(\s*([\\^A-Z0-9_.]+)')
    stack, depth, scope, pending = [], 0, '', None
    for line in text.splitlines(keepends=True):
        m = start.match(line)
        if m:
            pending = m[2]
        yield scope, line
        if pending and '{' in line:
            stack.append((depth, scope))
            scope = path_of(pending, scope)
            pending = None
        depth += line.count('{')-line.count('}')
        while stack and depth <= stack[-1][0]:
            _, scope = stack.pop()


def locate(tables):
    fields, regions = [], []
    q2c, wmab = [], []
    for raw in tables:
        groups = {}
        for scope, line in blocks(stripped(raw)):
            if scope in (EC, EC+'._Q2C', '_SB.AMW1.WMAB'):
                groups.setdefault(scope, []).append(line)
        q2c.extend(groups.get(EC+'._Q2C', []))
        wmab.extend(groups.get('_SB.AMW1.WMAB', []))
        source = ''.join(groups.get(EC, []))
        for r in re.finditer(r'\bOperationRegion\s*\(([^()]+)\)', source):
            parts = [s.strip() for s in r[1].split(',')]
            if len(parts) == 4 and parts[1] == 'EmbeddedControl':
                regions.append(parts)
        for f in re.finditer(r'\bField\s*\(([^()]+)\)\s*\{([^{}]*)\}', source):
            if re.search(r'\bTRMD\s*,', f[2]):
                fields.append((f[1], f[2]))
    selector, query = [re.sub(r'\s+', '', ''.join(x)) for x in (q2c, wmab)]
    if not all(token in selector for token in ('TRMD==0x03', 'TRMD==0x04', '0xCC)', '0xCD)')):
        fail('Die Umschaltlogik passt nicht zu der geprüften Firmware.')
    if 'Arg1==One' not in query or 'EC0.TRMD)' not in query:
        fail('AMW1.WMAB bestätigt den EC-Modus nicht.')
    if len(fields) != 1:
        fail(f'Es gibt {len(fields)} eindeutige TRMD-Feldblöcke in EC0.')
    spec, block = fields[0]
    parts = [s.strip() for s in spec.split(',')]
    if len(parts) != 4 or parts[1] not in ('ByteAcc', 'AnyAcc'):
        fail('Die EC-Zugriffsgröße ist unbekannt.')
    matches = [r for r in regions if path_of(r[0], EC) == path_of(parts[0], EC)]
    if len(matches) != 1:
        fail('Die zugehörige EmbeddedControl-Region ist nicht eindeutig.')
    start, size = map(const, matches[0][2:])
    bit, width = to_bits(block)
    index, shift = divmod(bit, 8)
    if not (0 <= start < start+size <= 256 and index < size and 3 <= width <= 8-shift):
        fail('TRMD ist nicht auf ein einzelnes lesbares EC-Byte begrenzt.')
    return start+index, shift, width


def check_layout(tables):
    if locate(tables) != (PROFILE['offset'], PROFILE['shift'], PROFILE['width']):
        fail('Andere TRMD-Belegung. Vorgang abgebrochen.')


def check_wmi():
    require(path_of(WMI.read_text()) == PROFILE['wmi_path']
            and PROFILE['wmi_device'] in EVENT.resolve().parts
            and read_notify() == PROFILE['notify'], 'Abweichende WMI-Kennung.')


def read_notify():
    return (EVENT/'notify_id').read_text().strip().upper()


def inspect():
    check_model()
    check_wmi()
    require(Path('/usr/bin/iasl').is_file(), 'acpica-tools fehlt.')
    tables = snapshot(TABLES)
    packet = json.dumps([base64.b64encode(t).decode('ascii') for t in tables]).encode('ascii')
    sp.run(['/usr/bin/python3', '-ISB', Path(__file__).resolve()], input=packet,
           cwd='/', env={'PATH': '/usr/bin:/bin', 'LC_ALL':'C.UTF-8'},
           user=65534, group=65534, extra_groups=[], timeout=100, check=True)
    require(digest(tables) == fingerprint(TABLES), 'ACPI-Tabellen haben sich verändert.')
    return digest(tables)


def analyse():
    require(os.geteuid() != 0, 'Die ACPI-Analyse erfordert einen unprivilegierten Prozess.')
    tables = [base64.b64decode(t, validate=True) for t in json.load(sys.stdin)]
    with tempfile.TemporaryDirectory(prefix='flipdaemon-') as tmp:
        work = Path(tmp)
        files = []
        for i, raw in enumerate(tables):
            require(raw[:4] in (b'DSDT', b'SSDT'), 'Falsche Tabellenart.')
            src = work / ('T%03d_%s.aml' % (i, raw[:4].decode('ascii')))
            src.write_bytes(raw)
            files.append(src)
        decoded = decode(work, Path('/usr/bin/iasl'), files)
        require({s.stem for s in files} == {s.stem for s in decoded}, 'Unvollständige ACPI-Analyse.')
        check_layout([x.read_text(encoding='latin-1') for x in decoded])
    print('FlipDaemon · ACPI-Belegung von TRMD bestätigt.')


if __name__ == '__main__':
    try:
        analyse()
    except (OSError, ValueError, RuntimeError, sp.SubprocessError) as error:
        sys.exit(f'ACPI-Prüfung abgebrochen. {error}')
