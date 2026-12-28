from pathlib import Path
import xml.etree.ElementTree as ET

BASE = Path("extracted")
SRC = BASE / "app/src/main/java/ru/fadis/music/MainActivity.kt"
GRADLE = BASE / "app/build.gradle.kts"
src = SRC.read_text()
src = "\n".join(line.rstrip() for line in src.splitlines()) + "\n"
gradle = GRADLE.read_text()

def require(text, label):
    if text not in src:
        raise SystemExit(f"Missing Kotlin anchor: {label}")

def add_import(line, anchor="import android.Manifest"):
    global src
    if line not in src:
        require(anchor, "import anchor")
        src = src.replace(anchor, anchor + "\n" + line, 1)

# Audio effects and backup support.
add_import("import android.media.audiofx.BassBoost")
add_import("import android.media.audiofx.Virtualizer")
add_import("import org.json.JSONArray")
add_import("import org.json.JSONObject")
add_import("import android.appwidget.AppWidgetManager")

# Add folder metadata to the track model.
old_track = """val uri: Uri,
val duration: Long
)"""
new_track = """val uri: Uri,
val duration: Long,
val folder: String = ""
)"""
require(old_track, "Track model")
src = src.replace(old_track, new_track, 1)

# Query a stable folder column across Android versions.
old_collection = """val collection = MediaStore.Audio.Media.EXTERNAL_CONTENT_URI
    val projection = arrayOf("""
new_collection = """val collection = MediaStore.Audio.Media.EXTERNAL_CONTENT_URI
    val folderColumn = if (Build.VERSION.SDK_INT >= 29) MediaStore.MediaColumns.RELATIVE_PATH else MediaStore.Audio.Media.DATA
    val projection = arrayOf("""
require(old_collection, "MediaStore collection")
src = src.replace(old_collection, new_collection, 1)
old_duration = """        MediaStore.Audio.Media.DURATION
    )"""
new_duration = """        MediaStore.Audio.Media.DURATION,
        folderColumn
    )"""
require(old_duration, "MediaStore projection")
src = src.replace(old_duration, new_duration, 1)
old_index = """        val durationIndex = cursor.getColumnIndexOrThrow(MediaStore.Audio.Media.DURATION)
        while (cursor.moveToNext()) {"""
new_index = """        val durationIndex = cursor.getColumnIndexOrThrow(MediaStore.Audio.Media.DURATION)
        val folderIndex = cursor.getColumnIndexOrThrow(folderColumn)
        while (cursor.moveToNext()) {"""
require(old_index, "folder cursor index")
src = src.replace(old_index, new_index, 1)
old_track_build = """                uri = uri,
                duration = cursor.getLong(durationIndex)
            )"""
new_track_build = """                uri = uri,
                duration = cursor.getLong(durationIndex),
                folder = (cursor.getString(folderIndex) ?: "").let { raw ->
                    if (raw.endsWith("/")) raw.trimEnd('/') else raw.substringBeforeLast('/', "Без папки")
                }.ifBlank { "Без папки" }
            )"""
require(old_track_build, "Track folder assignment")
src = src.replace(old_track_build, new_track_build, 1)

# Add folder grouping to library.
src = src.replace('listOf("Все", "Избранное", "История", "Альбомы")',
                  'listOf("Все", "Избранное", "История", "Альбомы", "Папки")', 1)
src = src.replace('if (filter == "Альбомы") {\n        filteredTracks.groupBy { it.album.ifBlank { "Без альбома" } }',
                  'if (filter == "Альбомы" || filter == "Папки") {\n        filteredTracks.groupBy { if (filter == "Папки") it.folder else it.album.ifBlank { "Без альбома" } }', 1)
src = src.replace('Text("$album · ${albumTracks.size} тр."',
                  'Text("$album · ${albumTracks.size} тр."',
                  1)

# Persist EQ values and add optional bass boost / virtualizer controls.
old_band_update = """bandValues = bandValues.toMutableList().also { it[index] = value }
                            try {"""
