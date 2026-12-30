from pathlib import Path
import re

root = Path("extracted")
activity = root / "app/src/main/java/ru/fadis/music/MainActivity.kt"
gradle = root / "app/build.gradle.kts"
settings = root / "settings.gradle.kts"
src = activity.read_text()
g = gradle.read_text()
cfg = settings.read_text()

# The current generated source already has no AcoustID implementation.
# Make this cleanup step idempotent: validate the absence instead of
# requiring a historical declaration that may already have been removed.
forbidden = [
    "AcoustID", "Acoustid-", "Fpcalc", "fpcalc",
    "identifyTrackBySound", "acoustidUserKey",
    "Личный ключ AcoustID", "chromaprint"
]
leftovers = [
    token for token in forbidden
    if token.lower() in src.lower()
    or token.lower() in g.lower()
    or token.lower() in cfg.lower()
]
if leftovers:
    raise SystemExit("Recognition cleanup incomplete: " + ", ".join(leftovers))

# Confirm the retired native module is not part of Gradle's build graph.
if 'implementation(project(":fpcalc"))' in g or 'include(":fpcalc")' in cfg:
    raise SystemExit("Chromaprint module is still referenced by Gradle.")

# Preserve the existing application and advance only the release version.
if 'versionName = "1.9.2"' in g and "versionCode = 28" in g:
    g = g.replace('versionName = "1.9.2"', 'versionName = "1.9.3"', 1)
    g = g.replace("versionCode = 28", "versionCode = 29", 1)
elif 'versionName = "1.9.3"' not in g or "versionCode = 29" not in g:
    raise SystemExit("Unexpected version baseline; refusing to overwrite it.")

gradle.write_text(g)

# Final static verification over the files used by the build.
src = activity.read_text()
g = gradle.read_text()
cfg = settings.read_text()
leftovers = [
    token for token in forbidden
    if token.lower() in src.lower()
    or token.lower() in g.lower()
    or token.lower() in cfg.lower()
]
if leftovers:
    raise SystemExit("Forbidden recognition references remain: " + ", ".join(leftovers))
if 'versionName = "1.9.3"' not in g or "versionCode = 29" not in g:
    raise SystemExit("Version 1.9.3 / 29 validation failed.")

print("AcoustID/Chromaprint absence validated; version 1.9.3 / 29 configured.")
