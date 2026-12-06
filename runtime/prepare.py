#!/usr/bin/env python3
"""Prepare a separate, source-built WineEm runtime preview from pinned Winlator."""
import pathlib
import re
import sys

root = pathlib.Path(sys.argv[1])
package = "io.github.dakotaplayz.wineem.runtime"
app = root / "app"
gradle = app / "build.gradle"
s = gradle.read_text()
assert "applicationId 'com.winlator'" in s
s = s.replace("applicationId 'com.winlator'", f"applicationId '{package}'")
s = re.sub(r'versionCode\s+\d+', 'versionCode 3', s, count=1)
s = re.sub(r'versionName\s+"[^"]+"', 'versionName "0.3.0-runtime-preview"', s, count=1)
gradle.write_text(s)
# Preserve Java package and JNI symbol names; only change app identity and
# app-specific paths/authorities. Do not rewrite binary runtime assets.
for base in (app / "src/main/java", app / "src/main/cpp", app / "src/main/res"):
    for p in base.rglob("*"):
        if not p.is_file() or p.suffix not in {".java", ".c", ".h", ".cpp", ".hpp", ".xml", ".kt", ".sh", ".txt"}:
            continue
        try:
            old = p.read_text()
        except UnicodeDecodeError:
            continue
        new = old.replace("/data/data/com.winlator", "/data/data/" + package).replace("/data/user/0/com.winlator", "/data/user/0/" + package).replace("com.winlator.FileProvider", package + ".FileProvider")
        if old != new:
            p.write_text(new)
manifest = app / "src/main/AndroidManifest.xml"
s = manifest.read_text().replace("com.winlator.FileProvider", package + ".FileProvider")
manifest.write_text(s)
# All locale variants should display the separate runtime preview identity.
for p in (app / "src/main/res").glob("values*/strings.xml"):
    old = p.read_text()
    new = re.sub(r'(<string name="app_name">)[^<]*(</string>)', r'\g<1>WineEm Runtime Preview\g<2>', old)
    if old != new:
        p.write_text(new)
assets = app / "src/main/assets"
assert (assets / "rootfs.tzst").stat().st_size > 1000000
assert (assets / "container_pattern.tzst").stat().st_size > 1000000
assert list((assets / "box64").glob("*.tzst"))
assert list((assets / "dxwrapper").glob("dxvk*.tzst"))
print("Prepared embedded runtime preview:", package)
