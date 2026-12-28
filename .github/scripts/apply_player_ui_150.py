from pathlib import Path
import re

root = Path("extracted/app/src/main/java/ru/fadis/music")
activity = root / "MainActivity.kt"
gradle = Path("extracted/app/build.gradle.kts")
src = activity.read_text()
g = gradle.read_text()
if "import androidx.compose.ui.graphics.nativeCanvas" not in src:
    src = src.replace("import androidx.compose.ui.graphics.Path", "import androidx.compose.ui.graphics.Path\nimport androidx.compose.ui.graphics.nativeCanvas", 1)

if 'versionName = "1.4.9"' not in g or "versionCode = 20" not in g:
    raise SystemExit("Expected FADIS MUSIC 1.4.9 / versionCode 20; refusing unsafe patch.")

old_call = '''        MiniPlayer(
            title = currentTrack?.title ?: currentStation?.name.orEmpty(),
            subtitle = currentTrack?.artist ?: if (currentStation != null) "Интернет-радио" else "Выбери трек для воспроизведения",
            playing = isPlaying,
            onToggle = { if (currentTrack != null || currentStation != null) { if (player.isPlaying) player.pause() else player.play() } },
            onOpen = { if (currentTrack != null || currentStation != null) playerOpen = true }
        )'''
new_call = '''        MiniPlayer(
            title = currentTrack?.title ?: currentStation?.name.orEmpty(),
            subtitle = currentTrack?.artist ?: if (currentStation != null) "Интернет-радио" else "Выбери трек для воспроизведения",
            playing = isPlaying,
            canSwitch = currentTrack != null && player.mediaItemCount > 1,
            onPrevious = { if (player.mediaItemCount > 1) player.seekToPreviousMediaItem() },
            onNext = { if (player.mediaItemCount > 1) player.seekToNextMediaItem() },
            onToggle = { if (currentTrack != null || currentStation != null) { if (player.isPlaying) player.pause() else player.play() } },
            onOpen = { if (currentTrack != null || currentStation != null) playerOpen = true }
        )'''
if old_call not in src:
    raise SystemExit("Persistent MiniPlayer call not found; no changes made.")
src = src.replace(old_call, new_call, 1)

start = src.index("@Composable\nprivate fun MiniPlayer(")
end = src.index("\n\n@Composable\nprivate fun PlaybackDialog(", start)
mini = r'''@Composable
private fun MiniPlayer(
    title: String,
    subtitle: String,
    playing: Boolean,
    canSwitch: Boolean,
    onPrevious: () -> Unit,
    onNext: () -> Unit,
    onToggle: () -> Unit,
    onOpen: () -> Unit
) {
    Surface(
        modifier = Modifier.fillMaxWidth().padding(horizontal = 10.dp, vertical = 5.dp).clickable { onOpen() },
        shape = RoundedCornerShape(19.dp), color = Color.Transparent,
        border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xCCFF587B)),
        shadowElevation = 10.dp
    ) {
        Row(
            Modifier.background(Brush.horizontalGradient(listOf(Color(0xFFF04B70), Color(0xFF32101F), Color(0xFF7C1738))))
                .padding(start = 9.dp, end = 7.dp, top = 5.dp, bottom = 5.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            DepthIcon(Icons.Default.Album, Modifier.size(37.dp), 25.dp)
            Column(Modifier.weight(1f).padding(horizontal = 8.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Text(title.ifBlank { "Ничего не играет" }, fontWeight = FontWeight.Bold, maxLines = 1,
                    overflow = TextOverflow.Ellipsis, color = Color(0xFFFFFFFF), fontSize = 12.sp)
                Text(subtitle, fontSize = 10.sp, color = Color(0xFFE9D9DF), maxLines = 1,
                    overflow = TextOverflow.Ellipsis)
            }
            IconButton(onClick = onPrevious, enabled = canSwitch, modifier = Modifier.size(36.dp)) {
                Icon(Icons.Default.SkipPrevious, "Предыдущий трек",
                    tint = if (canSwitch) Color.White else Color(0xFFBFAAB2).copy(alpha = 0.45f),
                    modifier = Modifier.size(25.dp))
            }
            Surface(
                modifier = Modifier.size(39.dp).clickable(enabled = title.isNotBlank()) { onToggle() },
                shape = CircleShape,
                color = Color(0xFFFF315F),
                border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFFFD1DC)),
                shadowElevation = 9.dp
            ) {
                Box(contentAlignment = Alignment.Center) {
                    Icon(if (playing) Icons.Default.Pause else Icons.Default.PlayArrow,
                        "Воспроизведение", tint = Color.White, modifier = Modifier.size(25.dp))
                }
            }
            IconButton(onClick = onNext, enabled = canSwitch, modifier = Modifier.size(36.dp)) {
                Icon(Icons.Default.SkipNext, "Следующий трек",
                    tint = if (canSwitch) Color.White else Color(0xFFBFAAB2).copy(alpha = 0.45f),
                    modifier = Modifier.size(25.dp))
            }
        }
    }
}'''
src = src[:start] + mini + src[end:]

