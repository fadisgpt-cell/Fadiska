from pathlib import Path
import re

root = Path("extracted/app/src/main/java/ru/fadis/music")
activity = root / "MainActivity.kt"
gradle = Path("extracted/app/build.gradle.kts")
src = activity.read_text()
src = "\n".join(line.rstrip() for line in src.splitlines()) + "\n"
g = gradle.read_text()

def require(old, label):
    if old not in src:
        raise SystemExit(f"Missing patch anchor: {label}")

# Fix 1.5.1 compile regression: BackHandler referenced visualizerOpen before its declaration.
start = src.find("val hostActivity = remember(context)")
if start < 0:
    raise SystemExit("BackHandler block not found.")
end = src.find("\n\n\nvar visualizerOpen", start)
if end < 0:
    raise SystemExit("Could not locate visualizer state after BackHandler.")
back_block = src[start:end].rstrip()
src = src[:start] + src[end + 3:]
visualizer_decl = "var visualizerOpen by remember { mutableStateOf(false) }"
require(visualizer_decl, "visualizer state")
if "val hostActivity = remember(context)" not in src:
    src = src.replace(visualizer_decl, visualizer_decl + "\n\n" + back_block, 1)

# Add persistent favorites/history and sleep timer state.
state_anchor = visualizer_decl
extra_state = """
var favoriteTrackIds by remember(playerPrefs) {
    mutableStateOf(playerPrefs.getStringSet("favorites", emptySet()).orEmpty()
        .mapNotNull { it.toLongOrNull() }.toSet())
}
var historyTrackIds by remember(playerPrefs) {
    mutableStateOf(playerPrefs.getString("history_ids", "").orEmpty()
        .split(",").mapNotNull { it.toLongOrNull() }.distinct().take(100))
}
var sleepTimerMinutes by remember { mutableIntStateOf(0) }
"""
if "var favoriteTrackIds by remember" not in src:
    src = src.replace(state_anchor, state_anchor + extra_state, 1)

# Persist history when a track is selected.
play_anchor = "currentTrack = track\n                        currentStation = null"
require(play_anchor, "track selection")
src = src.replace(
    play_anchor,
    """currentTrack = track
                        currentStation = null
                        historyTrackIds = (listOf(track.id) + historyTrackIds.filterNot { it == track.id }).take(100)
                        playerPrefs.edit().putString("history_ids", historyTrackIds.joinToString(",")).apply()""",
    1
)

# Persist favorites from the library and add search/filter/grouping controls.
call_anchor = """onDetails = { details = it }
                )"""
require(call_anchor, "TrackLibrary call end")
src = src.replace(
    call_anchor,
    """onDetails = { details = it },
                    favoriteTrackIds = favoriteTrackIds,
                    historyTrackIds = historyTrackIds,
                    onToggleFavorite = { track ->
                        val next = favoriteTrackIds.toMutableSet()
                        if (!next.add(track.id)) next.remove(track.id)
                        favoriteTrackIds = next
                        playerPrefs.edit().putStringSet("favorites", next.map { it.toString() }.toSet()).apply()
                    }
                )""",
    1
)

# Add sleep timer countdown.
timer_anchor = "val audioPermission = if (Build.VERSION.SDK_INT >= 33)"
require(timer_anchor, "audio permission block")
if "LaunchedEffect(sleepTimerMinutes)" not in src:
    src = src.replace(
        timer_anchor,
        """LaunchedEffect(sleepTimerMinutes) {
    if (sleepTimerMinutes > 0) {
        delay(sleepTimerMinutes * 60_000L)
        player.pause()
        message = "Таймер сна завершён"
        sleepTimerMinutes = 0
    }
}

""" + timer_anchor,
        1
    )

# Add EQ preset and sleep timer controls to SettingsPage.
settings_call = """                    onBandChange = { index, value ->
                        val eq = equalizer"""
require(settings_call, "settings callback")
settings_call_end = """                    }
                )
                else -> AboutPage()"""
