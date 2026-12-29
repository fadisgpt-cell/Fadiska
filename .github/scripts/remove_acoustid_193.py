from pathlib import Path
import re

root = Path("extracted")
activity = root / "app/src/main/java/ru/fadis/music/MainActivity.kt"
gradle = root / "app/build.gradle.kts"
settings = root / "settings.gradle.kts"
src = activity.read_text()
g = gradle.read_text()
cfg = settings.read_text()

def require_replace(old, new, label):
    global src
    if old not in src:
        raise SystemExit("Missing expected source anchor: " + label)
    src = src.replace(old, new, 1)

# Remove the complete AcoustID/Chromaprint implementation and its UI state.
start = src.find("private const val ACOUSTID_APPLICATION_KEY")
if start < 0:
    raise SystemExit("AcoustID implementation block not found.")
end = src.find("private data class Station(", start)
if end < 0:
    raise SystemExit("Station declaration after AcoustID block not found.")
src = src[:start] + src[end:]

state_start = src.find("var acoustidUserKey by remember")
if state_start < 0:
    raise SystemExit("AcoustID settings state not found.")
state_end_marker = "val identifyScope = rememberCoroutineScope()"
state_end = src.find(state_end_marker, state_start)
if state_end < 0:
    raise SystemExit("AcoustID state terminator not found.")
state_end += len(state_end_marker)
src = src[:state_start] + src[state_end:]

require_replace(""",
                    acoustidUserKey = acoustidUserKey,
                    onAcoustidUserKeyChange = { value ->
                        acoustidUserKey = value
                        context.getSharedPreferences("acoustid", Context.MODE_PRIVATE).edit().putString("user_key",value.trim()).apply()
                    }""", "", "SettingsPage AcoustID arguments")

require_replace(""",
acoustidUserKey: String,
onAcoustidUserKeyChange: (String) -> Unit""", "", "SettingsPage AcoustID parameters")

ui_start = src.find('Text("Распознавание по звучанию"')
if ui_start < 0:
    raise SystemExit("AcoustID settings UI not found.")
ui_end = src.find('Text("Готовые режимы"', ui_start)
if ui_end < 0:
    raise SystemExit("Settings UI end anchor not found.")
src = src[:ui_start] + src[ui_end:]

# Replace the recognition action dialog button row with the original close button.
recognition_label = src.find('Text("Распознать по звучанию"')
if recognition_label < 0:
    raise SystemExit("Recognition action button not found.")
button_start = src.rfind("confirmButton = {", 0, recognition_label)
if button_start < 0:
    raise SystemExit("Track details confirmButton not found.")
button_end = src.find("\n            }", button_start)
if button_end < 0:
    raise SystemExit("Recognition action button end not found.")
src = src[:button_start] + 'confirmButton = { TextButton(onClick = { details = null }) { Text("Закрыть", color = Color(0xFFF7F3F5)) } }' + src[button_end + len("\n            }"):]

# Remove the result-selection AlertDialog using balanced braces.
dialog_start = src.find("if (identifyTrack != null) {")
if dialog_start < 0:
    raise SystemExit("Recognition result dialog not found.")
brace = src.find("{", dialog_start)
depth = 0
dialog_end = None
for i in range(brace, len(src)):
    if src[i] == "{":
        depth += 1
    elif src[i] == "}":
        depth -= 1
        if depth == 0:
            dialog_end = i + 1
            break
if dialog_end is None:
    raise SystemExit("Could not locate end of recognition result dialog.")
src = src[:dialog_start] + src[dialog_end:]

for line in [
    "import com.lalilu.fpcalc.Fpcalc\n",
    "import com.lalilu.fpcalc.FpcalcParams\n",
    "import androidx.compose.ui.text.input.PasswordVisualTransformation\n"
]:
    src = src.replace(line, "")

# Remove local Chromaprint dependency and module registration.
g = g.replace('    implementation(project(":fpcalc"))\n', "")
cfg = re.sub(r'\ninclude\(":fpcalc"\)\nproject\(":fpcalc"\)\.projectDir = file\("\.\./fpcalc-upstream/fpcalc"\)\n?', "\n", cfg)
# Remove Android library plugin added solely for the deleted native module.
root_gradle = Path("build.gradle.kts")
root_text = root_gradle.read_text()
root_text, plugin_count = re.subn(
    r'^\\s*id\\("com\\.android\\.library"\\) version "[^"]+" apply false\\s*\\n',
    "",
    root_text,
    count=1,
    flags=re.M
)
if plugin_count:
    root_gradle.write_text(root_text)

# Launcher patch leaves 1.9.2; this removal release becomes 1.9.3.
if 'versionName = "1.9.2"' not in g or "versionCode = 28" not in g:
    raise SystemExit("Expected 1.9.2 baseline after launcher patch.")
g = g.replace('versionName = "1.9.2"', 'versionName = "1.9.3"', 1)
g = g.replace("versionCode = 28", "versionCode = 29", 1)

activity.write_text(src)
gradle.write_text(g)
settings.write_text(cfg)

# Fail closed if any executable AcoustID/Chromaprint references remain.
forbidden = ["ACOUSTID_APPLICATION_KEY", "AcoustID", "Acoustid-", "Fpcalc", "fpcalc",
             "identifyTrackBySound", "acoustidUserKey", "identifyCandidates", "identifyTrack"]
remaining = [x for x in forbidden if x.lower() in src.lower() or x.lower() in g.lower() or x.lower() in cfg.lower()]
if remaining:
    raise SystemExit("Removal incomplete: " + ", ".join(remaining))
print("Removed AcoustID UI, networking, fingerprinting and Gradle module; set version 1.9.3 / 29.")
