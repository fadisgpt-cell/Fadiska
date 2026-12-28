from pathlib import Path
import re
import xml.etree.ElementTree as ET

root = Path("extracted/app/src/main")
res = root / "res"
drawable = res / "drawable"
adaptive = res / "mipmap-anydpi-v26"
legacy = res / "mipmap-anydpi"
for folder in (drawable, adaptive, legacy):
    folder.mkdir(parents=True, exist_ok=True)

# Clean, scalable launcher artwork: red/black disc, equalizer, note and headphones.
foreground = """<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="108dp" android:height="108dp" android:viewportWidth="108" android:viewportHeight="108">
    <path android:fillColor="#FF101014" android:pathData="M0,0h108v108h-108z"/>
    <path android:fillColor="#FF310A18" android:pathData="M54,8a46,46 0,1 0,0 92a46,46 0,1 0,0 -92"/>
    <path android:fillColor="#FF8E1236" android:pathData="M54,13a41,41 0,1 0,0 82a41,41 0,1 0,0 -82"/>
    <path android:fillColor="#FF170B12" android:pathData="M54,18a36,36 0,1 0,0 72a36,36 0,1 0,0 -72"/>
    <path android:fillColor="#FFFF3158" android:pathData="M17,53h5v19h-5zM25,43h5v29h-5zM33,34h5v38h-5zM70,36h5v36h-5zM78,44h5v28h-5zM86,54h5v18h-5z"/>
    <path android:fillColor="#FFFFA9BA" android:pathData="M19,52h2v20h-2zM35,33h2v39h-2zM72,35h2v37h-2z"/>
    <path android:strokeColor="#FFF7F4F6" android:strokeWidth="6" android:strokeLineCap="round" android:fillColor="#00000000" android:pathData="M29,54v-9a25,25 0,0 1,50 0v9"/>
    <path android:fillColor="#FFE8E8EC" android:pathData="M24,49h11v24a5,5 0,0 1,-5 5h-1a5,5 0,0 1,-5 -5zM73,49h11v24a5,5 0,0 1,-5 5h-1a5,5 0,0 1,-5 -5z"/>
    <path android:fillColor="#FFFF3158" android:pathData="M27,53h5v19h-5zM76,53h5v19h-5z"/>
    <path android:fillColor="#FFFFFFFF" android:pathData="M52,29v31.5a9.5,9.5 0,1 1,-5 -8.4v-23.1zM52,24h5v5h-5z"/>
    <path android:fillColor="#FFFF3158" android:pathData="M52,29v31.5a9.5,9.5 0,0 1,-5 8.4v-8a4.5,4.5 0,0 0,0 -8.8v-23.1z"/>
    <path android:fillColor="#FFFFFFFF" android:pathData="M52,27h5v4h-5z"/>
    <path android:fillColor="#FFFF8FA5" android:pathData="M14,84h80v2h-80z"/>
</vector>
"""
(res / "drawable" / "fadis_launcher_foreground.xml").write_text(foreground)

adaptive_xml = """<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@color/fadis_launcher_background"/>
    <foreground android:drawable="@drawable/fadis_launcher_foreground"/>
</adaptive-icon>
"""
(adaptive / "ic_launcher.xml").write_text(adaptive_xml)
(legacy / "ic_launcher.xml").write_text(foreground)
colors = res / "values" / "colors.xml"
colors.parent.mkdir(parents=True, exist_ok=True)
if colors.exists():
    content = colors.read_text()
    if "fadis_launcher_background" not in content:
        content = content.replace("</resources>", '    <color name="fadis_launcher_background">#FF10070C</color>\\n</resources>')
else:
    content = '<resources>\\n    <color name="fadis_launcher_background">#FF10070C</color>\\n</resources>\\n'
colors.write_text(content)

manifest = root / "AndroidManifest.xml"
tree = ET.parse(manifest)
app = tree.getroot().find("application")
if app is None:
    raise SystemExit("AndroidManifest.xml has no application element.")
ns = "{http://schemas.android.com/apk/res/android}"
app.set(ns + "icon", "@mipmap/ic_launcher")
app.set(ns + "roundIcon", "@mipmap/ic_launcher")
ET.register_namespace("android", "http://schemas.android.com/apk/res/android")
tree.write(manifest, encoding="utf-8", xml_declaration=True)

gradle = Path("extracted/app/build.gradle.kts")
g = gradle.read_text()
if 'versionName = "1.9.1"' not in g or "versionCode = 27" not in g:
    raise SystemExit("Expected 1.9.1 / 27 baseline; refusing to overwrite unexpected version.")
g = g.replace('versionName = "1.9.1"', 'versionName = "1.9.2"', 1)
g = g.replace("versionCode = 27", "versionCode = 28", 1)
gradle.write_text(g)

# Structural checks before Gradle is invoked.
ET.parse(manifest)
ET.parse(adaptive / "ic_launcher.xml")
ET.parse(legacy / "ic_launcher.xml")
assert '@mipmap/ic_launcher' in manifest.read_text()
assert 'versionName = "1.9.2"' in gradle.read_text()
assert "MUSIC" not in foreground  # avoid tiny unreadable lettering at launcher size
print("Launcher icon resources and manifest configured; version 1.9.2 / 28.")