require(settings_call_end, "settings callback end")
src = src.replace(
    settings_call_end,
    """                    },
                    onPreset = { preset ->
                        val values = when (preset) {
                            "Басы" -> listOf(0.85f, 0.65f, 0.35f, 0.10f, 0f, -0.05f, 0f, 0.05f, 0.10f, 0.10f)
                            "Вокал" -> listOf(-0.15f, -0.05f, 0.10f, 0.35f, 0.55f, 0.45f, 0.20f, 0.05f, 0f, -0.05f)
                            "Поп" -> listOf(0.35f, 0.25f, 0.05f, -0.10f, -0.05f, 0.15f, 0.35f, 0.40f, 0.35f, 0.25f)
                            else -> List(bandValues.size) { 0f }
                        }
                        values.take(bandValues.size).forEachIndexed { index, value ->
                            val eq = equalizer
                            if (eq != null && index < eq.numberOfBands.toInt()) {
                                bandValues = bandValues.toMutableList().also { it[index] = value }
                                try {
                                    val range = eq.bandLevelRange
                                    val raw = range[0] + ((value + 1f) / 2f) * (range[1] - range[0])
                                    eq.setBandLevel(index.toShort(), raw.toInt().coerceIn(range[0].toInt(), range[1].toInt()).toShort())
                                } catch (_: Exception) {
                                    message = "Не удалось применить пресет эквалайзера"
                                }
                            }
                        }
                    },
                    sleepMinutes = sleepTimerMinutes,
                    onSleepTimer = { sleepTimerMinutes = it }
                )
                else -> AboutPage()""",
    1
)

# Extend TrackLibrary signature.
old_sig = """onEdit: (Track) -> Unit,
onDetails: (Track) -> Unit
) {"""
new_sig = """onEdit: (Track) -> Unit,
onDetails: (Track) -> Unit,
favoriteTrackIds: Set<Long>,
historyTrackIds: List<Long>,
onToggleFavorite: (Track) -> Unit
) {"""
require(old_sig, "TrackLibrary signature")
src = src.replace(old_sig, new_sig, 1)

