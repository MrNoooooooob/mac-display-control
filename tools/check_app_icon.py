#!/usr/bin/env python3
"""Validate the bundled icon and the final macOS app metadata."""
import argparse
import pathlib
import plistlib
import struct
import hashlib


def require(condition, message):
    if not condition:
        raise SystemExit('ICON ERROR: ' + message)


def validate_icns(path):
    require(path.is_file(), f'Icon fehlt: {path}')
    data = path.read_bytes()
    require(len(data) >= 8 and data[:4] == b'icns', 'Ungültiger ICNS-Header')
    require(struct.unpack('>I', data[4:8])[0] == len(data), 'ICNS-Dateigröße stimmt nicht')
    offset = 8
    sizes = {b'ic07': 128, b'ic08': 256, b'ic09': 512, b'ic10': 1024,
             b'ic11': 32, b'ic12': 64, b'ic13': 256, b'ic14': 512}
    found = set()
    while offset < len(data):
        require(offset + 8 <= len(data), 'Abgeschnittener ICNS-Eintrag')
        kind, length = struct.unpack('>4sI', data[offset:offset+8])
        require(length >= 8 and offset + length <= len(data), 'Ungültige ICNS-Eintragsgröße')
        if kind in sizes:
            png = data[offset+8:offset+length]
            require(len(png) >= 24 and png.startswith(b'\x89PNG\r\n\x1a\n') and png[12:16] == b'IHDR', 'PNG im ICNS beschädigt')
            width, height = struct.unpack('>II', png[16:24])
            require(width == height == sizes[kind], f'Falsche Icon-Größe: {kind!r}')
            found.add(kind)
        offset += length
    require(found == set(sizes), 'Erwartete Icon-Auflösungen fehlen')
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=pathlib.Path)
    parser.add_argument('--app', type=pathlib.Path)
    args = parser.parse_args()
    checksum = validate_icns(args.source)
    if args.app:
        contents = args.app / 'Contents'
        require((contents / 'Info.plist').is_file(), 'Info.plist fehlt')
        with (contents / 'Info.plist').open('rb') as f:
            info = plistlib.load(f)
        require(info.get('CFBundleIconFile') == 'AppIcon.icns', 'CFBundleIconFile fehlt/ist falsch')
        require(info.get('CFBundlePackageType') == 'APPL', 'Falscher Bundle-Typ')
        require(info.get('CFBundleExecutable') == 'MacDisplayControl', 'Falsches Hauptprogramm')
        require((contents / 'MacOS/MacDisplayControl').is_file(), 'App-Binary fehlt')
        require(validate_icns(contents / 'Resources/AppIcon.icns') == checksum, 'App enthält nicht das Original-Icon')
        print('PASS: App enthält das Original-Icon; Info.plist und ICNS stimmen überein.')
    else:
        print('PASS: Original-ICNS mit acht gültigen Icon-Einträgen bis 1024 × 1024.')

if __name__ == '__main__':
    main()