new_band_update = """bandValues = bandValues.toMutableList().also { it[index] = value }
                            playerPrefs.edit().putFloat("eq_band_$index", value).apply()
                            try {"""
require(old_band_update, "EQ value persistence")
src = src.replace(old_band_update, new_band_update, 1)

state_anchor = "var sleepTimerMinutes by remember { mutableIntStateOf(0) }"
require(state_anchor, "sleep timer state")
extra_state = """
var bassBoostStrength by remember(playerPrefs) {
    mutableIntStateOf(playerPrefs.getInt("bass_boost_strength", 0).coerceIn(0, 1000))
}
var virtualizerStrength by remember(playerPrefs) {
    mutableIntStateOf(playerPrefs.getInt("virtualizer_strength", 0).coerceIn(0, 1000))
}
var bassBoostEffect by remember { mutableStateOf<BassBoost?>(null) }
var virtualizerEffect by remember { mutableStateOf<Virtualizer?>(null) }
"""
if "var bassBoostStrength by remember" not in src:
    src = src.replace(state_anchor, state_anchor + extra_state, 1)

# Create/release device audio effects per active ExoPlayer audio session.
timer_end = """LaunchedEffect(sleepTimerMinutes) {
    if (sleepTimerMinutes > 0) {
        delay(sleepTimerMinutes * 60_000L)
        player.pause()
        message = "Таймер сна завершён"
        sleepTimerMinutes = 0
    }
}
"""
require(timer_end, "sleep timer effect")
effect_block = """
LaunchedEffect(audioSessionId) {
    try { bassBoostEffect?.release() } catch (_: Exception) {}
    try { virtualizerEffect?.release() } catch (_: Exception) {}
    bassBoostEffect = null
    virtualizerEffect = null
    if (audioSessionId != 0) {
        try {
            bassBoostEffect = BassBoost(0, audioSessionId).also {
                it.enabled = true
                it.setStrength(bassBoostStrength.toShort())
            }
        } catch (_: Exception) {
            message = "Bass Boost недоступен на этом устройстве"
        }
        try {
            virtualizerEffect = Virtualizer(0, audioSessionId).also {
                it.enabled = true
                it.setStrength(virtualizerStrength.toShort())
            }
        } catch (_: Exception) {
            message = "Объёмное звучание недоступно на этом устройстве"
        }
    }
}
DisposableEffect(Unit) {
    onDispose {
        try { bassBoostEffect?.release() } catch (_: Exception) {}
        try { virtualizerEffect?.release() } catch (_: Exception) {}
    }
}
"""
if "LaunchedEffect(audioSessionId) {\n    try { bassBoostEffect" not in src:
    src = src.replace(timer_end, timer_end + effect_block, 1)

