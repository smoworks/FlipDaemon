#!/bin/sh
set -eu
cd "$(dirname "$0")"
export LC_ALL=C.UTF-8
export SOURCE_DATE_EPOCH=1798243200
umask 022
python3 -IB tests/test_layout.py
python3 -IB tests/test_switch.py
python3 -IB tests/test_cli.py
systemd-analyze verify packaging/flipdaemon.service packaging/flipdaemon-test.service
for script in packaging/flipdaemon packaging/postinst packaging/prerm packaging/postrm; do sh -n "$script"; done
root=$(mktemp -d)
trap 'rm -rf -- "$root"' EXIT
chmod 0755 "$root"
install -d "$root/DEBIAN" "$root/usr/bin" "$root/usr/lib/flipdaemon/profiles" \
    "$root/usr/lib/systemd/system" "$root/usr/share/doc/flipdaemon"
install -m 0644 packaging/control "$root/DEBIAN/"
install -m 0755 packaging/postinst packaging/prerm packaging/postrm "$root/DEBIAN/"
install -m 0755 packaging/flipdaemon "$root/usr/bin/"
install -m 0644 src/*.py "$root/usr/lib/flipdaemon/"
install -m 0644 src/profiles/*.json "$root/usr/lib/flipdaemon/profiles/"
install -m 0644 packaging/*.service "$root/usr/lib/systemd/system/"
install -m 0644 LICENSE "$root/usr/share/doc/flipdaemon/copyright"
# Preserve the original build-time manuals shipped with the tested beta.
install -m 0644 packaging/docs/README.md packaging/docs/README.de.md "$root/usr/share/doc/flipdaemon/"
(cd "$root" && find usr -type f -print0 | LC_ALL=C sort -z | xargs -0 md5sum > DEBIAN/md5sums)
find "$root" -exec touch -d "@$SOURCE_DATE_EPOCH" {} +
mkdir -p dist
dpkg-deb --root-owner-group -Zxz -b "$root" dist/FlipDaemon-0.1.0-beta1-amd64.deb
