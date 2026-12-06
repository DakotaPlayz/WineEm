# Local Windows smoke test

WineEm 0.2 imports one executable into app-private storage and identifies x86, x64 or ARM64 PE headers. This is not an embedded runtime or security scan. Imports are capped at 512 MiB. A failed import preserves the previous executable.

The Android CI produces two original Windows GUI smoke programs (32- and 64-bit) with MinGW. No Windows installation files are included. To test the external baseline, install official Winlator from https://github.com/brunodev85/winlator/releases, set up a container, import one smoke EXE into WineEm, export it to a folder visible to that container, open Winlator from WineEm, and double-click the EXE in the guest file manager. A Windows message box is the expected result. No PC or streaming is involved.

This external baseline is manual and optional; WineEm does not yet launch guest programs itself. The embedded runtime must provide Wine, CPU translation, graphics, audio, filesystem and guest input, with compatible 32-bit support. Upstream Winlator now uses separate app, gladio and vortek repositories; inspect their pinned versions, binary assets, build instructions and license requirements before embedding. Do not copy official APK binaries or game assets into WineEm. Next milestone: a reproducible embedded runtime build and an on-device guest GUI smoke test.
