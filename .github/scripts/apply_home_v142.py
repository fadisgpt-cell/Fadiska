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

# Pin compact transport controls to the bottom of the Home page.
# The Now Playing card remains the sole entry point to the full player.
home_start = src.index("@Composable\nprivate fun HomeDashboard(")
home_end = src.index("\n\n@Composable\nprivate fun HomeMenuCard(", home_start)
home_src = src[home_start:home_end]

# Ensure the HomeDashboard composable is closed before subsequent top-level composables.
home_src = home_src.rstrip() + "\n}\n"

old_column = """    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 16.dp, vertical = 10.dp),
        verticalArrangement = Arrangement.spacedBy(13.dp)
    ) {"""
new_column = """    Column(Modifier.fillMaxSize()) {
        Column(
            Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp, vertical = 10.dp),
            verticalArrangement = Arrangement.spacedBy(13.dp)
        ) {"""
if old_column not in home_src:
    raise SystemExit("Не найден корневой столбец главной страницы для нижней панели.")
home_src = home_src.replace(old_column, new_column, 1)

# Remove transport controls from the Now Playing card; they belong in the fixed footer.
controls_start = home_src.find('                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {')
if controls_start < 0:
    raise SystemExit("Не найдены прежние кнопки управления в карточке текущего трека.")
controls_end_marker = """                }
            }
        }
        Text("ТВОЯ МУЗЫКА""" 
controls_end = home_src.find(controls_end_marker, controls_start)
if controls_end < 0:
    raise SystemExit("Не удалось определить конец прежнего блока управления.")
home_src = home_src[:controls_start] + home_src[controls_end + len("                }\n"):]

# Close the scrollable content and add the persistent bottom transport strip.
footer = """
        Surface(
            modifier = Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 7.dp),
            shape = RoundedCornerShape(20.dp),
            color = Color.Transparent,
            border = androidx.compose.foundation.BorderStroke(1.dp, Color(0x99FF587B))
        ) {
            Row(
                Modifier.background(Brush.horizontalGradient(listOf(Color(0xEE491326), Color(0xF01B1017), Color(0xEE3A1426))))
                    .padding(horizontal = 12.dp, vertical = 8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    Text(
                        if (title.isBlank()) "Ничего не играет" else title,
                        color = Color(0xFFF7F3F5), fontSize = 13.sp, fontWeight = FontWeight.Bold,
                        maxLines = 1, overflow = TextOverflow.Ellipsis
                    )
                    Text(
                        artist,
                        color = Color(0xFFBEB2B8), fontSize = 11.sp,
                        maxLines = 1, overflow = TextOverflow.Ellipsis
                    )
                }
                IconButton(onClick = onPrevious, enabled = canSwitch, modifier = Modifier.size(42.dp)) {
                    Icon(Icons.Default.SkipPrevious, "Предыдущий трек",
                        tint = if (canSwitch) Color.White else Color.Gray.copy(alpha = 0.4f),
                        modifier = Modifier.size(28.dp))
                }
                Surface(
                    modifier = Modifier.size(42.dp).clickable(enabled = hasTrack) { onPlay() },
                    shape = CircleShape, color = Color(0xFFE92855),
                    border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFFFB0C2))
                ) {
                    Box(contentAlignment = Alignment.Center) {
                        Icon(if (playing) Icons.Default.Pause else Icons.Default.PlayArrow,
                            if (playing) "Пауза" else "Воспроизвести", tint = Color.White, modifier = Modifier.size(25.dp))
                    }
                }
                IconButton(onClick = onNext, enabled = canSwitch, modifier = Modifier.size(42.dp)) {
                    Icon(Icons.Default.SkipNext, "Следующий трек",
                        tint = if (canSwitch) Color.White else Color.Gray.copy(alpha = 0.4f),
                        modifier = Modifier.size(28.dp))
                }
            }
        }
    }
}
"""
# Add footer after the scroll column's closing brace, before HomeDashboard closes.
# At this point the function ends with the scroll-column close followed by function close.
if not home_src.rstrip().endswith("}"):
    raise SystemExit("Структура HomeDashboard неожиданная.")
last = home_src.rfind("\n}")
if last < 0:
    raise SystemExit("Не найден конец HomeDashboard.")
home_src = home_src[:last] + footer + home_src[last+2:]
src = src[:home_start] + home_src + src[home_end:]
if 'if (title.isBlank()) "Ничего не играет" else title' not in src or 'Icon(Icons.Default.SkipPrevious, "Предыдущий трек"' not in src or 'Icon(Icons.Default.SkipNext, "Следующий трек"' not in src:
    raise SystemExit("Нижняя панель управления не сформирована.")
activity.write_text(src)
print("Pinned bottom Home transport bar with current track title and artist.")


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


# FADIS MUSIC 1.4.3: keep track selection in the library non-modal,
# open the full player only from the Home "Now Playing" card, and merge
# the strobe pulse into the fullscreen music visualizer.
src = activity.read_text()

if "import androidx.compose.ui.text.style.TextOverflow" not in src:
    src = src.replace("import androidx.compose.ui.text.font.FontWeight", "import androidx.compose.ui.text.font.FontWeight\\nimport androidx.compose.ui.text.style.TextOverflow", 1)

track_start = src.index('"Все треки" -> TrackLibrary(')
radio_start = src.index('"Радиостанции" -> RadioPage(', track_start)
track_branch = src[track_start:radio_start]
if "playerOpen = true" in track_branch:
    track_branch = track_branch.replace("playerOpen = true", "playerOpen = false", 1)