# Export/import JSON backups with strict allowlists.
backup_anchor = "val hostActivity = remember(context) { context.findActivity() }"
require(backup_anchor, "backup launcher insertion")
backup_block = """
val exportBackupLauncher = rememberLauncherForActivityResult(
    ActivityResultContracts.CreateDocument("application/json")
) { uri ->
    if (uri != null) {
        try {
            val root = JSONObject()
            val state = JSONObject()
            playerPrefs.all.forEach { (key, value) ->
                state.put(key, if (value is Set<*>) JSONArray(value.toList()) else value)
            }
            val metadata = JSONObject()
            context.getSharedPreferences("track_metadata", Context.MODE_PRIVATE).all.forEach { (key, value) ->
                if (value is String) metadata.put(key, value)
            }
            root.put("format", "FADIS_MUSIC_BACKUP_1")
            root.put("player_state", state)
            root.put("track_metadata", metadata)
            context.contentResolver.openOutputStream(uri)?.bufferedWriter()?.use { it.write(root.toString(2)) }
                ?: throw IllegalStateException("Не удалось открыть файл для записи")
            message = "Резервная копия сохранена"
        } catch (error: Exception) {
            message = "Ошибка экспорта: ${error.message ?: "неизвестная ошибка"}"
        }
    }
}
val importBackupLauncher = rememberLauncherForActivityResult(
    ActivityResultContracts.OpenDocument()
) { uri ->
    if (uri != null) {
        try {
            val raw = context.contentResolver.openInputStream(uri)?.bufferedReader()?.use { it.readText() }
                ?: throw IllegalStateException("Не удалось открыть файл")
            require(raw.length <= 1_000_000) { "Файл резервной копии слишком большой" }
            val root = JSONObject(raw)
            require(root.optString("format") == "FADIS_MUSIC_BACKUP_1") { "Неподдерживаемый формат резервной копии" }
            val state = root.optJSONObject("player_state") ?: JSONObject()
            val edit = playerPrefs.edit()
            val allowedBooleans = setOf("shuffle", "sort_by_title", "light_music", "strobe")
            val allowedInts = setOf("repeat_mode", "bass_boost_strength", "virtualizer_strength")
            val allowedLongs = setOf("last_track_id")
            val allowedStrings = setOf("history_ids")
            state.keys().forEach { key ->
                val value = state.opt(key)
                when {
                    key in allowedBooleans && value is Boolean -> edit.putBoolean(key, value)
                    key in allowedInts && value is Number -> edit.putInt(key, value.toInt())
                    key in allowedLongs && value is Number -> edit.putLong(key, value.toLong())
                    key in allowedStrings && value is String -> edit.putString(key, value)
                    key == "favorites" && value is JSONArray -> {
                        val set = buildSet { for (i in 0 until value.length()) add(value.optString(i)) }
                        edit.putStringSet("favorites", set)
                    }
                    key.matches(Regex("eq_band_\\\\d+")) && value is Number ->
                        edit.putFloat(key, value.toFloat().coerceIn(-1f, 1f))
                }
            }
            edit.apply()
            val metadata = root.optJSONObject("track_metadata")
            if (metadata != null) {
                val metadataEdit = context.getSharedPreferences("track_metadata", Context.MODE_PRIVATE).edit()
                metadata.keys().forEach { key ->
                    if (key.matches(Regex("\\\\d+_(title|artist|album|year)"))) {
                        val value = metadata.optString(key, "")
                        if (value.length <= 512) metadataEdit.putString(key, value)
                    }
                }
                metadataEdit.apply()
            }
            shuffle = playerPrefs.getBoolean("shuffle", shuffle)
            repeatMode = playerPrefs.getInt("repeat_mode", repeatMode).coerceIn(Player.REPEAT_MODE_OFF, Player.REPEAT_MODE_ALL)
            sortByTitle = playerPrefs.getBoolean("sort_by_title", sortByTitle)
            lightMusic = playerPrefs.getBoolean("light_music", lightMusic)
            strobe = playerPrefs.getBoolean("strobe", strobe)
            bassBoostStrength = playerPrefs.getInt("bass_boost_strength", bassBoostStrength).coerceIn(0, 1000)
            virtualizerStrength = playerPrefs.getInt("virtualizer_strength", virtualizerStrength).coerceIn(0, 1000)
            bandValues = bandValues.mapIndexed { index, _ -> playerPrefs.getFloat("eq_band_$index", 0f).coerceIn(-1f, 1f) }
            try { bassBoostEffect?.setStrength(bassBoostStrength.toShort()) } catch (_: Exception) {}
            try { virtualizerEffect?.setStrength(virtualizerStrength.toShort()) } catch (_: Exception) {}
            val activeEq = equalizer
            if (activeEq != null) bandValues.forEachIndexed { index, value ->
                if (index < activeEq.numberOfBands.toInt()) {
                    val range = activeEq.bandLevelRange
                    val rawLevel = range[0] + ((value + 1f) / 2f) * (range[1] - range[0])
                    activeEq.setBandLevel(index.toShort(), rawLevel.toInt().coerceIn(range[0].toInt(), range[1].toInt()).toShort())
                }
            }
            historyTrackIds = playerPrefs.getString("history_ids", "").orEmpty()
                .split(",").mapNotNull { it.toLongOrNull() }.distinct().take(100)
            favoriteTrackIds = playerPrefs.getStringSet("favorites", emptySet()).orEmpty()
                .mapNotNull { it.toLongOrNull() }.toSet()
            player.shuffleModeEnabled = shuffle
            player.repeatMode = repeatMode
            message = "Настройки восстановлены. Обнови список треков кнопкой обновления."
        } catch (error: Exception) {
            message = "Ошибка импорта: ${error.message ?: "неверный файл"}"
        }
    }
}
"""
if "val exportBackupLauncher =" not in src:
    src = src.replace(backup_anchor, backup_block + "\n" + backup_anchor, 1)

