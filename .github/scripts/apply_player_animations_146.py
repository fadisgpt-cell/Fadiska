from pathlib import Path

root = Path("extracted/app/src/main/java/ru/fadis/music")
activity = root / "MainActivity.kt"
gradle = Path("extracted/app/build.gradle.kts")
src = activity.read_text()
g = gradle.read_text()

if 'versionName = "1.4.5"' not in g or "versionCode = 16" not in g:
    raise SystemExit("Expected 1.4.5 / code 16 baseline; refusing unsafe patch.")

imports = [
    "import androidx.compose.animation.animateContentSize",
    "import androidx.compose.foundation.interaction.collectIsPressedAsState",
    "import androidx.compose.ui.graphics.graphicsLayer",
    "import androidx.compose.runtime.withFrameNanos",
    "import androidx.compose.animation.core.LinearEasing",
]
for imp in imports:
    if imp not in src:
        anchor = "import androidx.compose.ui.graphics.Brush\n"
        if anchor not in src:
            raise SystemExit("Compose graphics import anchor not found.")
        src = src.replace(anchor, anchor + imp + "\n", 1)

old = 'Box(Modifier.weight(1f).fillMaxWidth()) {  '
new = 'Box(Modifier.weight(1f).fillMaxWidth().animateContentSize()) {  '
if old in src:
    src = src.replace(old, new, 1)
elif 'Box(Modifier.weight(1f).fillMaxWidth().animateContentSize())' not in src:
    raise SystemExit("Main page content Box anchor not found.")

old = '''    Surface(
        modifier = modifier.height(112.dp).clickable { onClick() },
        shape = RoundedCornerShape(20.dp),'''
new = '''    var entered by remember { mutableStateOf(false) }
    val interactionSource = remember { androidx.compose.foundation.interaction.MutableInteractionSource() }
    val pressed by interactionSource.collectIsPressedAsState()
    LaunchedEffect(Unit) {
        delay(90L)
        entered = true
    }
    val tileAlpha by animateFloatAsState(
        targetValue = if (entered) 1f else 0f,
        animationSpec = tween(durationMillis = 420),
        label = "home-tile-alpha"
    )
    val tileOffset by animateFloatAsState(
        targetValue = if (entered) 0f else 18f,
        animationSpec = tween(durationMillis = 420),
        label = "home-tile-offset"
    )
    val tileScale by animateFloatAsState(
        targetValue = if (pressed) 0.965f else 1f,
        animationSpec = tween(durationMillis = 130),
        label = "home-tile-scale"
    )
    Surface(
        modifier = modifier.height(112.dp)
            .graphicsLayer { alpha = tileAlpha; translationY = tileOffset; scaleX = tileScale; scaleY = tileScale }
            .clickable(interactionSource = interactionSource, indication = null) { onClick() },
        shape = RoundedCornerShape(20.dp),'''
if old not in src:
    raise SystemExit("HomeMenuCard Surface anchor not found.")
src = src.replace(old, new, 1)

old = '''    val brightWhite = Color(0xFFF7F3F5)
    val muted = Color(0xFFBEB2B8)
    Column(Modifier.fillMaxSize()) {'''
new = '''    val brightWhite = Color(0xFFF7F3F5)
    val muted = Color(0xFFBEB2B8)
    val albumTransition = rememberInfiniteTransition(label = "home-album-pulse")
    val albumPulse by albumTransition.animateFloat(
        initialValue = 0.97f,
        targetValue = 1.035f,
        animationSpec = infiniteRepeatable(tween(720, easing = LinearEasing), RepeatMode.Reverse),
        label = "home-album-scale"
    )
    val bassEnergy = if (spectrum.isNotEmpty()) spectrum.take(7).average().toFloat().coerceIn(0f, 1f) else 0f
    val homeBassPulse by animateFloatAsState(
        targetValue = if (playing) bassEnergy else 0f,
        animationSpec = tween(110),
        label = "home-bass-pulse"
    )
    Column(Modifier.fillMaxSize()) {'''
