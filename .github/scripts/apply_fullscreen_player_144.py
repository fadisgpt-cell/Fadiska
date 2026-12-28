from pathlib import Path
import re

root = Path("extracted/app/src/main/java/ru/fadis/music")
activity = root / "MainActivity.kt"
gradle = Path("extracted/app/build.gradle.kts")
src = activity.read_text()

# Persist the last selected track and playback-related settings.
if "import android.media.AudioManager" not in src:
    src = src.replace("import android.media.audiofx.Equalizer", "import android.media.AudioManager\nimport android.media.audiofx.Equalizer", 1)

content_anchor = 'private fun FadisMusicContent(player: Player) {\nval context = androidx.compose.ui.platform.LocalContext.current\n'
if content_anchor not in src:
    raise SystemExit("FadisMusicContent context declaration not found.")
src = src.replace(content_anchor, content_anchor + 'val playerPrefs = remember(context) { context.getSharedPreferences("player_state", Context.MODE_PRIVATE) }\n', 1)

replacements = {
    "var shuffle by remember { mutableStateOf(false) }": 'var shuffle by remember(playerPrefs) { mutableStateOf(playerPrefs.getBoolean("shuffle", false)) }',
    "var repeatMode by remember { mutableIntStateOf(Player.REPEAT_MODE_OFF) }": 'var repeatMode by remember(playerPrefs) { mutableIntStateOf(playerPrefs.getInt("repeat_mode", Player.REPEAT_MODE_OFF).coerceIn(Player.REPEAT_MODE_OFF, Player.REPEAT_MODE_ALL)) }',
    "var sortByTitle by remember { mutableStateOf(false) }": 'var sortByTitle by remember(playerPrefs) { mutableStateOf(playerPrefs.getBoolean("sort_by_title", false)) }',
    "var lightMusic by remember { mutableStateOf(true) }": 'var lightMusic by remember(playerPrefs) { mutableStateOf(playerPrefs.getBoolean("light_music", true)) }',
    "var strobe by remember { mutableStateOf(false) }": 'var strobe by remember(playerPrefs) { mutableStateOf(playerPrefs.getBoolean("strobe", false)) }',
}
for old, new in replacements.items():
    if old not in src:
        raise SystemExit("Expected state declaration missing: " + old)
    src = src.replace(old, new, 1)

# Restore the last selected local track after the library scan; prepare but never auto-play.
pattern = r'    message = "Найдено треков:.*?\n}\s*\n\nval permissionLauncher'
replacement = '''    message = "Библиотека загружена: " + tracks.size
    player.shuffleModeEnabled = shuffle
    player.repeatMode = repeatMode
    if (player.mediaItemCount == 0) {
        val savedId = playerPrefs.getLong("last_track_id", -1L)
        val savedTrack = tracks.firstOrNull { it.id == savedId }
        if (savedTrack != null) {
            player.setMediaItem(
                MediaItem.Builder()
                    .setMediaId(savedTrack.id.toString())
                    .setUri(savedTrack.uri)
                    .setMediaMetadata(MediaMetadata.Builder().setTitle(savedTrack.title).setArtist(savedTrack.artist).build())
                    .build()
            )
            player.prepare()
            player.pause()
            currentTrack = savedTrack
            currentStation = null
            duration = savedTrack.duration.coerceAtLeast(0L)
            position = 0L
            message = "Восстановлен последний трек. Нажмите Play"
        }
    }
}

val permissionLauncher'''
src, n = re.subn(pattern, replacement, src, count=1)
if n != 1:
    raise SystemExit("Could not insert last-track restore into scanMusic.")

anchor = "LaunchedEffect(player, isPlaying, currentTrack) {\n"
if anchor not in src:
    raise SystemExit("Player polling effect not found.")
src = src.replace(anchor, '''LaunchedEffect(playerPrefs, shuffle, repeatMode, sortByTitle, lightMusic, strobe) {
    playerPrefs.edit()
        .putBoolean("shuffle", shuffle)
        .putInt("repeat_mode", repeatMode)
        .putBoolean("sort_by_title", sortByTitle)
        .putBoolean("light_music", lightMusic)
        .putBoolean("strobe", strobe)
        .apply()
}
LaunchedEffect(player, currentTrack) {
    currentTrack?.let { playerPrefs.edit().putLong("last_track_id", it.id).apply() }
}
LaunchedEffect(bandValues) {
    if (bandValues.isNotEmpty()) {
        val editor = playerPrefs.edit()
        bandValues.forEachIndexed { index, value -> editor.putFloat("eq_band_$index", value) }
        editor.apply()
    }
}
LaunchedEffect(player, isPlaying, currentTrack) {
''', 1)

# Restore saved EQ values and apply them to the new audio session.
old = '''            bandValues = List(count) { 0f }
            eq.enabled = true
            equalizer = eq'''