# Add callbacks to SettingsPage call.
call_end = """                    sleepMinutes = sleepTimerMinutes,
                    onSleepTimer = { sleepTimerMinutes = it }
                )"""
require(call_end, "settings page callback end")
src = src.replace(
    call_end,
    """                    sleepMinutes = sleepTimerMinutes,
                    onSleepTimer = { sleepTimerMinutes = it },
                    bassBoost = bassBoostStrength,
                    virtualizer = virtualizerStrength,
                    onBassBoost = { value ->
                        bassBoostStrength = value
                        playerPrefs.edit().putInt("bass_boost_strength", value).apply()
                        try { bassBoostEffect?.setStrength(value.toShort()) } catch (_: Exception) {
                            message = "Не удалось изменить Bass Boost"
                        }
                    },
                    onVirtualizer = { value ->
                        virtualizerStrength = value
                        playerPrefs.edit().putInt("virtualizer_strength", value).apply()
                        try { virtualizerEffect?.setStrength(value.toShort()) } catch (_: Exception) {
                            message = "Не удалось изменить объёмное звучание"
                        }
                    },
                    onExportBackup = { exportBackupLauncher.launch("FADIS-MUSIC-settings.json") },
                    onImportBackup = { importBackupLauncher.launch(arrayOf("application/json", "text/json")) }
                )""",
    1
)

# Extend SettingsPage parameters and UI.
old_settings = """sleepMinutes: Int,
onSleepTimer: (Int) -> Unit
) {"""
new_settings = """sleepMinutes: Int,
onSleepTimer: (Int) -> Unit,
bassBoost: Int,
virtualizer: Int,
onBassBoost: (Int) -> Unit,
onVirtualizer: (Int) -> Unit,
onExportBackup: () -> Unit,
onImportBackup: () -> Unit
) {"""
require(old_settings, "SettingsPage signature")
src = src.replace(old_settings, new_settings, 1)
sleep_ui = """Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
    listOf(0, 15, 30, 45, 60).forEach { minutes ->
        FilterChip(selected = sleepMinutes == minutes, onClick = { onSleepTimer(minutes) },
            label = { Text(if (minutes == 0) "Выкл." else "$minutes мин", color = Color.White, fontSize = 11.sp) },
            colors = FilterChipDefaults.filterChipColors(
                selectedContainerColor = Color(0xFF9F1D42), containerColor = Color(0xFF26121B)))
    }
}
"""
require(sleep_ui, "sleep timer UI")
audio_ui = """
HorizontalDivider(Modifier.padding(vertical = 10.dp))
Text("Улучшение звучания", color = Color.White, fontWeight = FontWeight.Bold)
Text("Bass Boost · усиление низких частот", color = Color(0xFFD8C5CC), fontSize = 12.sp)
Slider(value = bassBoost.toFloat(), onValueChange = { onBassBoost(it.toInt()) },
    valueRange = 0f..1000f, colors = SliderDefaults.colors(thumbColor = Color.White, activeTrackColor = Color(0xFFFF5579)))
Text("Объёмное звучание", color = Color(0xFFD8C5CC), fontSize = 12.sp)
Slider(value = virtualizer.toFloat(), onValueChange = { onVirtualizer(it.toInt()) },
    valueRange = 0f..1000f, colors = SliderDefaults.colors(thumbColor = Color.White, activeTrackColor = Color(0xFFFF5579)))
HorizontalDivider(Modifier.padding(vertical = 10.dp))
Text("Резервная копия", color = Color.White, fontWeight = FontWeight.Bold)
Text("Экспорт и восстановление избранного, истории, эквалайзера и настроек плеера.", color = Color(0xFFD8C5CC), fontSize = 12.sp)
Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
    Button(onClick = onExportBackup, colors = ButtonDefaults.buttonColors(containerColor = Color(0xFF9F1D42))) {
        Text("Экспорт")
    }
    OutlinedButton(onClick = onImportBackup) {
        Text("Импорт", color = Color.White)
    }
}
"""
src = src.replace(sleep_ui, sleep_ui + audio_ui, 1)

