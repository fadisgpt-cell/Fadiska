from pathlib import Path
import re

root = Path("extracted/app/src/main/java/ru/fadis/music")
activity = root / "MainActivity.kt"
gradle = Path("extracted/app/build.gradle.kts")
src = activity.read_text()
g = gradle.read_text()

if 'versionName = "1.4.6"' not in g or "versionCode = 17" not in g:
    raise SystemExit("Expected 1.4.6 / code 17 baseline; refusing unsafe patch.")

def normalize_text_calls(source: str) -> str:
    out = []
    pos = 0
    while True:
        start = source.find("Text(", pos)
        if start < 0:
            out.append(source[pos:])
            break
        out.append(source[pos:start])
        depth = 0
        in_string = False
        escaped = False
        end = None
        for j in range(start + 5, len(source)):
            ch = source[j]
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
                if depth == 0:
                    end = j + 1
                    break
                depth -= 1
        if end is None:
            raise SystemExit("Unbalanced Text() call while normalizing colors.")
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
        has_color = False
        normalized = []
        for arg in args:
            if re.match(r"\s*color\s*=", arg):
                has_color = True
                arg = re.sub(r"^(\s*color\s*=).*$", r"\1 Color(0xFFF7F3F5)", arg, flags=re.S)
            normalized.append(arg)
        if not has_color:
            normalized.append(" color = Color(0xFFF7F3F5)")
        out.append("Text(" + ",".join(normalized) + ")")
        pos = end
    return "".join(out)

src = normalize_text_calls(src)

old_home = '''        Row(horizontalArrangement = Arrangement.spacedBy(11.dp)) {
            HomeMenuCard("Эквалайзер", "Настрой звучание", Icons.Default.Tune, Modifier.weight(1f), onOpenSettings)
            HomeMenuCard("Настройки", "Параметры плеера", Icons.Default.Settings, Modifier.weight(1f), onOpenSettings)
        }'''
new_home = '''        Row(horizontalArrangement = Arrangement.spacedBy(11.dp)) {
            HomeMenuCard("Настройки", "Эквалайзер и параметры плеера", Icons.Default.Settings, Modifier.fillMaxWidth(), onOpenSettings)
        }'''
if old_home not in src:
    raise SystemExit("Expected home Equalizer/Settings tile row not found; refusing unsafe removal.")
src = src.replace(old_home, new_home, 1)

old_eq_slider = '''Slider(value = value, onValueChange = { onBandChange(index, it) },
valueRange = -1f..1f, modifier = Modifier.weight(1f))'''
new_eq_slider = '''Slider(value = value, onValueChange = { onBandChange(index, it) },
valueRange = -1f..1f, modifier = Modifier.weight(1f),
colors = SliderDefaults.colors(thumbColor = Color.White, activeTrackColor = Color(0xFFFF5579), inactiveTrackColor = Color(0x66FFFFFF)))'''
if old_eq_slider not in src:
    raise SystemExit("Expected equalizer Slider call not found.")
src = src.replace(old_eq_slider, new_eq_slider, 1)

old_scale = "val scale = 1f + animatedBass * 0.055f"
new_scale = """val bassPulse = ((animatedBass - 0.06f) / 0.94f).coerceIn(0f, 1f)
                        val scale = 1f + kotlin.math.sqrt(bassPulse) * 0.22f"""
if old_scale not in src:
    raise SystemExit("Existing vinyl bass scale anchor not found.")
src = src.replace(old_scale, new_scale, 1)

