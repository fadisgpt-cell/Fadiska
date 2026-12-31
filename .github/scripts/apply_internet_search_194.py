from pathlib import Path
import shutil

repo = Path(__file__).resolve().parents[2]
root = Path("extracted")
activity = root / "app/src/main/java/ru/fadis/music/MainActivity.kt"
gradle = root / "app/build.gradle.kts"
manifest = root / "app/src/main/AndroidManifest.xml"
feature = repo / ".github/features/InternetSearchPage.kt"

def fail(message: str) -> None:
    raise SystemExit(message)

if not all(path.is_file() for path in (activity, gradle, manifest, feature)):
    fail("Internet search patch: required source or project file is missing.")

src = activity.read_text(encoding="utf-8")
route = '"Поиск" -> InternetSearchPage()'
if route not in src:
    anchor = '                "Радиостанции" -> RadioPage('
    if src.count(anchor) != 1:
        fail("Internet search patch: RadioPage route anchor is missing or ambiguous.")
    src = src.replace(anchor, f'                {route}\n' + anchor, 1)

old_nav = 'listOf("Главная", "Все треки", "Радиостанции", "Настройки")'
new_nav = 'listOf("Главная", "Все треки", "Поиск", "Радиостанции", "Настройки")'
if old_nav in src:
    src = src.replace(old_nav, new_nav, 1)
elif new_nav not in src:
    fail("Internet search patch: navigation list anchor is missing.")

icon_anchor = '            "Радиостанции" -> Icons.Default.Radio'
if '            "Поиск" -> Icons.Default.Search' not in src:
    if src.count(icon_anchor) != 1:
        fail("Internet search patch: navigation icon anchor is missing or ambiguous.")
    src = src.replace(icon_anchor, '            "Поиск" -> Icons.Default.Search\n' + icon_anchor, 1)

activity.write_text(src, encoding="utf-8")
target_dir = root / "app/src/main/java/ru/fadis/music"
target_dir.mkdir(parents=True, exist_ok=True)
shutil.copy2(feature, target_dir / "InternetSearchPage.kt")

g = gradle.read_text(encoding="utf-8")
if 'implementation("org.jsoup:jsoup:1.18.3")' not in g:
    anchor = '    implementation("androidx.core:core-ktx:1.15.0")'
    if g.count(anchor) != 1:
        fail("Internet search patch: Gradle dependency anchor is missing or ambiguous.")
    g = g.replace(anchor, anchor + '\n    implementation("org.jsoup:jsoup:1.18.3")', 1)

if 'versionName = "1.9.3"' in g and 'versionCode = 29' in g:
    g = g.replace('versionCode = 29', 'versionCode = 33', 1)
    g = g.replace('versionName = "1.9.3"', 'versionName = "1.9.7"', 1)
elif not ('versionName = "1.9.7"' in g and 'versionCode = 33' in g):
    fail("Internet search patch: unexpected source version; refusing an unsafe version bump.")
gradle.write_text(g, encoding="utf-8")

m = manifest.read_text(encoding="utf-8")
permission = '<uses-permission android:name="android.permission.WRITE_EXTERNAL_STORAGE" android:maxSdkVersion="28" />'
if permission not in m:
    anchor = '    <uses-permission android:name="android.permission.READ_EXTERNAL_STORAGE" android:maxSdkVersion="32" />'
    if m.count(anchor) != 1:
        fail("Internet search patch: storage permission anchor is missing or ambiguous.")
    m = m.replace(anchor, anchor + '\n' + permission, 1)
manifest.write_text(m, encoding="utf-8")

checks = {
    "search route": route in src,
    "search navigation item": new_nav in src,
    "search icon": '"Поиск" -> Icons.Default.Search' in src,
    "search screen": (target_dir / "InternetSearchPage.kt").is_file(),
    "Jsoup dependency": 'implementation("org.jsoup:jsoup:1.18.3")' in g,
    "version 1.9.7 / 33": 'versionName = "1.9.7"' in g and 'versionCode = 33' in g,
    "legacy storage permission": permission in m,
    "three search engines": all(name in feature.read_text(encoding="utf-8") for name in ("DuckDuckGo", "Bing", "Brave Search")),
    "Zaycev.net search action": 'Искать на Zaycev.net' in feature.read_text(encoding="utf-8"),
}
for name, ok in checks.items():
    print(f"{name}: {'OK' if ok else 'MISSING'}")
if not all(checks.values()):
    fail("Internet search feature validation failed.")
print("Internet search feature 1.9.7 applied successfully.")
