#!/usr/bin/env python3
"""Prepare a separate, source-built WineEm runtime preview from pinned Winlator."""
import pathlib
import re
import sys

root = pathlib.Path(sys.argv[1])
package = "io.wineem.rt"
app = root / "app"
gradle = app / "build.gradle"
s = gradle.read_text()
assert "applicationId 'com.winlator'" in s
s = s.replace("applicationId 'com.winlator'", f"applicationId '{package}'")
s = re.sub(r'versionCode\s+\d+', 'versionCode 9', s, count=1)
s = re.sub(r'versionName\s+"[^"]+"', 'versionName "0.3.6-runtime-preview"', s, count=1)
gradle.write_text(s)
# Preserve Java package and JNI symbol names; only change app identity and
# app-specific paths/authorities. Binary runtime assets are relocated by relocate_assets.py.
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

# Diagnostic patch: retain original behavior while exposing previously swallowed
# exceptions and allowing access to the logs if the desktop never maps.
java = app / "src/main/java/com/winlator"
def edit(path, old, new):
    p = java / path
    source = p.read_text()
    assert source.count(old) == 1, (path, old)
    p.write_text(source.replace(old, new, 1))

edit("core/ProcessHelper.java",
     "for (String name : envVars) environment.put(name, envVars.get(name));",
     "if (envVars != null) for (String name : envVars) environment.put(name, envVars.get(name));")
edit("core/ProcessHelper.java",
     "catch (Exception e) {}\n        return pid;",
     """catch (Exception e) {
            android.util.Log.e("WineEmRuntime", "Guest process launch failed", e);
            synchronized (debugCallbacks) {
                for (Callback<String> callback : debugCallbacks)
                    callback.call("Process launch failed: " + e.toString());
            }
        }
        return pid;""")
edit("XServerDisplayActivity.java",
     'boolean enableLogs = preferences.getBoolean("enable_wine_debug", false) || preferences.getInt("box64_logs", 0) >= 1;',
     "boolean enableLogs = true;")
edit("XServerDisplayActivity.java",
     "        setupUI();\n\n        Executors.newSingleThreadExecutor().execute(() -> {\n            if (!isGenerateWineprefix()) {\n                setupWineSystemFiles();\n                extractGraphicsDriverFiles();\n                changeWineAudioDriver();\n            }\n            setupXEnvironment();\n        });",
     """        setupUI();

        new android.os.Handler(android.os.Looper.getMainLooper()).postDelayed(() -> {
            if (!isFinishing() && !isDestroyed() && preloaderDialog.isShowing()) {
                preloaderDialog.close();
                debugDialog.call("Startup timeout: no guest window mapped after 60 seconds.");
                debugDialog.show();
            }
        }, 60000L);

        Executors.newSingleThreadExecutor().execute(() -> {
            try {
                debugDialog.call("Starting WineEm guest initialization.");
                if (!isGenerateWineprefix()) {
                    debugDialog.call("Preparing Wine system files.");
                    setupWineSystemFiles();
                    debugDialog.call("Preparing graphics drivers.");
                    extractGraphicsDriverFiles();
                    debugDialog.call("Preparing audio.");
                    changeWineAudioDriver();
                }
                debugDialog.call("Starting X environment and guest process.");
                setupXEnvironment();
                debugDialog.call("Environment setup returned.");
            } catch (Exception e) {
                android.util.Log.e("WineEmRuntime", "Guest initialization failed", e);
                debugDialog.call(android.util.Log.getStackTraceString(e));
                runOnUiThread(() -> {
                    if (!isFinishing() && !isDestroyed()) {
                        preloaderDialog.close();
                        debugDialog.show();
                    }
                });
            }
        });""")
edit("xenvironment/components/GuestProgramLauncherComponent.java",
     'String command = rootDir+"/usr/local/bin/box64 "+guestExecutable;',
     """File executable = new File(rootDir, "usr/local/bin/box64");
        android.util.Log.i("WineEmRuntime", "Box64 exists=" + executable.exists() + " executable=" + executable.canExecute());
        String command = executable.getPath()+" "+guestExecutable;""")

# Refresh the root filesystem from the relocated assets on upgrade.
edit("xenvironment/RootFSInstaller.java",
     "public static final byte LATEST_VERSION = 23;",
     "public static final byte LATEST_VERSION = 25;")
