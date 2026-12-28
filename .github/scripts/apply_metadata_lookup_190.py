from pathlib import Path
import xml.etree.ElementTree as ET
p=Path("extracted/app/src/main/java/ru/fadis/music/MainActivity.kt")
g=Path("extracted/app/build.gradle.kts")
m=Path("extracted/app/src/main/AndroidManifest.xml")
s=p.read_text(); v=g.read_text()
if 'versionName = "1.8.0"' not in v or "versionCode = 25" not in v: raise SystemExit("Unexpected baseline")
for add,anchor in [
("import android.media.MediaMetadataRetriever\n","import android.media.audiofx.Visualizer\n"),
("import java.net.HttpURLConnection\nimport java.net.URL\nimport java.net.URLEncoder\n","import kotlin.math.sqrt\n"),
("import kotlinx.coroutines.Dispatchers\nimport kotlinx.coroutines.launch\nimport kotlinx.coroutines.withContext\n","import kotlinx.coroutines.delay\n")]:
 if add.splitlines()[0] not in s:
  if anchor not in s: raise SystemExit("Missing import anchor "+anchor)
  s=s.replace(anchor,anchor+add,1)
helper=r'''

private suspend fun resolveTrackMetadata(context: Context, track: Track): Track? = withContext(Dispatchers.IO) {
    fun valid(x:String?)=x.orEmpty().trim().let{it.isNotBlank() && !it.equals("<unknown>",true) &&
        !it.equals("unknown",true) && !it.contains("неизвест",true) && !it.contains("unknown artist",true) && !it.equals("various artists",true) && !it.equals("без названия",true)}
    fun clean(x:String?)=x.orEmpty().replace(Regex("\\.[^.]+$"),"").replace('_',' ').trim()
    fun split(x:String):Pair<String,String>? {
        for(sep in listOf(" - "," — "," – "," | ")) { val i=x.indexOf(sep)
            if(i>1 && i<x.length-sep.length-1) return x.substring(0,i).trim() to x.substring(i+sep.length).trim()
        }; return null
    }
    val r=MediaMetadataRetriever()
    var et=""; var ea=""; var eb=""; var ey=""
    try { r.setDataSource(context,track.uri)
        et=clean(r.extractMetadata(MediaMetadataRetriever.METADATA_KEY_TITLE))
        ea=clean(r.extractMetadata(MediaMetadataRetriever.METADATA_KEY_ARTIST))
        eb=clean(r.extractMetadata(MediaMetadataRetriever.METADATA_KEY_ALBUM))
        ey=r.extractMetadata(MediaMetadataRetriever.METADATA_KEY_YEAR).orEmpty().take(4)
    } catch(_:Exception){} finally { try{r.release()}catch(_:Exception){} }
    var fn=""
    try { context.contentResolver.query(track.uri,arrayOf(android.provider.OpenableColumns.DISPLAY_NAME),null,null,null)?.use{
        if(it.moveToFirst()) fn=clean(it.getString(0))
    }}catch(_:Exception){}
    var title=et.takeIf{valid(it)} ?: clean(track.title).takeIf{valid(it)} ?: fn
    var artist=ea.takeIf{valid(it)} ?: clean(track.artist).takeIf{valid(it)}.orEmpty()
    val pair=split(title) ?: split(fn)
    if(pair!=null && artist.isBlank()){artist=pair.first;title=pair.second}
    if(title.isBlank()) return@withContext null
    val termTitle=title.replace("\""," ").replace("\\"," ")
    val termArtist=artist.replace("\""," ").replace("\\"," ")
    val q=if(artist.isNotBlank()) "recording:\"$termTitle\" AND artist:\"$termArtist\"" else "recording:\"$termTitle\""
    var result:Track?=null; var c:HttpURLConnection?=null
    try {
        val url="https://musicbrainz.org/ws/2/recording/?query="+URLEncoder.encode(q,"UTF-8")+"&fmt=json&limit=5"
        c=URL(url).openConnection() as HttpURLConnection
        c.requestMethod="GET";c.connectTimeout=7000;c.readTimeout=7000
        c.setRequestProperty("Accept","application/json")
        c.setRequestProperty("User-Agent","FADIS-MUSIC/1.9.1 (Android metadata lookup)")
        if(c.responseCode==200){
            val arr=JSONObject(c.inputStream.bufferedReader(Charsets.UTF_8).use{it.readText()}).optJSONArray("recordings") ?: JSONArray()
            var best=0
            for(i in 0 until arr.length()){
                val row=arr.optJSONObject(i)?:continue; val score=row.optInt("score",0)
                if(score<=best) continue
                val name=row.optString("title").trim(); val credits=row.optJSONArray("artist-credit")?:JSONArray()
                val artists=(0 until credits.length()).mapNotNull{credits.optJSONObject(it)?.optJSONObject("artist")?.optString("name")?.takeIf{n->n.isNotBlank()}}
                val who=artists.joinToString(", ")
                if(name.isNotBlank() && who.isNotBlank()){
                    best=score
                    val rel=row.optJSONArray("releases")?.optJSONObject(0)
                    if(score>=85) result=track.copy(title=name,artist=who,
                        album=rel?.optString("title")?.takeUnless{it=="null"}.orEmpty().ifBlank{eb.ifBlank{track.album}},
                        year=rel?.optString("date").orEmpty().take(4).ifBlank{ey.ifBlank{track.year}})
                }
            }
        }
    }catch(_:Exception){}finally{c?.disconnect()}
    result ?: if(valid(et)&&valid(ea)&&(et!=track.title||ea!=track.artist||eb!=track.album))
        track.copy(title=et,artist=ea,album=eb.ifBlank{track.album},year=ey.ifBlank{track.year})
    else if(pair!=null&&(track.title.contains(" - ")||!valid(track.artist))) track.copy(title=pair.second,artist=pair.first)
    else null
}
'''
if "private suspend fun resolveTrackMetadata(" not in s:
 if "\nprivate data class Station(" not in s: raise SystemExit("Track helper anchor missing")
 s=s.replace("\nprivate data class Station(",helper+"\nprivate data class Station(",1)