# Replace the library list with searchable favorites/history/album views.
old_list = """if (tracks.isEmpty()) {
Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
Text("Музыка не найдена.\\nПроверь разрешение на аудиофайлы.", color = Color(0xFFF7F3F5))
}
} else {
LazyColumn(verticalArrangement = Arrangement.spacedBy(7.dp), contentPadding = PaddingValues(bottom = 10.dp)) {
items(tracks, key = { it.id }) { track ->
Row(
Modifier.fillMaxWidth()
.background(if (current?.id == track.id) Color(0xFF351321) else Color(0xFF1A1016), RoundedCornerShape(13.dp))
.clickable { onPlay(track) }
.padding(start = 11.dp, end = 3.dp, top = 7.dp, bottom = 7.dp),
verticalAlignment = Alignment.CenterVertically
) {
Icon(Icons.Default.MusicNote, null, tint = Color(0xFFB51F38), modifier = Modifier.size(27.dp))
Column(Modifier.weight(1f).padding(horizontal = 9.dp)) {
Text(track.title, color = Color(0xFFF7F3F5), fontSize = 15.sp, fontWeight = FontWeight.Bold, maxLines = 2, lineHeight = 18.sp)
Text(track.artist, color = Color(0xFFF7F3F5), fontSize = 13.sp, maxLines = 1)
}
IconButton(onClick = { onEdit(track) }) { Icon(Icons.Default.Edit, "Изменить") }
IconButton(onClick = { onDetails(track) }) { Icon(Icons.Default.Info, "Сведения") }
}
}
}
}"""
new_list = """var query by remember { mutableStateOf("") }
var filter by remember { mutableStateOf("Все") }
val filteredTracks = tracks.filter { track ->
    val matchesQuery = query.isBlank() || listOf(track.title, track.artist, track.album)
        .any { it.contains(query, ignoreCase = true) }
    val matchesFilter = when (filter) {
        "Избранное" -> track.id in favoriteTrackIds
        "История" -> track.id in historyTrackIds
        else -> true
    }
    matchesQuery && matchesFilter
}
OutlinedTextField(
    value = query, onValueChange = { query = it },
    modifier = Modifier.fillMaxWidth().padding(top = 8.dp, bottom = 5.dp),
    singleLine = true, placeholder = { Text("Поиск по названию, исполнителю, альбому") },
    leadingIcon = { Icon(Icons.Default.Search, null) },
    colors = OutlinedTextFieldDefaults.colors(
        focusedTextColor = Color.White, unfocusedTextColor = Color.White,
        focusedBorderColor = Color(0xFFFF5579), unfocusedBorderColor = Color(0x66FFFFFF),
        cursorColor = Color.White
    )
)
Row(horizontalArrangement = Arrangement.spacedBy(6.dp), modifier = Modifier.fillMaxWidth()) {
    listOf("Все", "Избранное", "История", "Альбомы").forEach { item ->
        FilterChip(
            selected = filter == item, onClick = { filter = item },
            label = { Text(item, color = Color.White, fontSize = 11.sp) },
            colors = FilterChipDefaults.filterChipColors(
                selectedContainerColor = Color(0xFF9F1D42),
                containerColor = Color(0xFF26121B)
            )
        )
    }
}
if (tracks.isEmpty()) {
Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
Text("Музыка не найдена.\\nПроверь разрешение на аудиофайлы.", color = Color(0xFFF7F3F5))
}
} else if (filteredTracks.isEmpty()) {
    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
        Text("Ничего не найдено", color = Color(0xFFF7F3F5))
    }
} else {
LazyColumn(verticalArrangement = Arrangement.spacedBy(7.dp), contentPadding = PaddingValues(bottom = 10.dp)) {
    if (filter == "Альбомы") {
        filteredTracks.groupBy { it.album.ifBlank { "Без альбома" } }.toSortedMap().forEach { (album, albumTracks) ->
            item(key = "album:$album") {
                Text("$album · ${albumTracks.size} тр.", color = Color(0xFFFF9DB2),
                    fontWeight = FontWeight.Bold, modifier = Modifier.fillMaxWidth().padding(top = 10.dp, bottom = 3.dp))
            }
            items(albumTracks, key = { it.id }) { track ->
                TrackLibraryRow(track, current, track.id in favoriteTrackIds, onPlay, onEdit, onDetails, onToggleFavorite)
            }
        }
    } else {
        items(
            if (filter == "История") filteredTracks.sortedBy { historyTrackIds.indexOf(it.id).let { i -> if (i < 0) Int.MAX_VALUE else i } }
            else filteredTracks,
            key = { it.id }
        ) { track ->
            TrackLibraryRow(track, current, track.id in favoriteTrackIds, onPlay, onEdit, onDetails, onToggleFavorite)
        }
    }
}
}"""
require(old_list, "TrackLibrary list body")
src = src.replace(old_list, new_list, 1)

# Insert reusable track row before RadioPage.
radio_marker = "@Composable\nprivate fun RadioPage("
row_fn = """@Composable
private fun TrackLibraryRow(
    track: Track,
    current: Track?,
    favorite: Boolean,
    onPlay: (Track) -> Unit,
    onEdit: (Track) -> Unit,
    onDetails: (Track) -> Unit,
    onToggleFavorite: (Track) -> Unit
) {
    Row(
        Modifier.fillMaxWidth()
            .background(if (current?.id == track.id) Color(0xFF351321) else Color(0xFF1A1016), RoundedCornerShape(13.dp))
            .clickable { onPlay(track) }
            .padding(start = 11.dp, end = 3.dp, top = 7.dp, bottom = 7.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Icon(Icons.Default.MusicNote, null, tint = Color(0xFFB51F38), modifier = Modifier.size(27.dp))
        Column(Modifier.weight(1f).padding(horizontal = 9.dp)) {
            Text(track.title, color = Color.White, fontSize = 15.sp, fontWeight = FontWeight.Bold, maxLines = 2)
            Text(track.artist + " · " + track.album, color = Color(0xFFD8C5CC), fontSize = 11.sp, maxLines = 1)
        }
        IconButton(onClick = { onToggleFavorite(track) }) {
            Icon(if (favorite) Icons.Default.Favorite else Icons.Default.FavoriteBorder,
                "Избранное", tint = if (favorite) Color(0xFFFF5579) else Color.White)
        }
        IconButton(onClick = { onEdit(track) }) { Icon(Icons.Default.Edit, "Изменить", tint = Color.White) }
        IconButton(onClick = { onDetails(track) }) { Icon(Icons.Default.Info, "Сведения", tint = Color.White) }
    }
}

"""
if "private fun TrackLibraryRow(" not in src:
    require(radio_marker, "RadioPage declaration")
    src = src.replace(radio_marker, row_fn + radio_marker, 1)

