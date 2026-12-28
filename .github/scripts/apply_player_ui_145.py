from pathlib import Path
import re

root = Path("extracted/app/src/main/java/ru/fadis/music")
activity = root / "MainActivity.kt"
gradle = Path("extracted/app/build.gradle.kts")
src = activity.read_text()

if 'versionName = "1.4.4"' not in gradle.read_text() or "versionCode = 15" not in gradle.read_text():
    raise SystemExit("Expected 1.4.4 / code 15 baseline; refusing unsafe patch.")

# Remove the complete Telegram card from HomeDashboard by balancing its Surface parentheses.
home_start = src.index("@Composable\nprivate fun HomeDashboard(")
home_end = src.index("\n\n@Composable\nprivate fun HomeMenuCard(", home_start)
home = src[home_start:home_end]
telegram = home.find('Text("Наш Telegram"')
if telegram < 0:
    raise SystemExit("Telegram card text not found in HomeDashboard.")
surface_start = home.rfind("Surface(", 0, telegram)
if surface_start < 0:
    raise SystemExit("Telegram Surface start not found.")
depth = 0
in_string = False
escaped = False
surface_end = None
for i in range(surface_start, len(home)):
    ch = home[i]
    if in_string:
        if escaped:
            escaped = False
        elif ch == "\\":
            escaped = True
        elif ch == '"':
            in_string = False
        continue
    if ch == '"':
        in_string = True
    elif ch == '(':
        depth += 1
    elif ch == ')':
        depth -= 1
        if depth == 0:
            surface_end = i + 1
            break
if surface_end is None:
    raise SystemExit("Could not balance Telegram card Surface arguments.")
# Surface uses a trailing content lambda; include its complete balanced block too.
while surface_end < len(home) and home[surface_end].isspace():
    surface_end += 1
if surface_end < len(home) and home[surface_end] == "{":
    brace_depth = 0
    in_string = False
    escaped = False
    block_end = None
    for i in range(surface_end, len(home)):
        ch = home[i]
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "{":
            brace_depth += 1
        elif ch == "}":
            brace_depth -= 1
            if brace_depth == 0:
                block_end = i + 1
                break
    if block_end is None:
        raise SystemExit("Could not balance Telegram card content lambda.")
    surface_end = block_end
line_start = home.rfind("\n", 0, surface_start) + 1
line_end = home.find("\n", surface_end)
if line_end < 0:
    raise SystemExit("Could not locate end of Telegram card line.")
home = home[:line_start] + home[line_end + 1:]
src = src[:home_start] + home + src[home_end:]

# Make the song/artist text in the fixed bottom mini-player open the full-screen player.
home_start = src.index("@Composable\nprivate fun HomeDashboard(")
home_end = src.index("\n\n@Composable\nprivate fun HomeMenuCard(", home_start)
home = src[home_start:home_end]
old = 'Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {'
new = 'Column(Modifier.weight(1f).clickable { onOpenPlayer() }, verticalArrangement = Arrangement.spacedBy(2.dp)) {'
if old not in home:
    raise SystemExit("Bottom player title/artist column not found.")
home = home.replace(old, new, 1)
src = src[:home_start] + home + src[home_end:]

# Add an audio-reactive, full-screen spectrum/wave layer behind the player controls.
anchor = '''            Column(
                Modifier.fillMaxSize().statusBarsPadding().navigationBarsPadding().padding(horizontal = 20.dp, vertical = 7.dp),'''
visualizer = r'''            Canvas(Modifier.fillMaxSize()) {
                val count = 64
                val centerY = size.height * 0.43f
                val barWidth = size.width / (count * 1.75f)
                for (i in 0 until count) {
                    val sampleIndex = if (spectrum.isEmpty()) 0 else
                        (i * spectrum.size / count).coerceIn(0, spectrum.lastIndex)
                    val level = if (spectrum.isEmpty()) 0.04f else spectrum[sampleIndex].coerceIn(0f, 1f)
                    val envelope = (0.10f + level * 0.90f) * if (player.isPlaying) 1f else 0.18f
                    val height = size.height * (0.025f + envelope * 0.24f)
                    val x = (i + 0.5f) * size.width / count
                    val alpha = (0.13f + envelope * 0.36f).coerceIn(0.12f, 0.52f)
                    drawLine(
                        color = if (i % 3 == 0) Color(0xFFFFA9BC).copy(alpha = alpha)
                            else Color.White.copy(alpha = alpha * 0.78f),
                        start = androidx.compose.ui.geometry.Offset(x, centerY - height),
                        end = androidx.compose.ui.geometry.Offset(x, centerY + height),
                        strokeWidth = barWidth,
                        cap = androidx.compose.ui.graphics.StrokeCap.Round
                    )
                }
                val glow = (spectrum.maxOrNull() ?: 0.04f).coerceIn(0.04f, 1f)
                val glowRadius = size.width * (0.34f + glow * 0.18f)
                drawCircle(
                    brush = Brush.radialGradient(
                        listOf(Color(0xFFFF315F).copy(alpha = 0.04f + glow * 0.13f), Color.Transparent),
                        androidx.compose.ui.geometry.Offset(size.width / 2f, centerY),
                        glowRadius
                    ),
                    radius = glowRadius,
                    center = androidx.compose.ui.geometry.Offset(size.width / 2f, centerY)
                )
            }
            Column(
                Modifier.fillMaxSize().statusBarsPadding().navigationBarsPadding().padding(horizontal = 20.dp, vertical = 7.dp),'''
