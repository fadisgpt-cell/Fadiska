from pathlib import Path

root = Path("extracted/app/src/main/java/ru/fadis/music")
activity = root / "MainActivity.kt"
gradle = Path("extracted/app/build.gradle.kts")
src = activity.read_text()

old_root = '    Column(Modifier.fillMaxSize().background(Color(0xFF0B070A))) {'
new_root = """    Box(Modifier.fillMaxSize()) {
        Canvas(Modifier.fillMaxSize()) {
            val values = spectrum
            val bass = if (values.isNotEmpty()) values.take(7).average().toFloat().coerceIn(0f, 1f) else 0.04f
            val mids = if (values.size > 7) values.drop(7).take(13).average().toFloat().coerceIn(0f, 1f) else 0.04f
            val highs = if (values.size > 20) values.drop(20).average().toFloat().coerceIn(0f, 1f) else 0.04f
            val active = if (isPlaying) 1f else 0.22f
            drawRect(Brush.linearGradient(listOf(
                Color(0xFF10070D),
                Color(0xFF210A16).copy(alpha = 0.78f + bass * 0.22f * active),
                Color(0xFF100B15),
                Color(0xFF260B19).copy(alpha = 0.72f + highs * 0.28f * active)
            )))
            val left = androidx.compose.ui.geometry.Offset(size.width * 0.16f, size.height * 0.36f)
            val right = androidx.compose.ui.geometry.Offset(size.width * 0.88f, size.height * 0.72f)
            val leftRadius = size.width * (0.48f + bass * 0.18f)
            val rightRadius = size.width * (0.42f + highs * 0.16f)
            drawCircle(
                brush = Brush.radialGradient(
                    listOf(Color(0xFFFF174F).copy(alpha = (0.08f + bass * 0.34f) * active), Color.Transparent),
                    left, leftRadius
                ),
                radius = leftRadius, center = left
            )
            drawCircle(
                brush = Brush.radialGradient(
                    listOf(Color(0xFFFF668A).copy(alpha = (0.06f + mids * 0.25f) * active), Color.Transparent),
                    right, rightRadius
                ),
                radius = rightRadius, center = right
            )
        }
        Column(Modifier.fillMaxSize()) {"""
if old_root not in src:
    raise SystemExit("Не найден корневой контейнер приложения.")
src = src.replace(old_root, new_root, 1)
row_background = "Modifier.fillMaxWidth().background(Color(0xFF0B070A)).padding(horizontal = 12.dp, vertical = 9.dp)"
if row_background not in src:
    raise SystemExit("Не найден фон верхней панели кнопок.")
src = src.replace(row_background, "Modifier.fillMaxWidth().background(Color.Transparent).padding(horizontal = 12.dp, vertical = 9.dp)", 1)

import re
close_pattern = r"(?m)^ {8}\}[ \t]*\n {4}\}[ \t]*\n[ \t]*\n    if \(playerOpen\) \{"
close_replacement = "        }\n        }\n    }\n\n    if (playerOpen) {"
src, close_count = re.subn(close_pattern, close_replacement, src, count=1)
if close_count != 1:
    raise SystemExit("Не удалось безопасно закрыть корневой контейнер; проверяю исходную структуру.")

hstart = src.index("@Composable\nprivate fun Header(")
hend = src.index("\n\n@Composable\nprivate fun HomeDashboard(", hstart)
header = """@Composable
private fun Header(spectrum: List<Float>, playing: Boolean) {
    val energy = if (playing && spectrum.isNotEmpty()) spectrum.average().toFloat().coerceIn(0.04f, 1f) else 0.08f
    Box(Modifier.fillMaxWidth().height(116.dp)) {
        Canvas(Modifier.fillMaxSize()) {
            drawRect(Brush.horizontalGradient(listOf(
                Color(0xFF260B16).copy(alpha = 0.50f + energy * 0.20f),
                Color(0xFF10070D).copy(alpha = 0.20f),
                Color(0xFF310B1C).copy(alpha = 0.48f + energy * 0.22f)
            )))
            val center = androidx.compose.ui.geometry.Offset(size.width * 0.82f, size.height * 0.38f)
            val radius = size.width * (0.46f + energy * 0.12f)
            drawCircle(
                brush = Brush.radialGradient(
                    listOf(Color(0xFFFF174F).copy(alpha = 0.10f + energy * 0.28f), Color.Transparent),
                    center, radius
                ),
                radius = radius, center = center
            )
        }
        Row(Modifier.fillMaxSize().padding(horizontal = 20.dp, vertical = 14.dp), verticalAlignment = Alignment.CenterVertically) {
            Column {
                Text("FADIS", color = Color.White, fontSize = 26.sp, fontWeight = FontWeight.Black, letterSpacing = 1.sp)
                Text("MUSIC", color = Color(0xFFFF496F), fontSize = 26.sp, fontWeight = FontWeight.Black, letterSpacing = 1.sp)
                Text("ТВОЯ МУЗЫКА. ТВОЙ РИТМ.", color = Color(0xFFFFDCE5), fontSize = 9.sp, letterSpacing = 1.sp)
            }
            Spacer(Modifier.weight(1f))
            Surface(shape = CircleShape, color = Color(0x553F1725),
                border = androidx.compose.foundation.BorderStroke(1.dp, Color(0x66FF7893))) {
                Icon(Icons.Default.Headphones, contentDescription = null, tint = Color.White,
                    modifier = Modifier.padding(12.dp).size(27.dp))
            }
        }
    }
}"""
src = src[:hstart] + header + src[hend:]