old='''    val prefs = context.getSharedPreferences("track_metadata", Context.MODE_PRIVATE)
    tracks = found.map { t ->
        t.copy(
            title = prefs.getString("@{t.id}_title", t.title) ?: t.title,
            artist = prefs.getString("@{t.id}_artist", t.artist) ?: t.artist,
            album = prefs.getString("@{t.id}_album", t.album) ?: t.album,
            year = prefs.getString("@{t.id}_year", t.year) ?: t.year
        )
    }'''
new='''    val prefs = context.getSharedPreferences("track_metadata", Context.MODE_PRIVATE)
    val auto = context.getSharedPreferences("auto_metadata", Context.MODE_PRIVATE)
    tracks = found.map { t -> t.copy(
        title = prefs.getString("@{t.id}_title", null) ?: auto.getString("@{t.id}_title", null) ?: t.title,
        artist = prefs.getString("@{t.id}_artist", null) ?: auto.getString("@{t.id}_artist", null) ?: t.artist,
        album = prefs.getString("@{t.id}_album", null) ?: auto.getString("@{t.id}_album", null) ?: t.album,
        year = prefs.getString("@{t.id}_year", null) ?: auto.getString("@{t.id}_year", null) ?: t.year
    ) }'''
old=old.replace('@{', chr(36)+'{')
if old in s:s=s.replace(old,new,1)
elif 'getSharedPreferences("auto_metadata"' not in s: raise SystemExit("Track cache overlay anchor missing")
anchor="val latestCurrentTrack by rememberUpdatedState(currentTrack)"
if "val metadataScope = rememberCoroutineScope()" not in s:
 s=s.replace(anchor,anchor+'''
val metadataScope = rememberCoroutineScope()
val metadataPrefs = remember(context) { context.getSharedPreferences("auto_metadata", Context.MODE_PRIVATE) }
val metadataManualPrefs = remember(context) { context.getSharedPreferences("track_metadata", Context.MODE_PRIVATE) }
val metadataInFlight = remember { mutableSetOf<Long>() }
''',1)
old2='''                currentTrack = selectedTrack
                currentStation = null
                duration = resolvedDuration(selectedTrack)'''