edit("xenvironment/components/GuestProgramLauncherComponent.java",
     'if (!box64Version.equals(currentBox64Version)) {',
     '''File executable = new File(RootFS.find(context).getRootDir(), "usr/local/bin/box64");
        if (!box64Version.equals(currentBox64Version) || !executable.isFile() || !preferences.getBoolean("wineem_relocated_box64", false)) {''')
edit("xenvironment/components/GuestProgramLauncherComponent.java",
     'preferences.edit().putString("current_box64_version", box64Version).apply();',
     '''if (!executable.isFile() || !executable.canExecute())
                throw new IllegalStateException("Box64 extraction failed: " + executable + " exists=" + executable.exists());
            preferences.edit().putString("current_box64_version", box64Version).putBoolean("wineem_relocated_box64", true).apply();''')
edit("xenvironment/components/GuestProgramLauncherComponent.java",
     'android.util.Log.i("WineEmRuntime", "Box64 exists=" + executable.exists() + " executable=" + executable.canExecute());',
     '''String details = "Box64 exists=" + executable.exists() + " executable=" + executable.canExecute() + " bytes=" + executable.length();
        android.util.Log.i("WineEmRuntime", details);
        ProcessHelper.reportDiagnostic(details);
        if (!executable.isFile() || !executable.canExecute()) throw new IllegalStateException(details);''')
edit("core/ProcessHelper.java",
     "    public static void removeAllDebugCallbacks() {",
     """    public static void reportDiagnostic(String line) {
        synchronized (debugCallbacks) {
            for (Callback<String> callback : debugCallbacks) callback.call(line);
        }
    }

    public static void removeAllDebugCallbacks() {""")

# Preserve failures that used to trigger an immediate app restart.
edit("XServerDisplayActivity.java",
     "guestProgramLauncherComponent.setTerminationCallback((status) -> exit());",
     """guestProgramLauncherComponent.setTerminationCallback((status) -> {
            ProcessHelper.reportDiagnostic("Guest process exited with status " + status);
            runOnUiThread(() -> {
                if (isFinishing() || isDestroyed()) return;
                if (status == 0) {
                    exit();
                } else {
                    debugDialog.show();
                }
            });
        });""")
# A nonzero exit must not leave the modal preloader covering the diagnostic.
edit("XServerDisplayActivity.java",
     'private DebugDialog debugDialog;',
     '''private DebugDialog debugDialog;
    private PreloaderDialog wineemStartupDialog;''')
edit("XServerDisplayActivity.java",
     "final PreloaderDialog preloaderDialog = new PreloaderDialog(this);",
     "final PreloaderDialog preloaderDialog = new PreloaderDialog(this);\n        wineemStartupDialog = preloaderDialog;")
edit("XServerDisplayActivity.java",
     "                } else {\n                    debugDialog.show();",
     "                } else {\n                    if (wineemStartupDialog != null) wineemStartupDialog.close();\n                    debugDialog.show();")
edit("xenvironment/components/GuestProgramLauncherComponent.java",
     'int box64Logs = preferences.getInt("box64_logs", 0);',
     'int box64Logs = Math.max(1, preferences.getInt("box64_logs", 0));')
edit("xenvironment/components/GuestProgramLauncherComponent.java",
     'String command = executable.getPath()+" "+guestExecutable;',
     '''File loader = new File(rootDir, "lib/ld-linux-aarch64.so.1");
        File canonicalLoader = new File(rootDir, "usr/lib/ld-linux-aarch64.so.1");
        ProcessHelper.reportDiagnostic("ELF loader lib: exists=" + loader.exists() + " executable=" + loader.canExecute());
        ProcessHelper.reportDiagnostic("ELF loader usr/lib: exists=" + canonicalLoader.exists() + " executable=" + canonicalLoader.canExecute());
        ProcessHelper.reportDiagnostic("Starting Box64 guest.");
        String command = executable.getPath()+" "+guestExecutable;''')
