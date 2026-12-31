from pathlib import Path
import re

root = Path("extracted/app/src/main/java/ru/fadis/music")
activity = root / "MainActivity.kt"
gradle = Path("extracted/app/build.gradle.kts")
manifest = Path("extracted/app/src/main/AndroidManifest.xml")
if not all(p.is_file() for p in (activity, gradle, manifest)):
    raise SystemExit("Zaycev home patch: required Android project files are missing.")

src = activity.read_text(encoding="utf-8")
g = gradle.read_text(encoding="utf-8")
m = manifest.read_text(encoding="utf-8")

if 'versionName = "2.0.0"' not in g or "versionCode = 36" not in g:
    raise SystemExit("Expected 2.0.0 / 36 baseline; refusing unsafe version bump.")

# Remove the former embedded search page from app navigation.
route = re.compile(r'(?m)^[ \t]*"Поиск"[ \t]*->[ \t]*InternetSearchPage\(\)[ \t]*\n')
src, route_count = route.subn("", src)
if route_count != 1:
    raise SystemExit(f"Expected exactly one embedded search route, found {route_count}.")

old_nav = 'listOf("Главная", "Все треки", "Поиск", "Радиостанции", "Настройки")'
new_nav = 'listOf("Главная", "Все треки", "Радиостанции", "Настройки")'
if old_nav not in src:
    raise SystemExit("Expected navigation list containing the old Поиск item.")
src = src.replace(old_nav, new_nav, 1)
src = re.sub(r'(?m)^[ \t]*"Поиск"[ \t]*->[ \t]*Icons\.Default\.Search[ \t]*\n', "", src)

# Add a single external-site shortcut to the existing home dashboard.
start = src.index("@Composable\nprivate fun HomeDashboard(")
end = src.index("\n\n@Composable\nprivate fun HomeMenuCard(", start)
home = src[start:end]
if "private fun HomeDashboard(" not in home:
    raise SystemExit("HomeDashboard declaration not found.")
if 'Text("Zaycev.net"' in home or "https://zaycev.net/" in home:
    raise SystemExit("A Zaycev home shortcut already exists; refusing to duplicate it.")

signature_end = home.index(") {") + 3
home = home[:signature_end] + "\n    val context = LocalContext.current" + home[signature_end:]

anchor = '        Text("FADIS MUSIC  •  ТВОЙ РИТМ"'
if anchor not in home:
    raise SystemExit("Home dashboard footer anchor was not found.")
button = r'''        Button(
            onClick = {
                val intent = android.content.Intent(
                    android.content.Intent.ACTION_VIEW,
                    android.net.Uri.parse("https://zaycev.net/")
                )
                runCatching { context.startActivity(intent) }
            },
            modifier = Modifier.fillMaxWidth().height(54.dp),
            shape = RoundedCornerShape(17.dp),
            colors = ButtonDefaults.buttonColors(
                containerColor = Color(0xFFB7193B),
                contentColor = Color.White
            ),
            elevation = ButtonDefaults.buttonElevation(defaultElevation = 5.dp)
        ) {
            Icon(Icons.Default.MusicNote, contentDescription = null)
            Spacer(Modifier.width(9.dp))
            Text("Zaycev.net", fontSize = 15.sp, fontWeight = FontWeight.Bold)
            Spacer(Modifier.width(5.dp))
            Icon(Icons.Default.OpenInNew, contentDescription = "Открыть сайт")
        }
'''
home = home.replace(anchor, button + anchor, 1)
src = src[:start] + home + src[end:]

# Remove app-scoped DNS service declaration and special-use permission.
m = re.sub(r'(?m)^[ \t]*<uses-permission android:name="android\.permission\.FOREGROUND_SERVICE_SPECIAL_USE"[ \t]*/>[ \t]*\n', "", m)
service = re.compile(
    r'(?s)[ \t]*<service[ \t]*\n'
    r'[ \t]*android:name="\.[Aa]ppDnsVpnService"[ \t]*\n'
    r'.*?'
    r'[ \t]*</service>[ \t]*\n'
)
m, service_count = service.subn("", m)
if service_count != 1:
    raise SystemExit(f"Expected one AppDnsVpnService manifest declaration, found {service_count}.")

g = g.replace("versionCode = 36", "versionCode = 37", 1)
g = g.replace('versionName = "2.0.0"', 'versionName = "2.0.1"', 1)

checks = {
    "version 2.0.1 / 37": 'versionName = "2.0.1"' in g and "versionCode = 37" in g,
    "search route removed": '"Поиск" -> InternetSearchPage()' not in src,
    "search nav item removed": new_nav in src and '"Поиск"' not in src,
    "home shortcut": 'Text("Zaycev.net"' in home and 'android.net.Uri.parse("https://zaycev.net/")' in home,
    "DNS service removed from manifest": 'android:name=".AppDnsVpnService"' not in m,
    "special-use permission removed": "FOREGROUND_SERVICE_SPECIAL_USE" not in m,
}
for name, ok in checks.items():
    print(f"{name}: {'OK' if ok else 'MISSING'}")
if not all(checks.values()):
    raise SystemExit("Zaycev home patch validation failed.")

activity.write_text(src, encoding="utf-8")
gradle.write_text(g, encoding="utf-8")
manifest.write_text(m, encoding="utf-8")
(root / "InternetSearchPage.kt").unlink(missing_ok=True)
(root / "AppDnsVpnService.kt").unlink(missing_ok=True)
print("Removed embedded search and app DNS; added a home-menu button opening https://zaycev.net/.")