if anchor not in src:
    raise SystemExit("Fullscreen player content anchor not found.")
src = src.replace(anchor, visualizer, 1)

# Explicit Text colors are restricted to white and white-gray. Defaults inherit the dark theme.
def transform_text_calls(source):
    out = []
    pos = 0
    while True:
        start = source.find("Text(", pos)
        if start < 0:
            out.append(source[pos:])
            break
        out.append(source[pos:start])
        depth = 0
        in_str = False
        esc = False
        end = None
        for j in range(start + 5, len(source)):
            ch = source[j]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
                continue
            if ch == '"':
                in_str = True
            elif ch == '(':
                depth += 1
            elif ch == ')':
                if depth == 0:
                    end = j + 1
                    break
                depth -= 1
        if end is None:
            raise SystemExit("Unbalanced Text() call while normalizing text colors.")
        call = source[start:end]
        inner = call[5:-1]
        args = []
        chunk_start = 0
        paren_depth = brace_depth = bracket_depth = 0
        in_arg_string = False
        arg_escaped = False
        for k, ch in enumerate(inner):
            if in_arg_string:
                if arg_escaped:
                    arg_escaped = False
                elif ch == "\\":
                    arg_escaped = True
                elif ch == '"':
                    in_arg_string = False
                continue
            if ch == '"':
                in_arg_string = True
            elif ch == "(":
                paren_depth += 1
            elif ch == ")":
                paren_depth -= 1
            elif ch == "{":
                brace_depth += 1
            elif ch == "}":
                brace_depth -= 1
            elif ch == "[":
                bracket_depth += 1
            elif ch == "]":
                bracket_depth -= 1
            elif ch == "," and paren_depth == 0 and brace_depth == 0 and bracket_depth == 0:
                args.append(inner[chunk_start:k])
                chunk_start = k + 1
        args.append(inner[chunk_start:])
        normalized = []
        for arg in args:
            if re.match(r"\s*color\s*=", arg):
                arg = re.sub(r"^(\s*color\s*=).*$", r"\1 Color(0xFFF7F3F5)", arg, flags=re.S)
            normalized.append(arg)
        call = "Text(" + ",".join(normalized) + ")"
        out.append(call)
        pos = end
    return "".join(out)

src = transform_text_calls(src)
src = src.replace("Color.Gray", "Color(0xFFBEB2B8)").replace("Color.DarkGray", "Color(0xFFBEB2B8)")
# The dark theme also governs default Text, dialog, menu and text-field foregrounds.
src = src.replace(
    "onSurface = Color(0xFFFFF7FA)",
    "onSurface = Color(0xFFF7F3F5),\n                  onSurfaceVariant = Color(0xFFBEB2B8)"
)
if "onSurfaceVariant = Color(0xFFBEB2B8)" not in src:
    # Some earlier theme revisions may use a different onSurface literal.
    theme_anchor = "onSurface = Color(0xFFFFF7FA)"
    if theme_anchor in src:
        src = src.replace(theme_anchor, theme_anchor + ",\n                  onSurfaceVariant = Color(0xFFBEB2B8)", 1)

# Ensure the full-screen spectrum uses the live spectrum data and that the bottom title is clickable.
if 'Column(Modifier.weight(1f).clickable { onOpenPlayer() }' not in src:
    raise SystemExit("Bottom mini-player click handler verification failed.")
if 'Text("Наш Telegram"' in src:
    raise SystemExit("Telegram card was not fully removed.")
if 'val count = 64' not in src or 'spectrum[sampleIndex]' not in src:
    raise SystemExit("Full-screen audio visualizer verification failed.")
if "Color.Gray" in src or "Color.DarkGray" in src:
    raise SystemExit("Legacy gray text/icon colors remain; review required.")

activity.write_text(src)
g = gradle.read_text()
g = g.replace("versionCode = 15", "versionCode = 16", 1)
g = g.replace('versionName = "1.4.4"', 'versionName = "1.4.5"', 1)
if 'versionName = "1.4.5"' not in g or "versionCode = 16" not in g:
    raise SystemExit("Could not set version 1.4.5 / code 16.")
gradle.write_text(g)
print("Applied 1.4.5: white/white-gray text, removed Telegram card, clickable bottom player title, fullscreen live spectrum.")

# Trigger build with the workflow step committed after this patch.
