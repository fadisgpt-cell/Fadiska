from pathlib import Path
import xml.etree.ElementTree as ET

BASE = Path("extracted")
SRC = BASE / "app/src/main/java/ru/fadis/music"
service = SRC / "MusicPlaybackService.kt"
activity = SRC / "MainActivity.kt"
gradle = BASE / "app/build.gradle.kts"
manifest = BASE / "app/src/main/AndroidManifest.xml"
if not all(p.exists() for p in (service, activity, gradle, manifest)):
    raise SystemExit("Required Android project files are missing.")

svc = service.read_text()
act = activity.read_text()
g = gradle.read_text()

if 'versionName = "1.7.0"' not in g or "versionCode = 24" not in g:
    raise SystemExit("Expected FADIS MUSIC 1.7.0 / code 24 baseline; refusing unsafe patch.")

# Give the system media notification a direct deep link to the full-screen player.
if "import android.app.PendingIntent" not in svc:
    svc = svc.replace("package ru.fadis.music\n", "package ru.fadis.music\n\nimport android.app.PendingIntent\nimport android.content.Intent\n", 1)
if "DefaultMediaNotificationProvider" not in svc:
    svc = svc.replace(
        "import androidx.media3.session.MediaSession\n",
        "import androidx.media3.session.MediaSession\nimport androidx.media3.session.DefaultMediaNotificationProvider\n",
        1
    )
old_session = "        mediaSession = MediaSession.Builder(this, exoPlayer).build()"
new_session = """        val notificationIntent = Intent(this, MainActivity::class.java).apply {
            action = MainActivity.ACTION_OPEN_PLAYER
            flags = Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP
        }
        val sessionActivity = PendingIntent.getActivity(
            this, 1701, notificationIntent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
        val notificationProvider = DefaultMediaNotificationProvider.Builder(this)
            .setChannelId("fadis_music_playback")
            .setChannelName(R.string.fadis_media_notification_channel)
            .build()
            .apply { setSmallIcon(R.drawable.media3_notification_small_icon) }
        setMediaNotificationProvider(notificationProvider)
        mediaSession = MediaSession.Builder(this, exoPlayer)
            .setSessionActivity(sessionActivity)
            .build()"""
if old_session in svc:
    svc = svc.replace(old_session, new_session, 1)
elif "setSessionActivity(sessionActivity)" not in svc or "setMediaNotificationProvider(notificationProvider)" not in svc:
    raise SystemExit("MediaSession construction did not match expected baseline.")
service.write_text(svc)

# Deliver notification taps to Compose, including when the Activity already exists.
if "import android.content.Intent" not in act:
    act = act.replace("import android.content.ContextWrapper\n", "import android.content.ContextWrapper\nimport android.content.Intent\n", 1)

if "ACTION_OPEN_PLAYER" not in act:
    old_activity = """class MainActivity : ComponentActivity() {
override fun onCreate(savedInstanceState: Bundle?) {
super.onCreate(savedInstanceState)
window.statusBarColor = android.graphics.Color.rgb(16, 7, 12)
window.navigationBarColor = android.graphics.Color.rgb(23, 13, 19)
setContent { FadisMusicApp() }
}
}"""
    new_activity = """class MainActivity : ComponentActivity() {
    private val openPlayerFromNotification = androidx.compose.runtime.mutableStateOf(false)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.statusBarColor = android.graphics.Color.rgb(16, 7, 12)
        window.navigationBarColor = android.graphics.Color.rgb(23, 13, 19)
        openPlayerFromNotification.value = intent?.action == ACTION_OPEN_PLAYER
        setContent {
            FadisMusicApp(
                openPlayerFromNotification = openPlayerFromNotification.value,
                onNotificationPlayerOpened = { openPlayerFromNotification.value = false }
            )
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        if (intent.action == ACTION_OPEN_PLAYER) {
            openPlayerFromNotification.value = true
        }
    }

    companion object {
        const val ACTION_OPEN_PLAYER = "ru.fadis.music.action.OPEN_PLAYER"
    }
}"""
    if old_activity not in act:
        raise SystemExit("MainActivity entry point did not match expected baseline.")
    act = act.replace(old_activity, new_activity, 1)

old_app_sig = "private fun FadisMusicApp() {"
new_app_sig = """private fun FadisMusicApp(
    openPlayerFromNotification: Boolean = false,
    onNotificationPlayerOpened: () -> Unit = {}
) {"""
if old_app_sig in act:
    act = act.replace(old_app_sig, new_app_sig, 1)
elif "private fun FadisMusicApp(" not in act:
    raise SystemExit("FadisMusicApp declaration not found.")
old_content_call = "        FadisMusicContent(connectedController)"
new_content_call = """        FadisMusicContent(
            connectedController,
            openPlayerFromNotification,
            onNotificationPlayerOpened
        )"""
if old_content_call in act:
    act = act.replace(old_content_call, new_content_call, 1)
elif "onNotificationPlayerOpened" not in act:
    raise SystemExit("FadisMusicContent call site not found.")

old_content_sig = "private fun FadisMusicContent(player: Player) {"
new_content_sig = """private fun FadisMusicContent(
    player: Player,
    openPlayerFromNotification: Boolean = false,
    onNotificationPlayerOpened: () -> Unit = {}
) {"""
if old_content_sig in act:
    act = act.replace(old_content_sig, new_content_sig, 1)