marker = "@Composable\nprivate fun HomeMenuCard("
if marker not in src:
    raise SystemExit("HomeMenuCard insertion point not found.")
depth_icon = r'''@Composable
private fun DepthIcon(
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    modifier: Modifier = Modifier.size(46.dp),
    glyphSize: androidx.compose.ui.unit.Dp = 27.dp
) {
    Box(
        modifier.graphicsLayer {
            rotationX = -13f
            rotationY = 9f
            cameraDistance = 18f * density
            shadowElevation = 10.dp.toPx()
            shape = RoundedCornerShape(14.dp)
            clip = true
        }.background(Brush.linearGradient(listOf(Color(0xFFFFD7E0), Color(0xFFFF416B), Color(0xFF8B1238))))
            .padding(3.dp),
        contentAlignment = Alignment.Center
    ) {
        Icon(icon, null, tint = Color(0xFF7A102F), modifier = Modifier.offset(y = 2.dp).size(glyphSize + 1.dp))
        Icon(icon, null, tint = Color(0xFFFFF8FA), modifier = Modifier.offset(y = (-1).dp).size(glyphSize))
    }
}

'''
src = src.replace(marker, depth_icon + marker, 1)

src = src.replace(
    'Icon(icon, null, tint = Color(0xFFFF5478), modifier = Modifier.size(27.dp))',
    'DepthIcon(icon, Modifier.size(43.dp), 25.dp)', 1
)
src = src.replace(
    'icon = { Icon(icon, contentDescription = item) },',
    'icon = { DepthIcon(icon, Modifier.size(31.dp), 19.dp) },', 1
)
src = src.replace(
    'Icon(Icons.Default.Album, null, tint = Color(0xFFFF6B8C), modifier = Modifier.size(45.dp))',
    'DepthIcon(Icons.Default.Album, Modifier.size(57.dp), 34.dp)', 1
)

old_label = '''                    Text(
                        "RW",
                        modifier = Modifier.graphicsLayer {
                            rotationZ = discRotation
                            scaleX = discScale
                            scaleY = discScale
                        },
                        color = Color(0xFFFFF3F6), fontSize = 21.sp,
                        fontWeight = FontWeight.Black, letterSpacing = 1.5.sp
                    )'''
new_label = '''                    Canvas(Modifier.fillMaxSize().graphicsLayer {
                        rotationZ = discRotation
                        scaleX = discScale
                        scaleY = discScale
                    }) {
                        val center = androidx.compose.ui.geometry.Offset(size.width / 2f, size.height / 2f)
                        val labelRadius = size.minDimension * 0.155f
                        val bounds = android.graphics.RectF(
                            center.x - labelRadius, center.y - labelRadius,
                            center.x + labelRadius, center.y + labelRadius
                        )
                        val inscription = android.graphics.Path().apply { addArc(bounds, 202f, 136f) }
                        val paint = android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG).apply {
                            color = android.graphics.Color.WHITE
                            textSize = size.minDimension * 0.068f
                            typeface = android.graphics.Typeface.create("sans-serif-black", android.graphics.Typeface.BOLD)
                            textAlign = android.graphics.Paint.Align.CENTER
                            setShadowLayer(size.minDimension * 0.012f, 0f, size.minDimension * 0.008f, android.graphics.Color.BLACK)
                        }
                        val textOffset = (android.graphics.PathMeasure(inscription, false).length - paint.measureText("RED WHITE")) / 2f
                        drawContext.canvas.nativeCanvas.drawTextOnPath("RED WHITE", inscription, textOffset, 0f, paint)
                    }'''
if old_label not in src:
    raise SystemExit("Original RW label block not found; refusing unsafe vinyl edit.")
src = src.replace(old_label, new_label, 1)

old_disc = '''                        val c = androidx.compose.ui.geometry.Offset(size.width / 2f, size.height / 2f)
                        val r = size.minDimension * 0.47f
                        drawCircle(Brush.radialGradient(listOf(Color(0xFFFFD7E0), Color(0xFFE92B58), Color(0xFF4A1025)), c, r), r, c)'''
new_disc = '''                        val c = androidx.compose.ui.geometry.Offset(size.width / 2f, size.height / 2f)
                        val r = size.minDimension * 0.47f
                        drawCircle(Color.Black.copy(alpha = 0.48f), r * 1.015f,
                            androidx.compose.ui.geometry.Offset(c.x, c.y + r * 0.035f))
                        drawCircle(Brush.radialGradient(listOf(Color(0xFFFFD7E0), Color(0xFFE92B58), Color(0xFF4A1025)), c, r), r, c)
                        for (groove in 0..8) {
                            val grooveRadius = r * (0.36f + groove * 0.061f)
                            drawCircle(
                                color = if (groove % 2 == 0) Color(0xFFFFC1CF).copy(alpha = 0.16f) else Color(0xFF260817).copy(alpha = 0.34f),
                                radius = grooveRadius, center = c,
                                style = Stroke(width = size.minDimension * 0.0045f)
                            )
                        }
                        drawCircle(
                            Brush.linearGradient(listOf(Color.White.copy(alpha = 0.62f), Color.Transparent, Color(0xFFFF8CA6).copy(alpha = 0.24f))),
                            r * 0.94f, c, style = Stroke(width = size.minDimension * 0.018f)
                        )'''
