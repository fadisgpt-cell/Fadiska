from pathlib import Path
import re

root = Path("extracted/app/src/main/java/ru/fadis/music")
activity = root / "MainActivity.kt"
gradle = Path("extracted/app/build.gradle.kts")
src = activity.read_text()
g = gradle.read_text()

if 'versionName = "1.4.8"' not in g or "versionCode = 19" not in g:
    raise SystemExit("Expected 1.4.8 / code 19 baseline; refusing unsafe patch.")

# Remove the experimental spectral-flux onset detector. Keep the existing FFT
# spectrum for the full-screen visualizer and restore the proven bass response.
state = 'var beatCounter by remember { mutableIntStateOf(0) }'
if state not in src:
    raise SystemExit("Expected 1.4.8 beatCounter state not found.")
src = src.replace(state, "", 1)

src = src.replace(
    "DisposableEffect(audioSessionId, hasRecordPermission, player.currentMediaItem?.mediaId) {",
    "DisposableEffect(audioSessionId, hasRecordPermission) {", 1
)

flux_start = "            var previousMagnitudes = FloatArray(0)\n"
if flux_start not in src:
    raise SystemExit("Spectral-flux detector initialization not found.")
src = src.replace(flux_start, "", 1)
flux_start = "                    // Detect musical onsets from positive spectral changes across all bands.\n"
flux_end = "                    // Fast attack and slower release keep the spectrum display responsive.\n"
a = src.find(flux_start)
b = src.find(flux_end, a)
if a < 0 or b < 0:
    raise SystemExit("Could not locate complete spectral-flux callback block.")
tail = src[b + len(flux_end):]
spectrum_line = "                    spectrum = smoothSpectrum(spectrum, nextSpectrum)\\n"
if tail.startswith(spectrum_line):
    tail = tail[len(spectrum_line):]
src = src[:a] + "                    // Fast attack and slower release keep the display responsive without jitter.\\n                    spectrum = smoothSpectrum(spectrum, nextSpectrum)" + tail
# The replacement above retains the original spectrum update exactly once.
src = src.replace(
    "            beatCounter = beatCounter,\n",
    "", 1
)
src = src.replace(
    "visualLevel: Float, spectrum: List<Float>, beatCounter: Int, canSeek: Boolean,",
    "visualLevel: Float, spectrum: List<Float>, canSeek: Boolean,", 1
)

anim_start = "    val beatScale = remember { androidx.compose.animation.core.Animatable(1f) }\n"
anim_end = "    val animatedSeekPosition by animateFloatAsState(\n"
a = src.find(anim_start)
b = src.find(anim_end, a)
if a < 0 or b < 0:
    raise SystemExit("Could not locate beat-scale animation state.")
src = src[:a] + src[b:]

old_disc = """                    Canvas(Modifier.fillMaxSize().graphicsLayer {
                        rotationZ = discRotation
                        scaleX = beatScale.value
                        scaleY = beatScale.value
                    }) {"""
new_disc = """                    Canvas(Modifier.fillMaxSize().graphicsLayer {
                        rotationZ = discRotation
                        val bassPulse = ((animatedBass - 0.06f) / 0.94f).coerceIn(0f, 1f)
                        val scale = 1f + kotlin.math.sqrt(bassPulse) * 0.22f
                        scaleX = scale
                        scaleY = scale
                    }) {"""
if old_disc not in src:
    raise SystemExit("1.4.8 disc transform anchor not found.")
src = src.replace(old_disc, new_disc, 1)

old_rw = """                        modifier = Modifier.graphicsLayer {
                            rotationZ = discRotation
                            scaleX = beatScale.value
                            scaleY = beatScale.value
                        },"""
new_rw = """                        modifier = Modifier.graphicsLayer {
                            rotationZ = discRotation
                            val bassPulse = ((animatedBass - 0.06f) / 0.94f).coerceIn(0f, 1f)
                            val scale = 1f + kotlin.math.sqrt(bassPulse) * 0.22f
                            scaleX = scale
                            scaleY = scale
                        },"""
if old_rw not in src:
    raise SystemExit("Rotating RW label transform anchor not found.")
src = src.replace(old_rw, new_rw, 1)

checks = {
    "version baseline": 'versionName = "1.4.8"' in g and "versionCode = 19" in g,
    "experimental beat detector removed": "previousMagnitudes" not in src and "beatCounter" not in src and "normalizedFlux" not in src,
    "spectrum visualizer retained": "spectrum = smoothSpectrum(spectrum, nextSpectrum)" in src,
    "bass pulse restored": "kotlin.math.sqrt(bassPulse) * 0.22f" in src,
    "RW retained and rotates": '"RW"' in src and "rotationZ = discRotation" in src,
    "mini-player retained": "private fun MiniPlayer(" in src,
}
for name, ok in checks.items():
    print(f"{name}: {'OK' if ok else 'MISSING'}")
if not all(checks.values()):
    raise SystemExit("FADIS MUSIC 1.4.9 source validation failed.")

g = g.replace("versionCode = 19", "versionCode = 20", 1)
g = g.replace('versionName = "1.4.8"', 'versionName = "1.4.9"', 1)
if 'versionName = "1.4.9"' not in g or "versionCode = 20" not in g:
    raise SystemExit("Could not set version 1.4.9 / code 20.")
activity.write_text(src)
gradle.write_text(g)
print("Applied FADIS MUSIC 1.4.9: restored bass-reactive disc, kept RW, removed spectral-flux beat detector.")