if old not in src:
    raise SystemExit("HomeDashboard animation insertion anchor not found.")
src = src.replace(old, new, 1)

old = '''                        modifier = Modifier.size(78.dp),
                        shape = RoundedCornerShape(17.dp),'''
new = '''                        modifier = Modifier.size(78.dp).graphicsLayer {
                            val scale = if (playing) albumPulse + homeBassPulse * 0.07f else 1f
                            scaleX = scale
                            scaleY = scale
                        },
                        shape = RoundedCornerShape(17.dp),'''
if old not in src:
    raise SystemExit("Home mini-player album icon surface anchor not found.")
src = src.replace(old, new, 1)

old = '''            player = player,  
            position = position,'''
new = '''            player = player,  
            playing = isPlaying,
            position = position,'''
if old not in src:
    raise SystemExit("PlaybackDialog invocation player argument anchor not found.")
src = src.replace(old, new, 1)

old = '''    title: String, subtitle: String, player: Player, position: Long, duration: Long,'''
new = '''    title: String, subtitle: String, player: Player, playing: Boolean, position: Long, duration: Long,'''
if old not in src:
    raise SystemExit("PlaybackDialog signature anchor not found.")
src = src.replace(old, new, 1)

old = '''    val canSwitch = player.mediaItemCount > 1
    val activeIndex = player.currentMediaItemIndex

    LaunchedEffect(position, dragging) {'''
new = '''    val canSwitch = player.mediaItemCount > 1
    val activeIndex = player.currentMediaItemIndex
    var discRotation by remember { mutableFloatStateOf(0f) }
    val bassLevel = if (spectrum.isNotEmpty()) spectrum.take(7).average().toFloat().coerceIn(0f, 1f) else 0.04f
    val animatedBass by animateFloatAsState(
        targetValue = if (playing) bassLevel else 0f,
        animationSpec = tween(durationMillis = 105),
        label = "disc-bass-response"
    )
    val animatedSeekPosition by animateFloatAsState(
        targetValue = sliderPosition.coerceIn(0f, max(1f, duration.toFloat())),
        animationSpec = if (dragging) tween(durationMillis = 45) else tween(durationMillis = 135),
        label = "seek-progress"
    )

    LaunchedEffect(playing) {
        if (playing) {
            var previousFrame = 0L
            while (true) {
                withFrameNanos { frame ->
                    if (previousFrame != 0L) {
                        val deltaSeconds = (frame - previousFrame) / 1_000_000_000f
                        discRotation = (discRotation + deltaSeconds * 34f) % 360f
                    }
                    previousFrame = frame
                }
            }
        }
    }

    LaunchedEffect(position, dragging) {'''
if old not in src:
    raise SystemExit("PlaybackDialog state anchor not found.")
src = src.replace(old, new, 1)

old = '''                Box(Modifier.fillMaxWidth().aspectRatio(1f).padding(horizontal = 24.dp), contentAlignment = Alignment.Center) {
                    Canvas(Modifier.fillMaxSize()) {'''
new = '''                Box(Modifier.fillMaxWidth().aspectRatio(1f).padding(horizontal = 24.dp), contentAlignment = Alignment.Center) {
                    Canvas(Modifier.fillMaxSize().graphicsLayer {
                        rotationZ = discRotation
                        val scale = 1f + animatedBass * 0.055f
                        scaleX = scale
                        scaleY = scale
                    }) {'''
if old not in src:
    raise SystemExit("Central disc Canvas anchor not found.")
src = src.replace(old, new, 1)

old = '''                        drawCircle(Color(0xFF3A1021), r * 0.27f, c)
                        drawCircle(Color(0xFFFFDCE4), r * 0.11f, c)'''