# Save crash reason from Android itself on the next launch, including native crashes.
edit("MainActivity.java",
     "        setContentView(R.layout.main_activity);",
     """        setContentView(R.layout.main_activity);
        if (android.os.Build.VERSION.SDK_INT >= 30) {
            try {
                android.app.ActivityManager am = (android.app.ActivityManager)getSystemService(ACTIVITY_SERVICE);
                for (android.app.ApplicationExitInfo info : am.getHistoricalProcessExitReasons(getPackageName(), 0, 5)) {
                    int reason = info.getReason();
                    if (reason != android.app.ApplicationExitInfo.REASON_CRASH && reason != android.app.ApplicationExitInfo.REASON_CRASH_NATIVE && reason != android.app.ApplicationExitInfo.REASON_ANR) continue;
                    android.content.SharedPreferences crashPrefs = getSharedPreferences("wineem_crash", MODE_PRIVATE);
                    if (info.getTimestamp() <= crashPrefs.getLong("shown", 0L) || System.currentTimeMillis() - info.getTimestamp() > 86400000L) break;
                    crashPrefs.edit().putLong("shown", info.getTimestamp()).apply();
                    String report = "Android process exit reason: " + reason + "\\nStatus: " + info.getStatus() + "\\nDescription: " + info.getDescription() + "\\nProcess: " + info.getProcessName();
                    new android.app.AlertDialog.Builder(this)
                        .setTitle("Previous WineEm crash")
                        .setMessage(report)
                        .setPositiveButton("Copy", (d, w) -> {
                            android.content.ClipboardManager cm = (android.content.ClipboardManager)getSystemService(CLIPBOARD_SERVICE);
                            cm.setPrimaryClip(android.content.ClipData.newPlainText("WineEm crash", report));
                        })
                        .setNegativeButton("Close", null).show();
                    break;
                }
            } catch (Exception e) {
                android.util.Log.e("WineEmRuntime", "Crash history unavailable", e);
            }
        }""")

# Physical controller compatibility. Keep the public Z/RZ binding IDs stable
# so existing ICP profiles continue to work on controllers using RX/RY.
edit("inputcontrols/ExternalController.java",
     """        state.thumbRX = getCenteredAxis(event, MotionEvent.AXIS_Z, historyPos);
        state.thumbRY = getCenteredAxis(event, MotionEvent.AXIS_RZ, historyPos);""",
     """        float zx = getCenteredStickAxis(event, MotionEvent.AXIS_Z, historyPos);
        float zy = getCenteredStickAxis(event, MotionEvent.AXIS_RZ, historyPos);
        float rx = getCenteredStickAxis(event, MotionEvent.AXIS_RX, historyPos);
        float ry = getCenteredStickAxis(event, MotionEvent.AXIS_RY, historyPos);
        // Prefer the active pair; reject unipolar trigger axes.
        if (Math.max(Math.abs(rx), Math.abs(ry)) > Math.max(Math.abs(zx), Math.abs(zy))) {
            state.thumbRX = rx;
            state.thumbRY = ry;
        } else {
            state.thumbRX = zx;
            state.thumbRY = zy;
        }""")
edit("inputcontrols/ExternalController.java",
     """    public static float getCenteredAxis(MotionEvent event, int axis, int historyPos) {""",
     """    private static float getCenteredStickAxis(MotionEvent event, int axis, int historyPos) {
        InputDevice device = event.getDevice();
        if (device == null) return 0;
        InputDevice.MotionRange range = device.getMotionRange(axis, event.getSource());
        if (range == null) range = device.getMotionRange(axis);
        if (range == null || range.getMin() >= 0 || range.getMax() <= 0) return 0;
        float value = historyPos < 0 ? event.getAxisValue(axis) : event.getHistoricalAxisValue(axis, historyPos);
        return Math.abs(value) > Math.max(range.getFlat(), 0.25f) ? value : 0;
    }

    public static float getCenteredAxis(MotionEvent event, int axis, int historyPos) {""")
edit("inputcontrols/ExternalController.java",
     """        state.thumbLX = getCenteredAxis(event, MotionEvent.AXIS_X, historyPos);
        state.thumbLY = getCenteredAxis(event, MotionEvent.AXIS_Y, historyPos);""",
     """        state.thumbLX = getCenteredStickAxis(event, MotionEvent.AXIS_X, historyPos);
        state.thumbLY = getCenteredStickAxis(event, MotionEvent.AXIS_Y, historyPos);""")