# Add three visualizer scenes as additional audio-reactive geometry.
scene_anchor = "drawCircle(ringBrush, baseRadius * 0.92f, center, style = Stroke(width = 3f))"
require(scene_anchor, "visualizer scene drawing")
scene_drawing = """
                when (mode) {
                    "Спектр" -> {
                        val count = 64
                        val gap = size.width * 0.004f
                        val barWidth = (size.width - gap * (count - 1)) / count
                        for (i in 0 until count) {
                            val level = safeSpectrum[(i * safeSpectrum.size / count).coerceIn(0, safeSpectrum.lastIndex)]
                            val h = size.height * (0.08f + level * 0.30f)
                            val x = i * (barWidth + gap)
                            drawRoundRect(
                                brush = Brush.verticalGradient(listOf(Color.White, bassColor, highColor)),
                                topLeft = androidx.compose.ui.geometry.Offset(x, size.height * 0.82f - h),
                                size = androidx.compose.ui.geometry.Size(barWidth, h),
                                cornerRadius = androidx.compose.ui.geometry.CornerRadius(barWidth / 2f)
                            )
                        }
                    }
                    "Волны" -> {
                        for (layer in 0..3) {
                            val wave = Path()
                            for (i in 0..120) {
                                val x = size.width * i / 120f
                                val sample = safeSpectrum[(i * safeSpectrum.size / 121).coerceIn(0, safeSpectrum.lastIndex)]
                                val y = size.height * (0.50f + layer * 0.075f) +
                                    kotlin.math.sin(i / 120f * Math.PI * 5.0 + phase * 6.28f + layer).toFloat() *
                                    size.height * (0.035f + sample * 0.10f)
                                if (i == 0) wave.moveTo(x, y) else wave.lineTo(x, y)
                            }
                            drawPath(wave, palette[(layer * 2).coerceIn(0, palette.lastIndex)].copy(alpha = 0.72f),
                                style = Stroke(width = 3f + mids * 4f))
                        }
                    }
                    else -> {
                        for (orbit in 0..4) {
                            val orbitRadius = baseRadius * (1.45f + orbit * 0.20f + energy * 0.08f)
                            drawCircle(
                                color = palette[orbit].copy(alpha = 0.20f + energy * 0.12f),
                                radius = orbitRadius,
                                center = center,
                                style = Stroke(width = 2f + energy * 2f)
                            )
                            val angle = phase * Math.PI * 2.0 + orbit * 1.256
                            val dot = androidx.compose.ui.geometry.Offset(
                                center.x + kotlin.math.cos(angle).toFloat() * orbitRadius,
                                center.y + kotlin.math.sin(angle).toFloat() * orbitRadius
                            )
                            drawCircle(palette[orbit], 5f + energy * 7f, dot)
                        }
                    }
                }
"""
src = src.replace(scene_anchor, scene_anchor + scene_drawing, 1)

# Scene selector.
scene_ui_anchor = """            Column(Modifier.align(Alignment.BottomCenter).fillMaxWidth().padding(horizontal = 18.dp, vertical = 22.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {"""
scene_ui_new = """            Column(Modifier.align(Alignment.BottomCenter).fillMaxWidth().padding(horizontal = 18.dp, vertical = 22.dp)) {
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(7.dp)) {
                    listOf("Кольцо", "Спектр", "Волны").forEach { scene ->
                        FilterChip(selected = mode == scene, onClick = { onModeChange(scene) },
                            label = { Text(scene, color = Color.White, fontSize = 11.sp) },
                            colors = FilterChipDefaults.filterChipColors(
                                selectedContainerColor = Color(0xFF9F1D42), containerColor = Color(0x6626111B)))
                    }
                }
                Row(verticalAlignment = Alignment.CenterVertically) {"""
