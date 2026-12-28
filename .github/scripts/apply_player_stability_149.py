from pathlib import Path
root = Path("extracted/app/src/main/java/ru/fadis/music")
activity = root / "MainActivity.kt"
gradle = Path("extracted/app/build.gradle.kts")
src = activity.read_text()
g = gradle.read_text()
if 'versionName = "1.4.8"' not in g or "versionCode = 19" not in g:
    raise SystemExit("Expected 1.4.8 / code 19 baseline; refusing unsafe patch.")
beat_state = 'var beatCounter by remember { mutableIntStateOf(0) }'
if src.count(beat_state) != 1: raise SystemExit("Expected exactly one 1.4.8 beatCounter state.")
src = src.replace(beat_state + "\n", "", 1)
old_effect = "DisposableEffect(audioSessionId, hasRecordPermission, player.currentMediaItem?.mediaId) {"
if src.count(old_effect) != 1: raise SystemExit("Expected 1.4.8 track-keyed Visualizer effect.")
src = src.replace(old_effect, "DisposableEffect(audioSessionId, hasRecordPermission) {", 1)
old_import = "import android.media.audiofx.Visualizer\n"
if old_import not in src: raise SystemExit("Visualizer import not found.")
if "import android.os.Handler\n" not in src:
    src = src.replace(old_import, old_import + "import android.os.Handler\nimport android.os.Looper\n", 1)
old_setup = '''DisposableEffect(audioSessionId, hasRecordPermission) {
    var visualizer: Visualizer? = null
    if (hasRecordPermission && MusicPlaybackService.currentAudioSessionId != 0) {
        try {
            var previousMagnitudes = FloatArray(0)
            var fluxAverage = 0.025f
            var lastBeatNanos = 0L
            val capture = Visualizer(audioSessionId)'''
new_setup = '''DisposableEffect(audioSessionId, hasRecordPermission) {
    var visualizer: Visualizer? = null
    val mainHandler = Handler(Looper.getMainLooper())
    val callbackActive = java.util.concurrent.atomic.AtomicBoolean(true)
    if (hasRecordPermission && MusicPlaybackService.currentAudioSessionId != 0) {
        try {
            val capture = Visualizer(audioSessionId)'''
if old_setup not in src: raise SystemExit("Expected 1.4.8 Visualizer setup block not found.")
src = src.replace(old_setup, new_setup, 1)
old_fft = '''                    // Detect musical onsets from positive spectral changes across all bands.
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
                    spectrum = smoothSpectrum(spectrum, nextSpectrum)'''
new_fft = '''                    // Keep Compose state updates on the main thread; audio callbacks
                    // may arrive on a dedicated native thread and outlive disposal briefly.
                    mainHandler.post {
                        if (callbackActive.get()) {
                            spectrum = smoothSpectrum(spectrum, nextSpectrum)
                        }
                    }'''
if old_fft not in src: raise SystemExit("Expected 1.4.8 spectral-flux callback block not found.")
src = src.replace(old_fft, new_fft, 1)
old_dispose = '''    onDispose {
        try { visualizer?.enabled = false; visualizer?.release() } catch (_: Exception) {}
    }
}

MaterialTheme('''
new_dispose = '''    onDispose {
        callbackActive.set(false)
        try { visualizer?.enabled = false; visualizer?.release() } catch (_: Exception) {}
    }
}

MaterialTheme('''
if old_dispose not in src: raise SystemExit("Visualizer disposal anchor not found.")
src = src.replace(old_dispose, new_dispose, 1)
call = "            beatCounter = beatCounter,\n"
if src.count(call) != 1: raise SystemExit("Expected one PlaybackDialog beatCounter argument.")
src = src.replace(call, "", 1)
sig = "    visualLevel: Float, spectrum: List<Float>, beatCounter: Int, canSeek: Boolean,"
if src.count(sig) != 1: raise SystemExit("Expected one PlaybackDialog beatCounter parameter.")
src = src.replace(sig, "    visualLevel: Float, spectrum: List<Float>, canSeek: Boolean,", 1)
old_anim = '''    val beatScale = remember { androidx.compose.animation.core.Animatable(1f) }
    LaunchedEffect(beatCounter) {
        if (beatCounter > 0) {
            beatScale.snapTo(1f)
            beatScale.animateTo(1.19f, animationSpec = tween(durationMillis = 58))
            beatScale.animateTo(1f, animationSpec = tween(durationMillis = 205))
        }
    }
'''
if src.count(old_anim) != 1: raise SystemExit("Expected one beatScale animation block.")
src = src.replace(old_anim, "    val bassPulse = ((animatedBass - 0.06f) / 0.94f).coerceIn(0f, 1f)\n    val discScale = 1f + kotlin.math.sqrt(bassPulse) * 0.22f\n", 1)
old_canvas = '''                    Canvas(Modifier.fillMaxSize().graphicsLayer {
                        rotationZ = discRotation
                        scaleX = beatScale.value
                        scaleY = beatScale.value
                    }) {'''
