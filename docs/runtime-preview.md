# WineEm 0.3 runtime preview

This is a source-built experimental variant of Winlator, not the small WineEm
diagnostics launcher. The upstream Android UI, Wine guest, Box64, graphics,
touch controls and controller mapping are reused rather than reimplemented.
The existing WineEm app remains unchanged and installs separately.

Upstream: https://github.com/brunodev85/winlator-app
Pinned revision: f8a211ce7fd776de9a2642b45d166016876eaa86
Upstream license: LGPL-2.1; retain original credits and notices.
Upstream sources are checked out at the pinned revision by CI. The preparation
script records the local modifications. Upstream bundled runtime binaries
are not independently rebuilt by this workflow. Component-level corresponding
source and license completeness still need verification before release.

The preview retains upstream target SDK 28 for its guest execution architecture.
This is a deliberate compatibility compromise, not a change to the main app's
target SDK 35. It is not a Play Store release. Only test trusted software.
Android and OEM restrictions, native paths inside compressed assets, 16 KB
page-size compatibility, and guest execution are not yet verified on-device.

## On-device test
1. Install the preview separately; initialize its system files.
2. Put the WineEm smoke EXEs from the earlier successful build into Downloads.
3. Create a 1280x720 container; start with WineD3D for the GUI test, then test DXVK.
4. Open the Downloads drive in the container and launch the x86 smoke EXE.
5. Confirm the message box, then repeat for x64.
6. Test controller mappings, touch mouse, and keyboard; record failures.
7. Only then import an authorized Wizard101 installation and test login/gameplay.

No proprietary Wizard101 files are included. Do not claim the runtime works
until both build and on-device execution are confirmed. The source build may
need fixes; the upstream UI is intentional for the initial runtime milestone.

## 0.3.4 preview identity and path relocation
The preview now uses Android application ID `io.wineem.rt`, which is exactly
as long as `com.winlator`. This allows fixed-width relocation of compiled
absolute filesystem paths without shifting ELF offsets. It installs separately
from previous WineEm runtime previews; create a fresh container. The build
checks that the bundled wineserver actually contains and receives the path
relocation. This is not an on-device verification.