require(scene_ui_anchor, "visualizer scene selector anchor")
src = src.replace(scene_ui_anchor, scene_ui_new, 1)

# App widget provider and resources.
widget = BASE / "app/src/main/java/ru/fadis/music/FadisMusicWidgetProvider.kt"
widget.parent.mkdir(parents=True, exist_ok=True)
widget.write_text("""package ru.fadis.music

import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.widget.RemoteViews
import androidx.core.content.ContextCompat
import androidx.media3.session.MediaController
import androidx.media3.session.SessionToken

class FadisMusicWidgetProvider : AppWidgetProvider() {
    override fun onUpdate(context: Context, manager: AppWidgetManager, ids: IntArray) {
        ids.forEach { updateWidget(context, manager, it) }
    }

    override fun onReceive(context: Context, intent: Intent) {
        super.onReceive(context, intent)
        if (intent.action == ACTION_TOGGLE) {
            val token = SessionToken(context, ComponentName(context, MusicPlaybackService::class.java))
            val future = MediaController.Builder(context, token).buildAsync()
            future.addListener({
                try {
                    val controller = future.get()
                    if (controller.isPlaying) controller.pause() else controller.play()
                } catch (_: Exception) {
                    // The app may not have an active playback session yet.
                } finally {
                    MediaController.releaseFuture(future)
                }
            }, ContextCompat.getMainExecutor(context))
        }
    }

    companion object {
        const val ACTION_TOGGLE = "ru.fadis.music.widget.TOGGLE"
        private fun updateWidget(context: Context, manager: AppWidgetManager, id: Int) {
            val views = RemoteViews(context.packageName, R.layout.fadis_music_widget)
            val openIntent = Intent(context, MainActivity::class.java).apply {
                flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP
            }
            val openPending = PendingIntent.getActivity(
                context, id, openIntent,
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
            )
            val toggleIntent = Intent(context, FadisMusicWidgetProvider::class.java).setAction(ACTION_TOGGLE)
            val togglePending = PendingIntent.getBroadcast(
                context, id + 10000, toggleIntent,
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
            )
            views.setOnClickPendingIntent(R.id.widget_open, openPending)
            views.setOnClickPendingIntent(R.id.widget_play_pause, togglePending)
            manager.updateAppWidget(id, views)
        }
    }
}
""")

layout = BASE / "app/src/main/res/layout/fadis_music_widget.xml"
layout.parent.mkdir(parents=True, exist_ok=True)
layout.write_text("""<?xml version="1.0" encoding="utf-8"?>
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="horizontal"
    android:gravity="center_vertical"
    android:padding="12dp"
    android:background="@drawable/fadis_widget_background">
    <LinearLayout
        android:id="@+id/widget_open"
        android:layout_width="0dp"
        android:layout_height="match_parent"
        android:layout_weight="1"
        android:orientation="vertical"
        android:gravity="center_vertical">
        <TextView
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:text="FADIS MUSIC"
            android:textColor="#FFFFFFFF"
            android:textStyle="bold"
            android:textSize="16sp" />
        <TextView
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:text="Твоя музыка. Твой ритм."
            android:textColor="#FFE8EDF1"
            android:textSize="11sp" />
    </LinearLayout>
    <ImageButton
        android:id="@+id/widget_play_pause"
        android:layout_width="52dp"
        android:layout_height="52dp"
        android:background="@drawable/fadis_widget_button"
        android:src="@android:drawable/ic_media_play"
        android:contentDescription="Play или Pause"
        android:tint="#FFFFFFFF" />
</LinearLayout>
""")