# SettingsPage signature and controls.
old_settings_sig = """equalizerReady: Boolean,
onBandChange: (Int, Float) -> Unit
) {"""
new_settings_sig = """equalizerReady: Boolean,
onBandChange: (Int, Float) -> Unit,
onPreset: (String) -> Unit,
sleepMinutes: Int,
onSleepTimer: (Int) -> Unit
) {"""
require(old_settings_sig, "SettingsPage signature")
src = src.replace(old_settings_sig, new_settings_sig, 1)
settings_insert = """Text(if (equalizerReady) "Эквалайзер · ${bands.size} полос" else "Запусти воспроизведение, чтобы активировать эквалайзер",
color = Color(0xFFF7F3F5), fontSize = 12.sp)
"""
require(settings_insert, "SettingsPage EQ heading")
src = src.replace(
    settings_insert,
    settings_insert + """Text("Готовые режимы", color = Color.White, fontWeight = FontWeight.Bold, modifier = Modifier.padding(top = 10.dp))
Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
    listOf("Ровный", "Басы", "Вокал", "Поп").forEach { preset ->
        FilterChip(selected = false, onClick = { onPreset(preset) },
            label = { Text(preset, color = Color.White, fontSize = 11.sp) },
            colors = FilterChipDefaults.filterChipColors(containerColor = Color(0xFF26121B)))
    }
}
HorizontalDivider(Modifier.padding(vertical = 10.dp))
Text("Таймер сна", color = Color.White, fontWeight = FontWeight.Bold)
Text(if (sleepMinutes > 0) "Остановит воспроизведение через $sleepMinutes мин." else "Отключён",
    color = Color(0xFFD8C5CC), fontSize = 12.sp)
Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
    listOf(0, 15, 30, 45, 60).forEach { minutes ->
        FilterChip(selected = sleepMinutes == minutes, onClick = { onSleepTimer(minutes) },
            label = { Text(if (minutes == 0) "Выкл." else "$minutes мин", color = Color.White, fontSize = 11.sp) },
            colors = FilterChipDefaults.filterChipColors(
                selectedContainerColor = Color(0xFF9F1D42), containerColor = Color(0xFF26121B)))
    }
}
""",
    1
)

# Version bump.
if 'versionName = "1.5.1"' not in g or "versionCode = 22" not in g:
    raise SystemExit("Expected 1.5.1 baseline missing; refusing version bump.")
g = g.replace("versionCode = 22", "versionCode = 23", 1)
g = g.replace('versionName = "1.5.1"', 'versionName = "1.6.0"', 1)

# Static validation before writing.
checks = {
    "BackHandler declared after visualizer state": src.index("var visualizerOpen by remember") < src.index("BackHandler {"),
    "persistent favorites": "favoriteTrackIds" in src and 'putStringSet("favorites"' in src,
    "persistent listening history": 'putString("history_ids"' in src,
    "library search": 'placeholder = { Text("Поиск по названию' in src,
    "favorite/history filters": '"Избранное", "История", "Альбомы"' in src,
    "album grouping": 'groupBy { it.album.ifBlank { "Без альбома" } }' in src,
    "sleep timer": "LaunchedEffect(sleepTimerMinutes)" in src and "sleepMinutes = sleepTimerMinutes" in src,
    "EQ presets": 'listOf("Ровный", "Басы", "Вокал", "Поп")' in src,
    "version": 'versionName = "1.6.0"' in g and "versionCode = 23" in g,
}
for name, ok in checks.items():
    print(f"{name}: {'OK' if ok else 'MISSING'}")
if not all(checks.values()):
    raise SystemExit("FADIS MUSIC 1.6.0 patch validation failed.")

activity.write_text(src)
gradle.write_text(g)
print("FADIS MUSIC 1.6.0 feature pack applied.")