elif "private fun FadisMusicContent(" not in act:
    raise SystemExit("FadisMusicContent declaration not found.")

anchor = "var playerOpen by remember { mutableStateOf(false) }"
effect = """var playerOpen by remember { mutableStateOf(false) }

LaunchedEffect(openPlayerFromNotification) {
    if (openPlayerFromNotification) {
        playerOpen = true
        onNotificationPlayerOpened()
    }
}"""
if anchor in act:
    act = act.replace(anchor, effect, 1)
elif "LaunchedEffect(openPlayerFromNotification)" not in act:
    raise SystemExit("playerOpen state anchor not found.")
activity.write_text(act)

# Add a dedicated media channel name without replacing existing app strings.
strings_path = BASE / "app/src/main/res/values/strings.xml"
strings_path.parent.mkdir(parents=True, exist_ok=True)
ET.register_namespace("android", "http://schemas.android.com/apk/res/android")
if strings_path.exists():
    stree = ET.parse(strings_path)
    sroot = stree.getroot()
else:
    sroot = ET.Element("resources")
if not any(node.tag == "string" and node.get("name") == "fadis_media_notification_channel" for node in sroot):
    node = ET.SubElement(sroot, "string", {"name": "fadis_media_notification_channel"})
    node.text = "FADIS MUSIC · Управление воспроизведением"
stree = ET.ElementTree(sroot)
stree.write(strings_path, encoding="utf-8", xml_declaration=True)

# Branded monochrome controls: Android/Samsung still owns the system notification layout.
drawable = BASE / "app/src/main/res/drawable"
drawable.mkdir(parents=True, exist_ok=True)
vectors = {
"media3_notification_small_icon.xml": """<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="24dp" android:height="24dp" android:viewportWidth="24" android:viewportHeight="24"><path android:fillColor="#FFFFFFFF" android:pathData="M12,2A10,10 0,1 0,12 22A10,10 0,1 0,12 2M10,7L17,12L10,17Z"/></vector>""",
"media3_icon_play.xml": """<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="24dp" android:height="24dp" android:viewportWidth="24" android:viewportHeight="24"><path android:fillColor="#FFFFFFFF" android:pathData="M8,5L20,12L8,19Z"/></vector>""",
"media3_icon_pause.xml": """<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="24dp" android:height="24dp" android:viewportWidth="24" android:viewportHeight="24"><path android:fillColor="#FFFFFFFF" android:pathData="M6,5H10V19H6Z M14,5H18V19H14Z"/></vector>""",
"media3_icon_previous.xml": """<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="24dp" android:height="24dp" android:viewportWidth="24" android:viewportHeight="24"><path android:fillColor="#FFFFFFFF" android:pathData="M6,5H8V19H6Z M19,5L9,12L19,19Z"/></vector>""",
"media3_icon_next.xml": """<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="24dp" android:height="24dp" android:viewportWidth="24" android:viewportHeight="24"><path android:fillColor="#FFFFFFFF" android:pathData="M16,5H18V19H16Z M5,5L15,12L5,19Z"/></vector>"""
}
for name, content in vectors.items():
    (drawable / name).write_text(content)

# Ensure the notification provider remains attached to the existing playback service.
mtree = ET.parse(manifest)
mroot = mtree.getroot()
app = mroot.find("application")
if app is None:
    raise SystemExit("Manifest application node missing.")
ns = "{http://schemas.android.com/apk/res/android}"
svc_node = next((x for x in app.findall("service") if x.get(ns + "name") in (".MusicPlaybackService", "ru.fadis.music.MusicPlaybackService")), None)
if svc_node is None:
    raise SystemExit("MusicPlaybackService manifest entry not found.")
if svc_node.get(ns + "exported") == "false":
    raise SystemExit("MusicPlaybackService is not externally bindable; inspect service manifest before changing.")
mtree.write(manifest, encoding="utf-8", xml_declaration=True)

# Bump version only after all transformations have succeeded.
g = g.replace("versionCode = 24", "versionCode = 25", 1)
g = g.replace('versionName = "1.7.0"', 'versionName = "1.8.0"', 1)
gradle.write_text(g)

checks = {
    "notification deep link": "setSessionActivity(sessionActivity)" in svc,
    "branded notification provider": "setMediaNotificationProvider(notificationProvider)" in svc and "media3_notification_small_icon" in svc,
    "notification tap opens full player": "ACTION_OPEN_PLAYER" in act and "LaunchedEffect(openPlayerFromNotification)" in act and "playerOpen = true" in act,
    "singleTop intent handling": "override fun onNewIntent(intent: Intent)" in act and "FLAG_ACTIVITY_SINGLE_TOP" in svc,
    "brand media action icons": all((drawable / name).exists() for name in vectors),
    "notification channel": "fadis_media_notification_channel" in strings_path.read_text(),
    "version": 'versionName = "1.8.0"' in g and "versionCode = 25" in g
}
for name, ok in checks.items():
    print(f"{name}: {'OK' if ok else 'MISSING'}")
if not all(checks.values()):
    raise SystemExit("FADIS MUSIC 1.8.0 notification feature validation failed.")
print("FADIS MUSIC 1.8.0 notification deep-link and branded controls patch applied.")
