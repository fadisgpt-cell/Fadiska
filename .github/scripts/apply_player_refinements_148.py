from pathlib import Path

root = Path("extracted/app/src/main/java/ru/fadis/music")
activity = root / "MainActivity.kt"
gradle = Path("extracted/app/build.gradle.kts")
src = activity.read_text()
g = gradle.read_text()

if 'versionName = "1.4.7"' not in g or "versionCode = 18" not in g:
    raise SystemExit("Expected 1.4.7 / code 18 baseline; refusing unsafe patch.")

# Spectral-flux onset detection across the full FFT spectrum.
anchor = 'var spectrum by remember { mutableStateOf(List(32) { 0.04f }) }'
if anchor not in src or "var beatCounter by remember" in src:
    raise SystemExit("Unexpected spectrum state; refusing duplicate or unsafe edit.")
src = src.replace(anchor, anchor + '\nvar beatCounter by remember { mutableIntStateOf(0) }', 1)
src = src.replace(
    "DisposableEffect(audioSessionId, hasRecordPermission) {",
    "DisposableEffect(audioSessionId, hasRecordPermission, player.currentMediaItem?.mediaId) {", 1
)
old = """    if (hasRecordPermission && MusicPlaybackService.currentAudioSessionId != 0) {
        try {
            val capture = Visualizer(audioSessionId)"""
new = """    if (hasRecordPermission && MusicPlaybackService.currentAudioSessionId != 0) {
        try {
            var previousMagnitudes = FloatArray(0)
            var fluxAverage = 0.025f
            var lastBeatNanos = 0L
            val capture = Visualizer(audioSessionId)"""
if old not in src:
    raise SystemExit("Visualizer initialization anchor not found.")
src = src.replace(old, new, 1)
old = """                    // Fast attack and slower release keep the display responsive without jitter.
                    spectrum = smoothSpectrum(spectrum, nextSpectrum)"""
new = """                    // Detect musical onsets from positive spectral changes across all bands.
                    val binCount = (fft.size / 2).coerceAtLeast(2)
                    val magnitudes = FloatArray(binCount)
                    var totalMagnitude = 0f
                    for (bin in 1 until binCount) {
                        val real = fft[bin * 2].toInt()
                        val imaginary = fft[bin * 2 + 1].toInt()
                        val magnitude = kotlin.math.sqrt((real * real + imaginary * imaginary).toFloat())
                        magnitudes[bin] = magnitude
                        totalMagnitude += magnitude
                    }
                    if (previousMagnitudes.size == magnitudes.size && totalMagnitude > 1f) {
                        var positiveFlux = 0f
                        for (bin in 2 until binCount) {
                            val increase = magnitudes[bin] - previousMagnitudes[bin]
                            if (increase > 0f) positiveFlux += increase
                        }
                        val normalizedFlux = (positiveFlux / (totalMagnitude + 1f)).coerceIn(0f, 1f)
                        val threshold = max(0.028f, fluxAverage * 1.65f + 0.012f)
                        val now = System.nanoTime()
                        if (normalizedFlux > threshold && now - lastBeatNanos >= 185_000_000L) {
                            lastBeatNanos = now
                            beatCounter += 1
                        }
                        fluxAverage = fluxAverage * 0.94f + normalizedFlux * 0.06f
                    }
                    previousMagnitudes = magnitudes
                    // Fast attack and slower release keep the spectrum display responsive.
                    spectrum = smoothSpectrum(spectrum, nextSpectrum)"""
if old not in src:
    raise SystemExit("FFT callback anchor not found.")
src = src.replace(old, new, 1)

# Move the existing bottom mini-player from HomeDashboard to the root layout.
home_start = src.index("private fun HomeDashboard(")
mini_start = src.find("""        Surface(
            modifier = Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 7.dp),""", home_start)
home_end = src.find("\n\n    }\n}\n\n\n@Composable\nprivate fun HomeMenuCard", mini_start)
if mini_start < 0 or home_end < 0:
    raise SystemExit("HomeDashboard mini-player block boundaries not found.")
src = src[:mini_start] + src[home_end:]

nav = '        NavigationBar(containerColor = Color(0xFF170D13), contentColor = Color(0xFFFFEAF0)) {'
if src.count(nav) != 1:
    raise SystemExit("Bottom navigation anchor not unique.")
root_player = """        MiniPlayer(
            title = currentTrack?.title ?: currentStation?.name.orEmpty(),
            subtitle = currentTrack?.artist ?: if (currentStation != null) "Интернет-радио" else "Выбери трек для воспроизведения",
            playing = isPlaying,
            onToggle = { if (currentTrack != null || currentStation != null) { if (player.isPlaying) player.pause() else player.play() } },
            onOpen = { if (currentTrack != null || currentStation != null) playerOpen = true }
        )
"""
src = src.replace(nav, root_player + nav, 1)

