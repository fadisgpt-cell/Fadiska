from pathlib import Path

root = Path("extracted/app/src/main/java/ru/fadis/music")
activity = root / "MainActivity.kt"
gradle = Path("extracted/app/build.gradle.kts")
src = activity.read_text()
g = gradle.read_text()

def add_import(import_line, anchor):
    global src
    if import_line not in src:
        if anchor not in src:
            raise SystemExit(f"Import anchor not found: {anchor}")
        src = src.replace(anchor, anchor + "\n" + import_line, 1)

add_import("import android.app.Activity", "import android.Manifest")
add_import("import android.content.ContextWrapper", "import android.content.Context")
add_import("import android.os.SystemClock", "import android.os.Looper")
add_import("import androidx.activity.compose.BackHandler", "import androidx.activity.compose.setContent")

helper_marker = "private data class Track("
helper = '''private tailrec fun Context.findActivity(): Activity? = when (this) {
    is Activity -> this
    is ContextWrapper -> baseContext.findActivity()
    else -> null
}

'''
if "private tailrec fun Context.findActivity()" not in src:
    if helper_marker not in src:
        raise SystemExit("Track declaration anchor not found.")
    src = src.replace(helper_marker, helper + helper_marker, 1)

page_marker = 'var page by remember { mutableStateOf("Главная") }'
if page_marker not in src:
    raise SystemExit("Expected main-page state was not found.")
if "var lastHomeBackAt by remember" not in src:
    src = src.replace(page_marker, page_marker + '\nvar lastHomeBackAt by remember { mutableLongStateOf(0L) }', 1)

back_marker = 'var message by remember { mutableStateOf("Готов к воспроизведению") }'
if back_marker not in src:
    raise SystemExit("Expected player message state was not found.")
back_handler = '''
val hostActivity = remember(context) { context.findActivity() }
BackHandler {
    when {
        editing != null -> editing = null
        details != null -> details = null
        visualizerOpen -> visualizerOpen = false
        playerOpen -> playerOpen = false
        page != "Главная" -> {
            page = "Главная"
            lastHomeBackAt = 0L
        }
        else -> {
            val now = SystemClock.elapsedRealtime()
            if (lastHomeBackAt != 0L && now - lastHomeBackAt <= 2_000L) {
                lastHomeBackAt = 0L
                hostActivity?.moveTaskToBack(true)
            } else {
                lastHomeBackAt = now
            }
        }
    }
}
'''
if "BackHandler {" not in src:
    src = src.replace(back_marker, back_marker + '\n' + back_handler, 1)

if 'versionName = "1.5.0"' not in g or "versionCode = 21" not in g:
    raise SystemExit("Expected 1.5.0 / versionCode 21 baseline not found; refusing version bump.")
g = g.replace("versionCode = 21", "versionCode = 22", 1)
g = g.replace('versionName = "1.5.0"', 'versionName = "1.5.1"', 1)

checks = {
    "BackHandler import": "import androidx.activity.compose.BackHandler" in src,
    "context activity resolver": "private tailrec fun Context.findActivity()" in src,
    "double-back timeout": "now - lastHomeBackAt <= 2_000L" in src,
    "task is moved to background": "hostActivity?.moveTaskToBack(true)" in src,
    "sections return to home": 'page != "Главная" -> {' in src and 'page = "Главная"' in src,
    "player overlay closes first": "playerOpen -> playerOpen = false" in src,
    "version name": 'versionName = "1.5.1"' in g,
    "version code": "versionCode = 22" in g,
}
for name, ok in checks.items():
    print(f"{name}: {'OK' if ok else 'MISSING'}")
if not all(checks.values()):
    raise SystemExit("FADIS MUSIC 1.5.1 back-navigation patch validation failed.")

activity.write_text(src)
gradle.write_text(g)
print("Applied 1.5.1 back-navigation behavior.")