new2='''                currentTrack = selectedTrack
                currentStation = null
                duration = resolvedDuration(selectedTrack)
                if (selectedTrack != null && metadataManualPrefs.getString("@{selectedTrack.id}_title", null) == null &&
                    !metadataPrefs.getBoolean("@{selectedTrack.id}_checked", false) && metadataInFlight.add(selectedTrack.id)) {
                    val t = selectedTrack
                    metadataScope.launch {
                        try {
                            val waitMs = synchronized(metadataPrefs) {
                                val now = System.currentTimeMillis()
                                val next = maxOf(now, metadataPrefs.getLong("_last_request_at", 0L) + 1100L)
                                metadataPrefs.edit().putLong("_last_request_at", next).apply()
                                (next - now).coerceAtLeast(0L)
                            }
                            delay(waitMs)
                            val fixed = resolveTrackMetadata(context, t)
                            if (fixed != null) {
                                metadataPrefs.edit().putString("@{t.id}_title",fixed.title).putString("@{t.id}_artist",fixed.artist)
                                    .putString("@{t.id}_album",fixed.album).putString("@{t.id}_year",fixed.year)
                                    .putBoolean("@{t.id}_checked",true).apply()
                                if (fixed.title != t.title || fixed.artist != t.artist || fixed.album != t.album || fixed.year != t.year) {
                                    tracks = tracks.map { if(it.id==t.id) fixed else it }
                                    if(currentTrack?.id==t.id) currentTrack=fixed
                                    message="Метаданные уточнены: @{fixed.artist} — @{fixed.title}"
                                }
                            } else { /* no confident match; retry on a later play */ }
                        } finally { metadataInFlight.remove(t.id) }
                    }
                }'''
old2=old2.replace('@{', chr(36)+'{')
if old2 in s:s=s.replace(old2,new2,1)
elif "metadataInFlight.add(selectedTrack.id)" not in s: raise SystemExit("Transition anchor missing")
manual='''                    context.getSharedPreferences("track_metadata", Context.MODE_PRIVATE).edit()
                        .putString("@{track.id}_title", editTitle)'''
manual=manual.replace('@{', chr(36)+'{')
if manual in s:s=s.replace(manual,'''                    context.getSharedPreferences("auto_metadata", Context.MODE_PRIVATE).edit().remove("@{track.id}_checked").apply()
                    context.getSharedPreferences("track_metadata", Context.MODE_PRIVATE).edit()
                        .putString("@{track.id}_title", editTitle)''',1)
s=s.replace("@{",chr(36)+"{")
v=v.replace("versionCode = 25","versionCode = 27",1).replace('versionName = "1.8.0"','versionName = "1.9.1"',1)
if 'versionName = "1.9.1"' not in v or "versionCode = 27" not in v:raise SystemExit("Version update failed")
ET.register_namespace("android","http://schemas.android.com/apk/res/android")
tree=ET.parse(m);root=tree.getroot();ns="{http://schemas.android.com/apk/res/android}"
if not any(x.tag=="uses-permission" and x.get(ns+"name")=="android.permission.INTERNET" for x in root):
 root.insert(0,ET.Element("uses-permission",{ns+"name":"android.permission.INTERNET"}))
tree.write(m,encoding="utf-8",xml_declaration=True)
s=s.replace('Text("Версия 1.4.0"', 'Text("Версия 1.9.1"')
p.write_text(s);g.write_text(v)
checks={"resolver":"musicbrainz.org/ws/2/recording/" in s,"embedded tags":"MediaMetadataRetriever.METADATA_KEY_TITLE" in s,
"confidence":"score>=85" in s,"cache":'getSharedPreferences("auto_metadata"' in s,
"async":"metadataScope.launch" in s and "withContext(Dispatchers.IO)" in s,
"permission":any(x.tag=="uses-permission" and x.get(ns+"name")=="android.permission.INTERNET" for x in root),
"version":'versionName = "1.9.1"' in v and "versionCode = 27" in v}
for k,x in checks.items():print(k, "OK" if x else "MISSING")
if not all(checks.values()):raise SystemExit("Metadata patch checks failed")