old_mini = """Row(
Modifier.fillMaxWidth().background(Brush.horizontalGradient(listOf(Color(0xFF3B1020), Color(0xFF1B1017), Color(0xFF541326)))).clickable { onOpen() }.padding(horizontal = 12.dp, vertical = 7.dp),
verticalAlignment = Alignment.CenterVertically
) {
Icon(Icons.Default.MusicNote, null, tint = Color(0xFFB51F38))
Column(Modifier.weight(1f).padding(horizontal = 9.dp)) {
Text(title, fontWeight = FontWeight.SemiBold, maxLines = 1, color = Color(0xFFF7F3F5))
Text(subtitle, fontSize = 11.sp, color = Color(0xFFF7F3F5), maxLines = 1)
}
IconButton(onClick = onToggle) {
Icon(if (playing) Icons.Default.Pause else Icons.Default.PlayArrow, "Воспроизведение")
}
}"""
new_mini = """Surface(
    modifier = Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 6.dp).clickable { onOpen() },
    shape = RoundedCornerShape(18.dp), color = Color.Transparent,
    border = androidx.compose.foundation.BorderStroke(1.dp, Color(0x99FF587B))
) {
    Row(
        Modifier.background(Brush.horizontalGradient(listOf(Color(0xEE491326), Color(0xF01B1017), Color(0xEE3A1426))))
            .padding(horizontal = 12.dp, vertical = 7.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Icon(Icons.Default.Album, null, tint = Color(0xFFFF7893), modifier = Modifier.size(27.dp))
        Column(Modifier.weight(1f).padding(horizontal = 9.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(title.ifBlank { "Ничего не играет" }, fontWeight = FontWeight.SemiBold, maxLines = 1,
                overflow = TextOverflow.Ellipsis, color = Color(0xFFF7F3F5))
            Text(subtitle, fontSize = 11.sp, color = Color(0xFFBEB2B8), maxLines = 1,
                overflow = TextOverflow.Ellipsis)
        }
        IconButton(onClick = onToggle, enabled = title.isNotBlank()) {
            Icon(if (playing) Icons.Default.Pause else Icons.Default.PlayArrow, "Воспроизведение",
                tint = if (title.isNotBlank()) Color.White else Color(0xFFBEB2B8))
        }
    }
}"""
if old_mini not in src:
    raise SystemExit("MiniPlayer composable baseline not found.")
src = src.replace(old_mini, new_mini, 1)

call = """            spectrum = spectrum,
            canSeek = canSeek,"""
if call not in src:
    raise SystemExit("PlaybackDialog call anchor not found.")
src = src.replace(call, """            spectrum = spectrum,
            beatCounter = beatCounter,
            canSeek = canSeek,""", 1)
sig = "    visualLevel: Float, spectrum: List<Float>, canSeek: Boolean,"
if sig not in src:
    raise SystemExit("PlaybackDialog signature anchor not found.")
src = src.replace(sig, "    visualLevel: Float, spectrum: List<Float>, beatCounter: Int, canSeek: Boolean,", 1)

state = """    val animatedSeekPosition by animateFloatAsState(
        targetValue = sliderPosition.coerceIn(0f, max(1f, duration.toFloat())),"""
if state not in src:
    raise SystemExit("Player animation state anchor not found.")
src = src.replace(state, """    val beatScale = remember { androidx.compose.animation.core.Animatable(1f) }
    LaunchedEffect(beatCounter) {
        if (beatCounter > 0) {
            beatScale.snapTo(1f)
            beatScale.animateTo(1.19f, animationSpec = tween(durationMillis = 58))
            beatScale.animateTo(1f, animationSpec = tween(durationMillis = 205))
        }
    }
    val animatedSeekPosition by animateFloatAsState(
        targetValue = sliderPosition.coerceIn(0f, max(1f, duration.toFloat())),""", 1)

old_disc = """                    Canvas(Modifier.fillMaxSize().graphicsLayer {
                        rotationZ = discRotation
                        val bassPulse = ((animatedBass - 0.06f) / 0.94f).coerceIn(0f, 1f)
                        val scale = 1f + kotlin.math.sqrt(bassPulse) * 0.22f
                        scaleX = scale
                        scaleY = scale
                    }) {"""
new_disc = """                    Canvas(Modifier.fillMaxSize().graphicsLayer {
                        rotationZ = discRotation
                        scaleX = beatScale.value
                        scaleY = beatScale.value
                    }) {"""
if old_disc not in src:
    raise SystemExit("Bass-reactive disc transform anchor not found.")
src = src.replace(old_disc, new_disc, 1)
old_center = '                    Icon(Icons.Default.Album, null, tint = Color.White.copy(alpha = 0.12f), modifier = Modifier.size(74.dp))'
new_center = """                    Text(
                        "RW",
                        modifier = Modifier.graphicsLayer {
                            rotationZ = discRotation
                            scaleX = beatScale.value
                            scaleY = beatScale.value
                        },
                        color = Color(0xFFFFF3F6), fontSize = 21.sp,
                        fontWeight = FontWeight.Black, letterSpacing = 1.5.sp
                    )"""
if old_center not in src:
    raise SystemExit("Center album icon anchor not found.")
src = src.replace(old_center, new_center, 1)

checks = {
    "spectral flux": "normalizedFlux = (positiveFlux / (totalMagnitude + 1f))" in src,
    "adaptive threshold": "fluxAverage * 1.65f + 0.012f" in src,
    "cooldown": "185_000_000L" in src,
    "global mini-player": root_player.strip() in src,
    "RW rotates": '"RW"' in src and "rotationZ = discRotation" in src and "scaleX = beatScale.value" in src,
    "no bass-driven disc scale": "val bassPulse = ((animatedBass - 0.06f)" not in src,
    "beat counter wired": "beatCounter = beatCounter" in src,
}
for name, ok in checks.items():
    print(f"{name}: {'OK' if ok else 'MISSING'}")
if not all(checks.values()):
    raise SystemExit("FADIS MUSIC 1.4.8 validation failed.")
activity.write_text(src)
g = g.replace("versionCode = 18", "versionCode = 19", 1)
g = g.replace('versionName = "1.4.7"', 'versionName = "1.4.8"', 1)
if "versionCode = 19" not in g or 'versionName = "1.4.8"' not in g:
    raise SystemExit("Could not set version 1.4.8 / code 19.")
gradle.write_text(g)
print("Applied FADIS MUSIC 1.4.8: beat detection, rotating RW, and persistent mini-player across tabs.")