call = """                    playing = isPlaying,
                    hasTrack = currentTrack != null || currentStation != null,
                    onPlay ="""
replacement = """                    playing = isPlaying,
                    hasTrack = currentTrack != null || currentStation != null,
                    canSwitch = currentTrack != null && player.mediaItemCount > 1,
                    spectrum = spectrum,
                    onPrevious = { if (player.mediaItemCount > 1) player.seekToPreviousMediaItem() },
                    onNext = { if (player.mediaItemCount > 1) player.seekToNextMediaItem() },
                    onPlay ="""
if call not in src:
    raise SystemExit("Не найден вызов HomeDashboard.")
src = src.replace(call, replacement, 1)

start = src.index("@Composable\nprivate fun HomeDashboard(")
end = src.index("\n\n@Composable\nprivate fun HomeMenuCard(", start)
home = r"""@Composable
private fun HomeDashboard(
    title: String,
    artist: String,
    playing: Boolean,
    hasTrack: Boolean,
    canSwitch: Boolean,
    spectrum: List<Float>,
    onPrevious: () -> Unit,
    onNext: () -> Unit,
    onPlay: () -> Unit,
    onOpenTracks: () -> Unit,
    onOpenRadio: () -> Unit,
    onOpenSettings: () -> Unit,
    onOpenPlayer: () -> Unit
) {
    val brightWhite = Color(0xFFF7F3F5)
    val muted = Color(0xFFBEB2B8)
    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 16.dp, vertical = 10.dp),
        verticalArrangement = Arrangement.spacedBy(13.dp)
    ) {
        Surface(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(24.dp),
            color = Color.Transparent,
            border = androidx.compose.foundation.BorderStroke(1.dp, Color(0x99FF456C))
        ) {
            Column(
                Modifier.background(Brush.linearGradient(listOf(Color(0xCC59152C), Color(0xDD21121D), Color(0xCC3D1428))))
                    .padding(15.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                Row(Modifier.fillMaxWidth().clickable { onOpenPlayer() }, verticalAlignment = Alignment.CenterVertically) {
                    Surface(
                        modifier = Modifier.size(78.dp),
                        shape = RoundedCornerShape(17.dp),
                        color = Color(0xFF170B11),
                        border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFFF5478))
                    ) {
                        Box(contentAlignment = Alignment.Center) {
                            Icon(Icons.Default.Album, null, tint = Color(0xFFFF6B8C), modifier = Modifier.size(45.dp))
                        }
                    }
                    Spacer(Modifier.width(13.dp))
                    Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(5.dp)) {
                        Text("СЕЙЧАС ИГРАЕТ", color = Color(0xFFFF9DB2), fontSize = 10.sp, fontWeight = FontWeight.Bold, letterSpacing = 1.2.sp)
                        Text(if (title.isBlank()) "Музыка ещё не выбрана" else title,
                            color = brightWhite, fontSize = 17.sp, fontWeight = FontWeight.Bold, maxLines = 2, lineHeight = 21.sp)
                        Text(artist, color = muted, fontSize = 13.sp, fontWeight = FontWeight.Medium, maxLines = 1)
                    }
                }
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
                    IconButton(onClick = onPrevious, enabled = canSwitch, modifier = Modifier.size(48.dp)) {
                        Icon(Icons.Default.SkipPrevious, "Предыдущий трек",
                            tint = if (canSwitch) brightWhite else muted.copy(alpha = 0.35f), modifier = Modifier.size(31.dp))
                    }
                    Spacer(Modifier.width(12.dp))
                    Surface(
                        modifier = Modifier.size(54.dp).clickable(enabled = hasTrack) { onPlay() },
                        shape = CircleShape,
                        color = Color(0xFFE92855),
                        border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFFFB0C2))
                    ) {
                        Box(contentAlignment = Alignment.Center) {
                            Icon(if (playing) Icons.Default.Pause else Icons.Default.PlayArrow,
                                if (playing) "Пауза" else "Воспроизвести", tint = Color.White, modifier = Modifier.size(31.dp))
                        }
                    }
                    Spacer(Modifier.width(12.dp))
                    IconButton(onClick = onNext, enabled = canSwitch, modifier = Modifier.size(48.dp)) {
                        Icon(Icons.Default.SkipNext, "Следующий трек",
                            tint = if (canSwitch) brightWhite else muted.copy(alpha = 0.35f), modifier = Modifier.size(31.dp))
                    }
                }
            }
        }
        Text("ТВОЯ МУЗЫКА", color = brightWhite, fontSize = 15.sp, fontWeight = FontWeight.ExtraBold, letterSpacing = 1.sp)
        Row(horizontalArrangement = Arrangement.spacedBy(11.dp)) {
            HomeMenuCard("Все треки", "Музыка на телефоне", Icons.Default.LibraryMusic, Modifier.weight(1f), onOpenTracks)
            HomeMenuCard("Радиостанции", "Слушай онлайн", Icons.Default.Radio, Modifier.weight(1f), onOpenRadio)
        }
        Row(horizontalArrangement = Arrangement.spacedBy(11.dp)) {
            HomeMenuCard("Эквалайзер", "Настрой звучание", Icons.Default.Tune, Modifier.weight(1f), onOpenSettings)
            HomeMenuCard("Настройки", "Параметры плеера", Icons.Default.Settings, Modifier.weight(1f), onOpenSettings)
        }
        Surface(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(16.dp),
            color = Color.Transparent,
            border = androidx.compose.foundation.BorderStroke(1.dp, Color(0x66FF6C8C))
        ) {
            Row(
                Modifier.background(Brush.horizontalGradient(listOf(Color(0xCC451426), Color(0xCC21131C), Color(0xCC351323))))
                    .padding(horizontal = 15.dp, vertical = 13.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Icon(Icons.Default.Send, null, tint = Color(0xFFFF7896), modifier = Modifier.size(23.dp))
                Spacer(Modifier.width(10.dp))
                Column(Modifier.weight(1f)) {
                    Text("Наш Telegram", color = brightWhite, fontSize = 14.sp, fontWeight = FontWeight.Bold)
                    Text("Будь в курсе новостей FADIS MUSIC", color = muted, fontSize = 12.sp)
                }
                Icon(Icons.Default.ChevronRight, null, tint = Color(0xFFFFA6BA))
            }
        }
        Text("FADIS MUSIC  •  ТВОЙ РИТМ", color = muted, fontSize = 10.sp, letterSpacing = 1.1.sp,
            modifier = Modifier.align(Alignment.CenterHorizontally).padding(bottom = 6.dp))
    }
}"""
src = src[:start] + home + src[end:]

