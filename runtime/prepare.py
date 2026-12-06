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
s = re.sub(r'versionCode\s+\d+', 'versionCode 5', s, count=1)
s = re.sub(r'versionName\s+"[^"]+"', 'versionName "0.3.2-runtime-preview"', s, count=1)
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
     "public static final byte LATEST_VERSION = 24;")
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
