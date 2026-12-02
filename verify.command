#!/usr/bin/env bash
# Copyright © 2026 MrNoooooooob. Verify before building the macOS app.
set -euo pipefail
cd "$(dirname "$0")"
for tool in python3 swiftc; do
  command -v "$tool" >/dev/null 2>&1 || { echo "Missing tool: $tool" >&2; exit 1; }
done
for script in build.command publish-update.command publish-github.command verify.command; do
  bash -n "$script"
done
python3 tools/check_app_icon.py Resources/AppIcon.icns
python3 tests/test_patch.py
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
swiftc Core/HDRAutomation.swift tests/HDRAutomationTests.swift -o "$TMP/hdr-tests"
"$TMP/hdr-tests"
swiftc -frontend -parse Core/NativeHDRController.swift
swiftc -frontend -parse UI/DisplayDashboard.swift
if [[ "$(uname -s)" == Darwin ]]; then
  xcrun clang -fobjc-arc -fsyntax-only -x objective-c Core/NativeHDRHelper.m \
    -framework Foundation -framework CoreGraphics
  echo 'PASS: Objective-C HDR helper macOS syntax check'
else
  echo 'INFO: Objective-C HDR helper requires macOS and is not compiled here'
fi
echo 'PASS: Mac Display Control source preflight'