new = '''                        drawCircle(Color(0xFF3A1021), r * 0.27f, c)
                        // Asymmetric vinyl highlight makes rotation visibly perceptible.
                        drawLine(
                            color = Color.White.copy(alpha = 0.72f),
                            start = androidx.compose.ui.geometry.Offset(c.x, c.y - r * 0.80f),
                            end = androidx.compose.ui.geometry.Offset(c.x + r * 0.14f, c.y - r * 0.91f),
                            strokeWidth = size.minDimension * 0.018f,
                            cap = androidx.compose.ui.graphics.StrokeCap.Round
                        )
                        drawCircle(Color(0xFFFFDCE4), r * 0.11f, c)'''
if old not in src:
    raise SystemExit("Central disc center anchor not found.")
src = src.replace(old, new, 1)

old = '''                Slider(
                    value = sliderPosition.coerceIn(0f, max(1f, duration.toFloat())),'''
new = '''                Slider(
                    value = animatedSeekPosition,'''
if old not in src:
    raise SystemExit("Seek Slider value anchor not found.")
src = src.replace(old, new, 1)

old = '''                    Surface(shape = CircleShape, color = Color(0xFFE72B58),
                        border = androidx.compose.foundation.BorderStroke(2.dp, Color(0xFFFFC1CF)), shadowElevation = 14.dp) {'''
new = '''                    val playButtonScale by animateFloatAsState(
                        targetValue = if (playing) 1.045f + animatedBass * 0.035f else 1f,
                        animationSpec = tween(150),
                        label = "play-button-pulse"
                    )
                    Surface(
                        modifier = Modifier.graphicsLayer { scaleX = playButtonScale; scaleY = playButtonScale },
                        shape = CircleShape, color = Color(0xFFE72B58),
                        border = androidx.compose.foundation.BorderStroke(2.dp, Color(0xFFFFC1CF)), shadowElevation = 14.dp
                    ) {'''
if old not in src:
    raise SystemExit("Play button Surface anchor not found.")
src = src.replace(old, new, 1)

old = '''    LaunchedEffect(Unit) {
        volume = audio.getStreamVolume(AudioManager.STREAM_MUSIC).toFloat()
    }

    Dialog('''
new = '''    LaunchedEffect(Unit) {
        volume = audio.getStreamVolume(AudioManager.STREAM_MUSIC).toFloat()
    }

    var playerUiVisible by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) { playerUiVisible = true }
    val playerUiAlpha by animateFloatAsState(
        targetValue = if (playerUiVisible) 1f else 0f,
        animationSpec = tween(420),
        label = "player-ui-fade"
    )

    Dialog('''
if old not in src:
    raise SystemExit("Player UI entrance anchor not found.")
src = src.replace(old, new, 1)

old = '''            Column(
                Modifier.fillMaxSize().statusBarsPadding().navigationBarsPadding().padding(horizontal = 20.dp, vertical = 7.dp),'''
new = '''            Column(
                Modifier.fillMaxSize().graphicsLayer { alpha = playerUiAlpha }
                    .statusBarsPadding().navigationBarsPadding().padding(horizontal = 20.dp, vertical = 7.dp),'''
if old not in src:
    raise SystemExit("Player content Column anchor not found.")
src = src.replace(old, new, 1)

checks = {
    "frame-based rotation": "discRotation = (discRotation + deltaSeconds * 34f) % 360f",
    "bass-responsive disc": "targetValue = if (playing) bassLevel else 0f",
    "animated seek slider": "value = animatedSeekPosition",
    "animated home tiles": 'label = "home-tile-alpha"',
    "animated play control": 'label = "play-button-pulse"',
    "playback pause state": "playing = isPlaying",
}
for label, token in checks.items():
    if token not in src:
        raise SystemExit("Verification failed: " + label)

activity.write_text(src)
g = g.replace("versionCode = 16", "versionCode = 17", 1)
g = g.replace('versionName = "1.4.5"', 'versionName = "1.4.6"', 1)
if 'versionName = "1.4.6"' not in g or "versionCode = 17" not in g:
    raise SystemExit("Could not set version 1.4.6 / code 17.")
gradle.write_text(g)
print("Applied FADIS MUSIC 1.4.6 animations: audio-reactive spinning disc, smooth seek slider, animated home tiles and player controls.")