new_canvas = '''                    Canvas(Modifier.fillMaxSize().graphicsLayer {
                        rotationZ = discRotation
                        scaleX = discScale
                        scaleY = discScale
                    }) {'''
if src.count(old_canvas) != 1: raise SystemExit("Expected one beat-scaled vinyl Canvas.")
src = src.replace(old_canvas, new_canvas, 1)
old_rw = '''                        modifier = Modifier.graphicsLayer {
                            rotationZ = discRotation
                            scaleX = beatScale.value
                            scaleY = beatScale.value
                        },'''
new_rw = '''                        modifier = Modifier.graphicsLayer {
                            rotationZ = discRotation
                            scaleX = discScale
                            scaleY = discScale
                        },'''
if src.count(old_rw) != 1: raise SystemExit("Expected rotating RW label transform.")
src = src.replace(old_rw, new_rw, 1)
listener_anchor = '''        override fun onIsPlayingChanged(playing: Boolean) { isPlaying = playing }

        override fun onMediaItemTransition'''
listener_replacement = '''        override fun onIsPlayingChanged(playing: Boolean) { isPlaying = playing }

        override fun onPlayerError(error: androidx.media3.common.PlaybackException) {
            isPlaying = false
            val detail = error.errorCodeName.ifBlank { error.message ?: "неизвестная ошибка" }
            message = "Ошибка воспроизведения: $detail"
            android.widget.Toast.makeText(context, message, android.widget.Toast.LENGTH_LONG).show()
        }

        override fun onMediaItemTransition'''
if src.count(listener_anchor) != 1: raise SystemExit("Player.Listener insertion anchor not unique.")
src = src.replace(listener_anchor, listener_replacement, 1)
checks = {
    "no experimental beat detector": "normalizedFlux" not in src and "beatCounter" not in src and "beatScale" not in src,
    "bass response restored": "val discScale = 1f + kotlin.math.sqrt(bassPulse) * 0.22f" in src,
    "RW retained and rotates": '"RW"' in src and "rotationZ = discRotation" in src,
    "RW follows bass scale": "scaleX = discScale" in src and "scaleY = discScale" in src,
    "Visualizer lifecycle stable": "DisposableEffect(audioSessionId, hasRecordPermission)" in src and "DisposableEffect(audioSessionId, hasRecordPermission, player.currentMediaItem?.mediaId)" not in src,
    "main-thread callback guarded": "mainHandler.post" in src and "callbackActive.get()" in src and "callbackActive.set(false)" in src,
    "playback errors surfaced": "override fun onPlayerError(error: androidx.media3.common.PlaybackException)" in src and "Toast.LENGTH_LONG" in src,
    "mini-player preserved": 'title = currentTrack?.title ?: currentStation?.name.orEmpty()' in src,
}
for name, ok in checks.items():
    print(f"{name}: {'OK' if ok else 'MISSING'}")
if not all(checks.values()): raise SystemExit("FADIS MUSIC 1.4.9 source validation failed.")
g = g.replace("versionCode = 19", "versionCode = 20", 1)
g = g.replace('versionName = "1.4.8"', 'versionName = "1.4.9"', 1)
if 'versionName = "1.4.9"' not in g or "versionCode = 20" not in g:
    raise SystemExit("Could not set version 1.4.9 / code 20.")
activity.write_text(src)
gradle.write_text(g)
print("Applied FADIS MUSIC 1.4.9 stability and bass-reactive vinyl fix.")