src = src.replace(
    """color = Color(0xFF21131B),
        border = androidx.compose.foundation.BorderStroke(1.dp, Color(0x77FF587B))""",
    """color = Color.Transparent,
        border = androidx.compose.foundation.BorderStroke(1.dp, Color(0x77FF7893))""",
    1
)
src = src.replace(
    "Column(Modifier.padding(13.dp), verticalArrangement = Arrangement.SpaceBetween) {",
    "Column(Modifier.background(Brush.linearGradient(listOf(Color(0xCC54152B), Color(0xDD21121D), Color(0xCC351426)))).padding(13.dp), verticalArrangement = Arrangement.SpaceBetween) {",
    1
)
src = src.replace('Text(title, color = Color(0xFFFFF7FA), fontSize = 15.sp',
                  'Text(title, color = Color(0xFFF7F3F5), fontSize = 15.sp', 1)
src = src.replace('Text(subtitle, color = Color(0xFFD8C5CC), fontSize = 11.sp',
                  'Text(subtitle, color = Color(0xFFBEB2B8), fontSize = 11.sp', 1)

activity.write_text(src)
g = gradle.read_text()
if 'versionName = "1.4.1"' not in g or "versionCode = 12" not in g:
    raise SystemExit("Не подтверждена исходная версия 1.4.1.")
g = g.replace("versionCode = 12", "versionCode = 13", 1)
g = g.replace('versionName = "1.4.1"', 'versionName = "1.4.2"', 1)
gradle.write_text(g)
print("Applied 1.4.2 home transport controls and full-screen reactive gradient.")