if old_disc not in src:
    raise SystemExit("Vinyl base drawing block not found.")
src = src.replace(old_disc, new_disc, 1)

old_bar = '''                    drawLine(
                        color = if (i % 3 == 0) Color(0xFFFFA9BC).copy(alpha = alpha)
                            else Color.White.copy(alpha = alpha * 0.78f),
                        start = androidx.compose.ui.geometry.Offset(x, centerY - height),
                        end = androidx.compose.ui.geometry.Offset(x, centerY + height),
                        strokeWidth = barWidth,
                        cap = androidx.compose.ui.graphics.StrokeCap.Round
                    )'''
new_bar = '''                    val top = androidx.compose.ui.geometry.Offset(x, centerY - height)
                    val bottom = androidx.compose.ui.geometry.Offset(x, centerY + height)
                    drawLine(
                        color = Color(0xFFFF174F).copy(alpha = alpha * 0.34f),
                        start = androidx.compose.ui.geometry.Offset(x + barWidth * 0.38f, top.y + 5.dp.toPx()),
                        end = androidx.compose.ui.geometry.Offset(x + barWidth * 0.38f, bottom.y + 5.dp.toPx()),
                        strokeWidth = barWidth * 1.45f,
                        cap = androidx.compose.ui.graphics.StrokeCap.Round
                    )
                    drawLine(
                        brush = Brush.horizontalGradient(listOf(Color(0xFF8E1739), Color(0xFFFFB9C9), Color.White)),
                        start = top,
                        end = bottom,
                        strokeWidth = barWidth,
                        cap = androidx.compose.ui.graphics.StrokeCap.Round
                    )
                    drawLine(
                        color = Color.White.copy(alpha = alpha * 0.42f),
                        start = androidx.compose.ui.geometry.Offset(x - barWidth * 0.18f, top.y + 2.dp.toPx()),
                        end = androidx.compose.ui.geometry.Offset(x - barWidth * 0.18f, bottom.y - 2.dp.toPx()),
                        strokeWidth = max(1f, barWidth * 0.18f),
                        cap = androidx.compose.ui.graphics.StrokeCap.Round
                    )'''
if old_bar not in src:
    raise SystemExit("Player visualizer bar drawing block not found.")
src = src.replace(old_bar, new_bar, 1)

needle = '''            drawCircle(
                brush = Brush.radialGradient(
                    listOf(Color(0xFFFF668A).copy(alpha = (0.06f + mids * 0.25f) * active), Color.Transparent),
                    right, rightRadius
                ),
                radius = rightRadius, center = right
            )'''
extra = needle + '''
            for (layer in 0..2) {
                val ribbon = Path()
                val baseY = size.height * (0.78f + layer * 0.035f)
                val amplitude = size.height * (0.012f + bass * 0.055f) * (1f - layer * 0.18f)
                for (step in 0..96) {
                    val x = size.width * step / 96f
                    val sample = if (values.isEmpty()) 0f else values[(step * values.size / 97).coerceIn(0, values.lastIndex)]
                    val wave = kotlin.math.sin(step / 96f * Math.PI * 4.0 + layer * 0.8).toFloat()
                    val y = baseY + wave * amplitude + (sample - 0.2f) * size.height * 0.025f * active
                    if (step == 0) ribbon.moveTo(x, y) else ribbon.lineTo(x, y)
                }
                drawPath(ribbon, Color(0xFFFF174F).copy(alpha = (0.10f + bass * 0.16f) * active),
                    style = Stroke(width = 10f + layer * 2f, cap = androidx.compose.ui.graphics.StrokeCap.Round))
                drawPath(ribbon, Color(0xFFFFC2D0).copy(alpha = (0.12f + bass * 0.24f) * active),
                    style = Stroke(width = 2.2f + layer * 0.6f, cap = androidx.compose.ui.graphics.StrokeCap.Round))
            }'''
if needle not in src:
    raise SystemExit("Home reactive background insertion point not found.")
src = src.replace(needle, extra, 1)

g = g.replace("versionCode = 20", "versionCode = 21", 1)
g = g.replace('versionName = "1.4.9"', 'versionName = "1.5.0"', 1)
if 'versionName = "1.5.0"' not in g or "versionCode = 21" not in g:
    raise SystemExit("Could not set FADIS MUSIC 1.5.0 version metadata.")

activity.write_text(src)
gradle.write_text(g)
print("Applied FADIS MUSIC 1.5.0: restored bottom transport buttons, curved RED WHITE vinyl label, dimensional icons, and layered audio-reactive visuals.")
