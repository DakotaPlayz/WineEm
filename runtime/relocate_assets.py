#!/usr/bin/env python3
"""Relocate embedded runtime paths, ELF interpreters and symlinks in pinned archives."""
import io
import pathlib
import struct
import subprocess
import sys
import tarfile
import tempfile

assets = pathlib.Path(sys.argv[1]) / "app/src/main/assets"
package = "io.wineem.rt"
old_prefixes = ("/data/data/com.winlator", "/data/user/0/com.winlator")
new_prefix = "/data/data/" + package
root_path = new_prefix + "/files/rootfs"

# The preview application ID is deliberately the same byte length as the
# upstream ID. Fixed-width replacement preserves ELF offsets and string tables.
assert len(package.encode()) == len(b"com.winlator")
binary_paths = [(old.encode(), old.replace("com.winlator", package).encode())
                for old in old_prefixes]
assert all(len(old) == len(new) for old, new in binary_paths)

def relocate_bytes(data):
    count = 0
    for old, new in binary_paths:
        count += data.count(old)
        data = data.replace(old, new)
    return data, count


def relocate(value):
    for old in old_prefixes:
        value = value.replace(old, new_prefix)
    return value

def interpreter(data):
    if len(data) < 64 or data[:6] != b"\x7fELF\x02\x01":
        return None
    if struct.unpack_from("<H", data, 18)[0] != 183:  # AArch64 only
        return None
    phoff = struct.unpack_from("<Q", data, 32)[0]
    entsize, count = struct.unpack_from("<HH", data, 54)
    if entsize < 56 or phoff + entsize * count > len(data):
        return None
    for i in range(count):
        off = phoff + i * entsize
        if struct.unpack_from("<I", data, off)[0] == 3:
            pos = struct.unpack_from("<Q", data, off + 8)[0]
            size = struct.unpack_from("<Q", data, off + 32)[0]
            if pos + size > len(data):
                raise ValueError("Invalid PT_INTERP")
            return data[pos:pos + size].split(b"\0", 1)[0].decode("ascii")
    return None

def clean(name):
    return name.removeprefix("./").lstrip("/")

archives = [assets / "rootfs.tzst", *sorted(p for p in assets.rglob("*.tzst") if p != assets / "rootfs.tzst")]
with tempfile.TemporaryDirectory() as temp:
    tmp = pathlib.Path(temp)
    raw = tmp / "source.tar"
    out = tmp / "output.tar"
    elf = tmp / "program"
    subprocess.run(["zstd", "-q", "-d", "-f", str(archives[0]), "-o", str(raw)], check=True)
    with tarfile.open(raw) as tf:
        loaders = [clean(m.name) for m in tf if pathlib.PurePosixPath(m.name).name == "ld-linux-aarch64.so.1"]
    print("RootFS AArch64 loaders:", loaders, flush=True)
    box_found = False
    wineserver_found = False
    wineserver_relocated = False
    for archive in archives:
        if archive != archives[0]:
            subprocess.run(["zstd", "-q", "-d", "-f", str(archive), "-o", str(raw)], check=True)
        changed = 0
        with tarfile.open(raw) as src, tarfile.open(out, "w", format=tarfile.PAX_FORMAT) as dst:
            for entry in src:
                name = clean(entry.name)
                if entry.issym() or entry.islnk():
                    old = entry.linkname
                    entry.linkname = relocate(old)
                    if old != entry.linkname:
                        changed += 1
                        entry.pax_headers.pop("linkpath", None)
                    dst.addfile(entry)
                    continue
                if not entry.isfile():
                    dst.addfile(entry)
                    continue
                f = src.extractfile(entry)
                if f is None:
                    raise RuntimeError("Missing archive data: " + name)
                first = f.read(64)
                is_arm_elf = len(first) >= 64 and first[:6] == b"\x7fELF\x02\x01" and struct.unpack_from("<H", first, 18)[0] == 183
                f.seek(0)
                is_box = name.endswith("/bin/box64") or name == "box64"
                if is_box:
                    box_found = True
                    print("Box64 archive entry:", archive.name, name, "size", entry.size, flush=True)
                data, path_count = relocate_bytes(f.read())
                if name.endswith("/bin/wineserver") or name == "wineserver":
                    wineserver_found = True
                    wineserver_relocated |= bool(path_count)
                    print("Wineserver embedded path replacements:", path_count, name, flush=True)
                if path_count:
                    changed += 1
                    print("Relocated embedded paths:", name, path_count, flush=True)
                if not is_arm_elf:
                    dst.addfile(entry, io.BytesIO(data))
                    continue
                old = interpreter(data)
                new = relocate(old) if old else None
                if old == "/lib/ld-linux-aarch64.so.1" and loaders:
                    preferred = next((p for p in loaders if p == "lib/ld-linux-aarch64.so.1"), loaders[0])
                    new = root_path + "/" + preferred
                if is_box:
                    print("Box64 interpreter:", old, "->", new, flush=True)
                if new and new != old:
                    elf.write_bytes(data)
                    subprocess.run(["patchelf", "--page-size", "65536", "--set-interpreter", new, str(elf)], check=True)
                    data = elf.read_bytes()
                    assert interpreter(data) == new
                    entry.size = len(data)
                    entry.pax_headers.pop("size", None)
                    changed += 1
                    print("Relocated:", name, old, "->", new, flush=True)
                dst.addfile(entry, io.BytesIO(data))
        if changed:
            subprocess.run(["zstd", "-q", "-T2", "-6", "-f", str(out), "-o", str(archive)], check=True)
        print(archive.name, "relocated entries:", changed, flush=True)
    if not wineserver_found or not wineserver_relocated:
        raise RuntimeError("Expected a bundled wineserver with an upstream absolute path; inspect archive report")
    if not box_found:
        raise RuntimeError("No Box64 executable entry found in runtime assets")