replacements = [
    ('Text(title.ifBlank { "Без названия" }, color = Color(0xFFF7F3F5), fontSize = 22.sp,',
     'Text(title.ifBlank { "Без названия" }, modifier = Modifier.graphicsLayer { translationY = -18.dp.toPx() }, color = Color(0xFFF7F3F5), fontSize = 22.sp,'),
    ('Text(subtitle.ifBlank { "Неизвестный исполнитель" }, color = Color(0xFFF7F3F5),',
     'Text(subtitle.ifBlank { "Неизвестный исполнитель" }, modifier = Modifier.graphicsLayer { translationY = -18.dp.toPx() }, color = Color(0xFFF7F3F5),'),
    ('                Spacer(Modifier.height(14.dp))',
     '                Spacer(Modifier.height(14.dp).graphicsLayer { translationY = -18.dp.toPx() })'),
    ('                Spacer(Modifier.height(7.dp))',
     '                Spacer(Modifier.height(7.dp).graphicsLayer { translationY = -18.dp.toPx() })'),
    ('                Slider(\n                    value = animatedSeekPosition,',
     '                Slider(\n                    value = animatedSeekPosition,\n                    modifier = Modifier.graphicsLayer { translationY = -18.dp.toPx() },'),
    ('                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {\n                    Text(formatTime(sliderPosition.toLong())',
     '                Row(Modifier.fillMaxWidth().graphicsLayer { translationY = -18.dp.toPx() }, horizontalArrangement = Arrangement.SpaceBetween) {\n                    Text(formatTime(sliderPosition.toLong())'),
    ('                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceEvenly, verticalAlignment = Alignment.CenterVertically) {',
     '                Row(Modifier.fillMaxWidth().graphicsLayer { translationY = -18.dp.toPx() }, horizontalArrangement = Arrangement.SpaceEvenly, verticalAlignment = Alignment.CenterVertically) {'),
    ('                Text("Удерживайте «Вперёд» для ускорения 3× · $speedLabel", color = Color(0xFFF7F3F5), fontSize = 10.sp)',
     '                Text("Удерживайте «Вперёд» для ускорения 3× · $speedLabel", modifier = Modifier.graphicsLayer { translationY = -18.dp.toPx() }, color = Color(0xFFF7F3F5), fontSize = 10.sp)'),
    ('                Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {\n                    Icon(Icons.Default.VolumeDown',
     '                Row(Modifier.fillMaxWidth().graphicsLayer { translationY = -18.dp.toPx() }, verticalAlignment = Alignment.CenterVertically) {\n                    Icon(Icons.Default.VolumeDown'),
]
for old, new in replacements:
    if old not in src:
        raise SystemExit("Player layout anchor not found: " + old[:90].replace("\n", " "))
    src = src.replace(old, new, 1)

checks = {
    "home Equalizer tile removed": 'HomeMenuCard("Эквалайзер"' not in src,
    "Settings tile retained": 'HomeMenuCard("Настройки"' in src,
    "equalizer remains in settings": 'private fun SettingsPage(' in src and 'bands.forEachIndexed' in src,
    "radio station labels remain": 'Text(station.name' in src,
    "equalizer frequency labels remain": 'bandLabels.getOrNull(index)' in src,
    "high contrast equalizer slider": 'inactiveTrackColor = Color(0x66FFFFFF)))' in src,
    "strong bass expansion": 'kotlin.math.sqrt(bassPulse) * 0.22f' in src,
    "player controls shifted": src.count('translationY = -18.dp.toPx()') >= 9,
    "text foregrounds normalized": src.count('color = Color(0xFFF7F3F5)') >= 30,
}
for label, ok in checks.items():
    print(f"{label}: {'OK' if ok else 'MISSING'}")
if not all(checks.values()):
    raise SystemExit("FADIS MUSIC 1.4.7 source validation failed; files were not written.")

activity.write_text(src)
g = g.replace("versionCode = 17", "versionCode = 18", 1)
g = g.replace('versionName = "1.4.6"', 'versionName = "1.4.7"', 1)
if 'versionName = "1.4.7"' not in g or "versionCode = 18" not in g:
    raise SystemExit("Could not set version 1.4.7 / code 18.")
gradle.write_text(g)
print("Applied FADIS MUSIC 1.4.7: global light text, removed home EQ tile, stronger bass-reactive disc, raised player controls.")