# Release an opposite keyboard direction even if the stick crosses the center
# between Android motion samples (do not reset continuous mouse movement).
edit("widget/InputControlsView.java",
     """                controllerBinding = controller.getControllerBinding(ExternalControllerBinding.getKeyCodeForAxis(axes[i], Mathf.sign(values[i])));
                if (controllerBinding != null) handleInputEvent(controllerBinding.getBinding(), true, values[i]);""",
     """                byte sign = Mathf.sign(values[i]);
                controllerBinding = controller.getControllerBinding(ExternalControllerBinding.getKeyCodeForAxis(axes[i], sign));
                ExternalControllerBinding opposite = controller.getControllerBinding(ExternalControllerBinding.getKeyCodeForAxis(axes[i], (byte)-sign));
                if (opposite != null && opposite.getBinding().isKeyboard() && opposite.getBinding() != Binding.NONE &&
                    (controllerBinding == null || opposite.getBinding() != controllerBinding.getBinding())) {
                    handleInputEvent(opposite.getBinding(), false, 0);
                }
                if (controllerBinding != null) handleInputEvent(controllerBinding.getBinding(), true, values[i]);""")

# A mapped controller must get the same first chance for axes that it
# already gets for button presses. The native gamepad handler can otherwise
# consume joystick events before the profile ever receives them.
edit("XServerDisplayActivity.java",
     """        return !winHandler.onGenericMotionEvent(event) && !touchpadView.onExternalMouseEvent(event) && super.dispatchGenericMotionEvent(event);""",
     """        if (inputControlsView != null && inputControlsView.getProfile() != null &&
            ExternalController.isJoystickDevice(event) && inputControlsView.onGenericMotionEvent(event)) return true;
        if (winHandler.onGenericMotionEvent(event) || touchpadView.onExternalMouseEvent(event)) return true;
        return super.dispatchGenericMotionEvent(event);""")

# Drive cursor motion on the same thread that receives the axis events;
# reset motion on profile changes, and use the currently selected speed.
edit("widget/InputControlsView.java",
     "    private Timer mouseMoveTimer;",
     """    private boolean mouseMoveScheduled;
    private final Runnable mouseMoveTick = new Runnable() {
        @Override public void run() {
            mouseMoveScheduled = false;
            if (profile == null || xServer == null || !isAttachedToWindow()) return;
            if (mouseMoveOffset.x == 0 && mouseMoveOffset.y == 0) return;
            float speed = profile.getCursorSpeed();
            if (Float.isNaN(speed) || Float.isInfinite(speed) || speed <= 0) speed = 1f;
            int dx = Math.round(mouseMoveOffset.x * 10 * speed);
            int dy = Math.round(mouseMoveOffset.y * 10 * speed);
            if (dx != 0 || dy != 0) xServer.injectPointerMoveDelta(dx, dy);
            createMouseMoveTimer();
        }
    };""")
edit("widget/InputControlsView.java",
     """    public synchronized void setProfile(ControlsProfile profile) {
        if (profile != null) {""",
     """    public synchronized void setProfile(ControlsProfile profile) {
        removeCallbacks(mouseMoveTick);
        mouseMoveScheduled = false;
        mouseMoveOffset.set(0, 0);
        if (profile != null) {""")
edit("widget/InputControlsView.java",
     """    private void createMouseMoveTimer() {
        if (profile != null && mouseMoveTimer == null) {
            final float cursorSpeed = profile.getCursorSpeed();
            mouseMoveTimer = new Timer();
            mouseMoveTimer.schedule(new TimerTask() {
                @Override
                public void run() {
                    xServer.injectPointerMoveDelta((int)(mouseMoveOffset.x * 10 * cursorSpeed), (int)(mouseMoveOffset.y * 10 * cursorSpeed));
                }
            }, 0, 1000 / 60);
        }
    }""",
     """    private void createMouseMoveTimer() {
        if (profile != null && xServer != null && isAttachedToWindow() && !mouseMoveScheduled &&
            (mouseMoveOffset.x != 0 || mouseMoveOffset.y != 0)) {
            mouseMoveScheduled = true;
            if (!postDelayed(mouseMoveTick, 1000 / 60)) mouseMoveScheduled = false;
        }
    }

    @Override protected void onDetachedFromWindow() {
        removeCallbacks(mouseMoveTick);
        mouseMoveScheduled = false;
        mouseMoveOffset.set(0, 0);
        super.onDetachedFromWindow();
    }""")