new = '''            bandValues = List(count) { index -> playerPrefs.getFloat("eq_band_$index", 0f).coerceIn(-1f, 1f) }
            eq.enabled = true
            bandValues.forEachIndexed { index, value ->
                val range = eq.bandLevelRange
                val raw = range[0] + ((value + 1f) / 2f) * (range[1] - range[0])
                eq.setBandLevel(index.toShort(), raw.toInt().coerceIn(range[0].toInt(), range[1].toInt()).toShort())
            }
            equalizer = eq'''
if old not in src:
    raise SystemExit("EQ initialization anchor not found.")
src = src.replace(old, new, 1)

start = src.index("@Composable\nprivate fun PlaybackDialog(")
end = src.index("\n\n/**\n * Converts Android Visualizer", start)
new_player = r'''@Composable
private fun PlaybackDialog(
    title: String, subtitle: String, player: Player, position: Long, duration: Long,
    shuffle: Boolean, repeatMode: Int, lightMusic: Boolean, strobe: Boolean,
    visualLevel: Float, spectrum: List<Float>, canSeek: Boolean,
    onPositionChange: (Long) -> Unit, onShuffle: () -> Unit, onRepeat: () -> Unit,
    onEdit: () -> Unit, onDetails: () -> Unit, onClose: () -> Unit
) {
    val context = androidx.compose.ui.platform.LocalContext.current
    val prefs = remember(context) { context.getSharedPreferences("player_state", Context.MODE_PRIVATE) }
    val audio = remember(context) { context.getSystemService(Context.AUDIO_SERVICE) as AudioManager }
    val maxVolume = remember(audio) { audio.getStreamMaxVolume(AudioManager.STREAM_MUSIC).coerceAtLeast(1) }
    var volume by remember(audio) { mutableFloatStateOf(audio.getStreamVolume(AudioManager.STREAM_MUSIC).toFloat()) }
    var sliderPosition by remember { mutableFloatStateOf(position.toFloat()) }
    var dragging by remember { mutableStateOf(false) }
    var speedLabel by remember { mutableStateOf("1×") }
    var queueOpen by remember { mutableStateOf(false) }
    val mediaId = player.currentMediaItem?.mediaId.orEmpty()
    var favorite by remember(mediaId) {
        mutableStateOf(prefs.getStringSet("favorites", emptySet())?.contains(mediaId) == true)
    }
    val canSwitch = player.mediaItemCount > 1
    val activeIndex = player.currentMediaItemIndex

    LaunchedEffect(position, dragging) {
        if (!dragging) sliderPosition = position.toFloat()
    }
    LaunchedEffect(Unit) {
        volume = audio.getStreamVolume(AudioManager.STREAM_MUSIC).toFloat()
    }

    Dialog(
        onDismissRequest = onClose,
        properties = DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = false)
    ) {
        Box(
            Modifier.fillMaxSize().background(
                Brush.verticalGradient(listOf(Color(0xFF65142D), Color(0xFF28111D), Color(0xFF100B12), Color(0xFF421328)))
            )
        ) {
            Canvas(Modifier.fillMaxSize()) {
                val energy = (spectrum.maxOrNull() ?: 0.05f).coerceIn(0.03f, 1f)
                val center = androidx.compose.ui.geometry.Offset(size.width / 2f, size.height * 0.38f)
                val radius = size.width * (0.65f + energy * 0.10f)
                drawCircle(
                    Brush.radialGradient(listOf(Color(0xFFFF315F).copy(alpha = 0.16f + energy * 0.18f), Color.Transparent), center, radius),
                    radius, center
                )
            }
            Column(
                Modifier.fillMaxSize().statusBarsPadding().navigationBarsPadding().padding(horizontal = 20.dp, vertical = 7.dp),
                horizontalAlignment = Alignment.CenterHorizontally
            ) {
                Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                    IconButton(onClick = onClose) {
                        Icon(Icons.Default.KeyboardArrowDown, "Свернуть", tint = Color.White, modifier = Modifier.size(34.dp))
                    }
                    Column(Modifier.weight(1f), horizontalAlignment = Alignment.CenterHorizontally) {
                        Text("FADIS MUSIC", color = Color.White, fontSize = 14.sp, fontWeight = FontWeight.Black, letterSpacing = 2.sp)
                        Text("СЕЙЧАС ИГРАЕТ", color = Color(0xFFFFA9BC), fontSize = 9.sp, letterSpacing = 1.8.sp)
                    }
                    IconButton(onClick = { queueOpen = true }, enabled = canSwitch) {
                        Icon(Icons.Default.QueueMusic, "Очередь", tint = if (canSwitch) Color.White else Color.Gray)
                    }
                }
                Spacer(Modifier.weight(0.35f))
                Box(Modifier.fillMaxWidth().aspectRatio(1f).padding(horizontal = 24.dp), contentAlignment = Alignment.Center) {
                    Canvas(Modifier.fillMaxSize()) {
                        val c = androidx.compose.ui.geometry.Offset(size.width / 2f, size.height / 2f)
                        val r = size.minDimension * 0.47f
                        drawCircle(Brush.radialGradient(listOf(Color(0xFFFFD7E0), Color(0xFFE92B58), Color(0xFF4A1025)), c, r), r, c)
                        drawCircle(Color(0xFFFFF0F4).copy(alpha = 0.8f), r * 0.91f, c, style = Stroke(size.minDimension * 0.012f))
                        drawCircle(Color(0xFF2A0B18).copy(alpha = 0.75f), r * 0.77f, c, style = Stroke(size.minDimension * 0.018f))
                        drawCircle(Color(0xFFFFA5B9).copy(alpha = 0.4f), r * 0.61f, c, style = Stroke(size.minDimension * 0.009f))
                        drawCircle(Color(0xFF3A1021), r * 0.27f, c)
                        drawCircle(Color(0xFFFFDCE4), r * 0.11f, c)
                        drawCircle(Color(0xFFE52B57), r * 0.055f, c)
                    }
                    Icon(Icons.Default.Album, null, tint = Color.White.copy(alpha = 0.12f), modifier = Modifier.size(74.dp))
                }
                Spacer(Modifier.weight(0.28f))
                Text(title.ifBlank { "Без названия" }, color = Color.White, fontSize = 22.sp,
                    fontWeight = FontWeight.ExtraBold, textAlign = androidx.compose.ui.text.style.TextAlign.Center,
                    maxLines = 2, lineHeight = 27.sp)
                Text(subtitle.ifBlank { "Неизвестный исполнитель" }, color = Color(0xFFD8C3CB),
                    fontSize = 14.sp, textAlign = androidx.compose.ui.text.style.TextAlign.Center, maxLines = 1)
                Spacer(Modifier.height(14.dp))
                Slider(
                    value = sliderPosition.coerceIn(0f, max(1f, duration.toFloat())),
                    onValueChange = { dragging = true; sliderPosition = it },
                    onValueChangeFinished = {
                        if (duration > 0L && (canSeek || player.isCurrentMediaItemSeekable)) {
                            val target = sliderPosition.toLong().coerceIn(0L, duration)
                            player.seekTo(target)
                            onPositionChange(target)
                        }
                        dragging = false
                    },
                    enabled = duration > 0L && (canSeek || player.isCurrentMediaItemSeekable),
                    valueRange = 0f..max(1f, duration.toFloat()),
                    colors = SliderDefaults.colors(thumbColor = Color.White, activeTrackColor = Color(0xFFFF5579), inactiveTrackColor = Color(0x66FFFFFF))
                )
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(formatTime(sliderPosition.toLong()), color = Color(0xFFD8C3CB), fontSize = 11.sp)
                    Text(formatTime(duration), color = Color(0xFFD8C3CB), fontSize = 11.sp)
                }
                Spacer(Modifier.height(7.dp))
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceEvenly, verticalAlignment = Alignment.CenterVertically) {
                    IconButton(onClick = onShuffle) {
                        Icon(Icons.Default.Shuffle, "Перемешать", tint = if (shuffle) Color(0xFFFF7F9D) else Color(0xFFD8C3CB))
                    }
                    IconButton(onClick = { if (canSwitch) player.seekToPreviousMediaItem() }, enabled = canSwitch) {
                        Icon(Icons.Default.SkipPrevious, "Назад", tint = Color.White, modifier = Modifier.size(38.dp))
                    }
                    Surface(shape = CircleShape, color = Color(0xFFE72B58),
                        border = androidx.compose.foundation.BorderStroke(2.dp, Color(0xFFFFC1CF)), shadowElevation = 14.dp) {
                        IconButton(onClick = { if (player.isPlaying) player.pause() else player.play() }, modifier = Modifier.size(68.dp)) {
                            Icon(if (player.isPlaying) Icons.Default.Pause else Icons.Default.PlayArrow,
                                "Play/Pause", tint = Color.White, modifier = Modifier.size(42.dp))
                        }
                    }
                    Box(Modifier.pointerInput(player) {
                        detectTapGestures(onPress = {
                            val released = withTimeoutOrNull(1500L) { tryAwaitRelease() }
                            if (released == null) {
                                speedLabel = "3×"
                                player.setPlaybackParameters(PlaybackParameters(3f))
                                try { tryAwaitRelease() } finally {
                                    player.setPlaybackParameters(PlaybackParameters(1f))
                                    speedLabel = "1×"
                                }
                            } else if (canSwitch) player.seekToNextMediaItem()
                        })
                    }.padding(8.dp)) {
                        Icon(Icons.Default.SkipNext, "Вперёд", tint = Color.White, modifier = Modifier.size(38.dp))
                    }
                    IconButton(onClick = onRepeat) {
                        Icon(if (repeatMode == Player.REPEAT_MODE_ONE) Icons.Default.RepeatOne else Icons.Default.Repeat,
                            "Повтор", tint = if (repeatMode == Player.REPEAT_MODE_OFF) Color(0xFFD8C3CB) else Color(0xFFFF7F9D))
                    }
                }
                Text("Удерживайте «Вперёд» для ускорения 3× · $speedLabel", color = Color(0xFFBFAAB3), fontSize = 10.sp)
                Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Default.VolumeDown, null, tint = Color(0xFFD8C3CB))
                    Slider(
                        value = volume.coerceIn(0f, maxVolume.toFloat()),
                        onValueChange = {
                            volume = it
                            audio.setStreamVolume(AudioManager.STREAM_MUSIC, it.toInt().coerceIn(0, maxVolume), 0)
                        },
                        valueRange = 0f..maxVolume.toFloat(), modifier = Modifier.weight(1f),
                        colors = SliderDefaults.colors(thumbColor = Color.White, activeTrackColor = Color(0xFFFF5579), inactiveTrackColor = Color(0x66FFFFFF))
                    )
                    Icon(Icons.Default.VolumeUp, null, tint = Color(0xFFD8C3CB))
                }
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                    IconButton(onClick = {
                        val saved = prefs.getStringSet("favorites", emptySet()).orEmpty().toMutableSet()
                        if (favorite) saved.remove(mediaId) else saved.add(mediaId)
                        prefs.edit().putStringSet("favorites", saved).apply()
                        favorite = !favorite
                    }) {
                        Icon(if (favorite) Icons.Default.Favorite else Icons.Default.FavoriteBorder, "Избранное",
                            tint = if (favorite) Color(0xFFFF6687) else Color(0xFFD8C3CB))
                    }
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        TextButton(onClick = onEdit) { Icon(Icons.Default.Edit, null, tint = Color(0xFFFFA7BA)); Text("Изменить", color = Color.White) }
                        TextButton(onClick = onDetails) { Icon(Icons.Default.Info, null, tint = Color(0xFFFFA7BA)); Text("Сведения", color = Color.White) }
                    }
                    Spacer(Modifier.width(42.dp))
                }
                Spacer(Modifier.height(2.dp))
            }
        }
    }

    if (queueOpen) {
        AlertDialog(
            onDismissRequest = { queueOpen = false },
            title = { Text("Очередь воспроизведения") },
            text = {
                LazyColumn(Modifier.heightIn(max = 420.dp)) {
                    items((0 until player.mediaItemCount).toList()) { index ->
                        val item = player.getMediaItemAt(index)
                        val itemTitle = item.mediaMetadata.title?.toString().orEmpty().ifBlank { item.mediaId }
                        Row(Modifier.fillMaxWidth().clickable {
                            player.seekTo(index, 0L)
                            queueOpen = false
                        }.padding(vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
                            Icon(if (index == activeIndex) Icons.Default.Equalizer else Icons.Default.MusicNote,
                                null, tint = if (index == activeIndex) Color(0xFFE72B58) else Color.Gray)
                            Spacer(Modifier.width(10.dp))
                            Text(itemTitle, maxLines = 2, color = if (index == activeIndex) Color(0xFFE72B58) else MaterialTheme.colorScheme.onSurface)
                        }
                    }
                }
            },
            confirmButton = { TextButton(onClick = { queueOpen = false }) { Text("Закрыть") } }
        )
    }
}
'''
src = src[:start] + new_player + src[end:]

g = gradle.read_text()
if 'versionName = "1.4.3"' not in g or 'versionCode = 14' not in g:
    raise SystemExit("Expected source baseline 1.4.3 / code 14 not found.")
g = g.replace("versionCode = 14", "versionCode = 15", 1).replace('versionName = "1.4.3"', 'versionName = "1.4.4"', 1)
activity.write_text(src)
gradle.write_text(g)

for token in [
    "DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = false)",
    "Очередь воспроизведения", "AudioManager.STREAM_MUSIC", 'putLong("last_track_id"',
    "Восстановлен последний трек. Нажмите Play", "Удерживайте «Вперёд» для ускорения 3×",
    "Icons.Default.SkipPrevious", "Icons.Default.SkipNext"
]:
    if token not in src:
        raise SystemExit("Missing feature: " + token)
if 'versionName = "1.4.4"' not in g or "versionCode = 15" not in g:
    raise SystemExit("Version verification failed.")
print("FADIS MUSIC 1.4.4 patch applied.")