src = src[:track_start] + track_branch + src[radio_start:]

radio_start = src.index('"Радиостанции" -> RadioPage(')
settings_start = src.index('"Настройки" -> SettingsPage(', radio_start)
radio_branch = src[radio_start:settings_start]
if "playerOpen = true" in radio_branch:
    radio_branch = radio_branch.replace("playerOpen = true", "playerOpen = false", 1)
src = src[:radio_start] + radio_branch + src[settings_start:]

mini_pattern = r'(?s)        if \(currentTrack != null \|\| currentStation != null\) \{\s*MiniPlayer\(.*?\n        \}\s*\n        NavigationBar'
src, mini_count = re.subn(mini_pattern, "        NavigationBar", src, count=1)
if mini_count != 1:
    raise SystemExit("Не удалось безопасно убрать нижнее мини-окно плеера.")

top_pattern = r'(?s)        Row\(\s*Modifier\.fillMaxWidth\(\)\.background\(Color\.Transparent\)\.padding\(horizontal = 12\.dp, vertical = 9\.dp\),.*?\n        \}\s*\n        // Constrain the selected page'
top_replacement = """        Button(onClick = {
            visualizerMode = "Светомузыка"
            if (hasRecordPermission) visualizerOpen = true
            else recordPermissionLauncher.launch(Manifest.permission.RECORD_AUDIO)
        }, modifier = Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 9.dp).height(46.dp),
            shape = RoundedCornerShape(16.dp),
            elevation = ButtonDefaults.buttonElevation(defaultElevation = 7.dp, pressedElevation = 1.dp),
            colors = ButtonDefaults.buttonColors(containerColor = Color(0xFFB7193B), contentColor = Color.White)) {
            Icon(Icons.Default.Waves, null)
            Spacer(Modifier.width(7.dp))
            Text("Светомузыка", fontSize = 13.sp, fontWeight = FontWeight.Bold)
        }
        // Constrain the selected page"""
src, top_count = re.subn(top_pattern, top_replacement, src, count=1)
if top_count != 1:
    raise SystemExit("Не удалось объединить верхние кнопки светомузыки и стробоскопа.")

src = src.replace('    var autoMode by remember { mutableStateOf(false) }\n', '', 1)
src = src.replace('    var strobeSpeed by remember { mutableFloatStateOf(420f) }\n', '    var strobeSpeed by remember { mutableFloatStateOf(420f) }\n    var strobeEnabled by remember { mutableStateOf(false) }\n', 1)
auto_pattern = r'(?s)    LaunchedEffect\(autoMode, mode\) \{.*?\n    \}\n    val strobePhase'
src, auto_count = re.subn(auto_pattern, '    val strobePhase', src, count=1)
if auto_count != 1:
    raise SystemExit("Не найден автоматический переключатель режима стробоскопа.")
src = src.replace('if (mode == "Стробоскоп") {', 'if (strobeEnabled) {', 1)

controls_pattern = r'(?s)                Row\(horizontalArrangement = Arrangement\.spacedBy\(8\.dp\), verticalAlignment = Alignment\.CenterVertically\) \{\s*Button\(onClick = \{ onModeChange\("Светомузыка"\); autoMode = false \}.*?\n                \}'
controls_replacement = """                Row(horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
                    Button(
                        onClick = { strobeEnabled = !strobeEnabled },
                        contentPadding = PaddingValues(horizontal = 18.dp, vertical = 9.dp),
                        colors = ButtonDefaults.buttonColors(
                            containerColor = if (strobeEnabled) Color(0xFFB51F38) else Color(0xAA20202B)
                        )
                    ) {
                        Icon(Icons.Default.Bolt, null)
                        Spacer(Modifier.width(6.dp))
                        Text(if (strobeEnabled) "Импульсы: ВКЛ" else "Импульсы: ВЫКЛ", fontSize = 12.sp)
                    }
                }"""
src, controls_count = re.subn(controls_pattern, controls_replacement, src, count=1)
if controls_count != 1:
    raise SystemExit("Не удалось встроить управление импульсами в светомузыку.")

if 'Text("СТРОБОСКОП · FULLSCREEN"' in src:
    src = src.replace('Text("${mode.uppercase()} · FULLSCREEN"', 'Text("СВЕТОМУЗЫКА · FULLSCREEN"', 1)

if 'playerOpen = true' not in src:
    raise SystemExit("Потерян обработчик открытия полноэкранного плеера.")
if 'onOpenPlayer = { if (currentTrack != null || currentStation != null) playerOpen = true }' not in src:
    raise SystemExit("Открытие плеера из карточки «Сейчас играет» не сохранено.")
if 'Text("Стробоскоп"' in src:
    raise SystemExit("В интерфейсе осталась отдельная кнопка «Стробоскоп».")

activity.write_text(src)

g = gradle.read_text()
if 'versionName = "1.4.2"' not in g or "versionCode = 13" not in g:
    raise SystemExit("Не подтверждена исходная версия 1.4.2.")
g = g.replace("versionCode = 13", "versionCode = 14", 1)
g = g.replace('versionName = "1.4.2"', 'versionName = "1.4.3"', 1)
if 'versionName = "1.4.3"' not in g or "versionCode = 14" not in g:
    raise SystemExit("Не удалось установить версию 1.4.3.")
gradle.write_text(g)
print("Applied 1.4.3: non-modal track selection and integrated strobe pulses.")
