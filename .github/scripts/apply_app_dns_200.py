from pathlib import Path
import shutil

repo = Path(__file__).resolve().parents[2]
root = Path("extracted")
app = root / "app"
manifest = app / "src/main/AndroidManifest.xml"
gradle = app / "build.gradle.kts"
feature = repo / ".github/features/AppDnsVpnService.kt"
target = app / "src/main/java/ru/fadis/music/AppDnsVpnService.kt"

def fail(message):
    raise SystemExit("App-scoped AdGuard DNS patch: " + message)

if not all(p.is_file() for p in (manifest, gradle, feature)):
    fail("required Android manifest, Gradle file, or service source is missing.")

g = gradle.read_text(encoding="utf-8")
if 'versionName = "1.9.9"' not in g or "versionCode = 35" not in g:
    fail("expected version 1.9.9 / 35 baseline; refusing unsafe version bump.")
g = g.replace("versionCode = 35", "versionCode = 36", 1)
g = g.replace('versionName = "1.9.9"', 'versionName = "2.0.0"', 1)
gradle.write_text(g, encoding="utf-8")

m = manifest.read_text(encoding="utf-8")
permissions = [
    "android.permission.FOREGROUND_SERVICE",
    "android.permission.FOREGROUND_SERVICE_SPECIAL_USE",
]
for permission in permissions:
    marker = f'<uses-permission android:name="{permission}"'
    if marker not in m:
        anchor = "<application"
        if m.count(anchor) != 1:
            fail("manifest application anchor is missing or ambiguous.")
        m = m.replace(anchor, f'    <uses-permission android:name="{permission}" />\\n    ' + anchor, 1)

service_marker = 'android:name=".AppDnsVpnService"'
if service_marker not in m:
    declaration = """        <service
            android:name=".AppDnsVpnService"
            android:permission="android.permission.BIND_VPN_SERVICE"
            android:exported="false"
            android:foregroundServiceType="specialUse">
            <intent-filter>
                <action android:name="android.net.VpnService" />
            </intent-filter>
            <property
                android:name="android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE"
                android:value="App-scoped DNS filtering for FADIS MUSIC" />
        </service>
"""
    if m.count("</application>") != 1:
        fail("manifest application closing tag is missing or ambiguous.")
    m = m.replace("</application>", declaration + "    </application>", 1)
manifest.write_text(m, encoding="utf-8")

target.parent.mkdir(parents=True, exist_ok=True)
shutil.copy2(feature, target)

checks = {
    "version 2.0.0 / 36": 'versionName = "2.0.0"' in g and "versionCode = 36" in g,
    "foreground service permission": "android.permission.FOREGROUND_SERVICE" in m,
    "special-use permission": "android.permission.FOREGROUND_SERVICE_SPECIAL_USE" in m,
    "VPN service declaration": service_marker in m and "android.net.VpnService" in m,
    "VPN service source": target.is_file() and "class AppDnsVpnService : VpnService()" in target.read_text(encoding="utf-8"),
    "app-only allowlist": ".addAllowedApplication(packageName)" in target.read_text(encoding="utf-8"),
    "AdGuard primary resolver": '"94.140.14.14"' in target.read_text(encoding="utf-8"),
    "AdGuard secondary resolver": '"94.140.15.15"' in target.read_text(encoding="utf-8"),
    "encrypted DNS-over-TLS": '"dns.adguard-dns.com"' in target.read_text(encoding="utf-8") and "DOT_PORT = 853" in target.read_text(encoding="utf-8"),
    "DNS-only route": '.addRoute(VIRTUAL_DNS, 32)' in target.read_text(encoding="utf-8"),
}
for name, ok in checks.items():
    print(f"{name}: {'OK' if ok else 'MISSING'}")
if not all(checks.values()):
    fail("source validation failed.")
print("App-scoped AdGuard DNS VPN source applied.")