drawable = BASE / "app/src/main/res/drawable/fadis_widget_background.xml"
drawable.parent.mkdir(parents=True, exist_ok=True)
drawable.write_text("""<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <corners android:radius="20dp" />
    <gradient android:angle="0" android:startColor="#FFE92855" android:centerColor="#FF431426" android:endColor="#FF1B0D14" />
    <stroke android:width="1dp" android:color="#FFFFA8BC" />
</shape>
""")
button_drawable = BASE / "app/src/main/res/drawable/fadis_widget_button.xml"
button_drawable.write_text("""<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="oval">
    <solid android:color="#FF9F1D42" />
    <stroke android:width="1dp" android:color="#FFFFD5DF" />
</shape>
""")
widget_info = BASE / "app/src/main/res/xml/fadis_music_widget_info.xml"
widget_info.parent.mkdir(parents=True, exist_ok=True)
widget_info.write_text("""<?xml version="1.0" encoding="utf-8"?>
<appwidget-provider xmlns:android="http://schemas.android.com/apk/res/android"
    android:minWidth="250dp"
    android:minHeight="72dp"
    android:updatePeriodMillis="0"
    android:initialLayout="@layout/fadis_music_widget"
    android:resizeMode="horizontal|vertical"
    android:widgetCategory="home_screen" />
""")

# Register the widget receiver without overwriting existing manifest entries.
manifest = BASE / "app/src/main/AndroidManifest.xml"
if not manifest.exists():
    raise SystemExit("AndroidManifest.xml not found.")
ET.register_namespace("android", "http://schemas.android.com/apk/res/android")
tree = ET.parse(manifest)
root = tree.getroot()
app = root.find("application")
if app is None:
    raise SystemExit("Manifest application node not found.")
android_ns = "{http://schemas.android.com/apk/res/android}"
receiver_name = ".FadisMusicWidgetProvider"
existing = next((node for node in app.findall("receiver") if node.get(android_ns + "name") == receiver_name), None)
if existing is None:
    receiver = ET.SubElement(app, "receiver", {
        android_ns + "name": receiver_name,
        android_ns + "exported": "false"
    })
    filt = ET.SubElement(receiver, "intent-filter")
    ET.SubElement(filt, "action", {android_ns + "name": "android.appwidget.action.APPWIDGET_UPDATE"})
    ET.SubElement(receiver, "meta-data", {
        android_ns + "name": "android.appwidget.provider",
        android_ns + "resource": "@xml/fadis_music_widget_info"
    })
tree.write(manifest, encoding="utf-8", xml_declaration=True)

# Version metadata.
if 'versionName = "1.6.0"' not in gradle or "versionCode = 23" not in gradle:
    raise SystemExit("Expected 1.6.0 / code 23 baseline not found.")
gradle = gradle.replace("versionCode = 23", "versionCode = 24", 1)
gradle = gradle.replace('versionName = "1.6.0"', 'versionName = "1.7.0"', 1)

checks = {
    "folder metadata": "folderColumn" in src and "folder = " in src,
    "folder grouping": 'filter == "Папки"' in src,
    "Bass Boost": "BassBoost(0, audioSessionId)" in src,
    "Virtualizer": "Virtualizer(0, audioSessionId)" in src,
    "backup export/import": "exportBackupLauncher" in src and "importBackupLauncher" in src,
    "three visualizer scenes": 'listOf("Кольцо", "Спектр", "Волны")' in src,
    "widget source": widget.exists() and "ACTION_TOGGLE" in widget.read_text(),
    "widget manifest": receiver_name in manifest.read_text(),
    "version": 'versionName = "1.7.0"' in gradle and "versionCode = 24" in gradle,
}
for name, ok in checks.items():
    print(f"{name}: {'OK' if ok else 'MISSING'}")
if not all(checks.values()):
    raise SystemExit("FADIS MUSIC 1.7.0 feature validation failed.")

SRC.write_text(src)
GRADLE.write_text(gradle)
print("FADIS MUSIC 1.7.0 extended features applied.")
