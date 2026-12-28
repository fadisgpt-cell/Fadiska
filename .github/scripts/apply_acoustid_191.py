from pathlib import Path

root=Path("extracted")
p=root/"app/src/main/java/ru/fadis/music/MainActivity.kt"
g=root/"app/build.gradle.kts"
settings=root/"settings.gradle.kts"
s=p.read_text(); gradle=g.read_text(); cfg=settings.read_text()
if 'versionName = "1.9.1"' not in gradle or "versionCode = 27" not in gradle:
    raise SystemExit("Expected 1.9.1 source baseline.")

if 'com.github.cy745:fpcalc:75daa4514f' not in gradle:
    gradle=gradle.replace("dependencies {","dependencies {\n    implementation(\"com.github.cy745:fpcalc:75daa4514f\")",1)
if "https://jitpack.io" not in cfg:
    pos=cfg.find("dependencyResolutionManagement {")
    repo=cfg.find("mavenCentral()",pos)
    if pos<0 or repo<0: raise SystemExit("Dependency repository anchor missing.")
    end=repo+len("mavenCentral()")
    cfg=cfg[:end]+'\n        maven(url = "https://jitpack.io")'+cfg[end:]

for line,anchor in [
    ("import com.lalilu.fpcalc.Fpcalc\n","import androidx.media3.session.SessionToken\n"),
    ("import com.lalilu.fpcalc.FpcalcParams\n","import com.lalilu.fpcalc.Fpcalc\n")
]:
    if line.strip() not in s:
        if anchor not in s: raise SystemExit("Fpcalc import anchor missing: "+anchor)
        s=s.replace(anchor,anchor+line,1)

helper=r"""

private const val ACOUSTID_APPLICATION_KEY = "0doJCPDBiR"
private data class AudioMatch(val title:String,val artist:String,val album:String,val score:Double)

private suspend fun identifyTrackBySound(context:Context, track:Track, userKey:String):List<AudioMatch> =
    withContext(Dispatchers.IO) {
        val pfd=context.contentResolver.openFileDescriptor(track.uri,"r")
            ?: throw IllegalStateException("Не удалось открыть аудиофайл")
        val fp=pfd.use { Fpcalc.calc(FpcalcParams(targetFd=it.fd,gMaxDuration=120)) }
        val fingerprint=fp.fingerprint?.takeIf{it.isNotBlank()}
            ?: throw IllegalStateException(fp.errorMessage?.takeIf{it.isNotBlank()} ?: "Chromaprint не создал отпечаток")
        val duration=(fp.sourceDurationMs/1000L).takeIf{it>0L} ?: (track.duration/1000L)
        if(duration<=0L) throw IllegalStateException("Не удалось определить длительность трека")
        val c=URL("https://api.acoustid.org/v2/lookup").openConnection() as HttpURLConnection
        try {
            c.requestMethod="POST"; c.connectTimeout=15000; c.readTimeout=20000; c.doOutput=true
            c.setRequestProperty("Accept","application/json")
            c.setRequestProperty("Content-Type","application/x-www-form-urlencoded; charset=UTF-8")
            c.setRequestProperty("Acoustid-App-Key",ACOUSTID_APPLICATION_KEY)
            if(userKey.isNotBlank()) c.setRequestProperty("Acoustid-User-Key",userKey.trim())
            val body="duration="+duration+"&fingerprint="+URLEncoder.encode(fingerprint,"UTF-8")+
                "&meta="+URLEncoder.encode("recordings+releasegroups+compress","UTF-8")
            c.outputStream.bufferedWriter(Charsets.UTF_8).use{it.write(body)}
            val code=c.responseCode
            val stream=if(code in 200..299)c.inputStream else c.errorStream
            val raw=stream?.bufferedReader(Charsets.UTF_8)?.use{it.readText()}.orEmpty()
            if(code==429) throw IllegalStateException("AcoustID ограничил запросы. Повтори позже.")
            if(code !in 200..299) throw IllegalStateException("AcoustID: HTTP "+code)
            val json=JSONObject(raw)
            if(json.optString("status")!="ok") {
                val err=json.optJSONObject("error")
                if(err?.optInt("code")==21) throw IllegalStateException("Добавь личный ключ AcoustID в настройках.")
                throw IllegalStateException(err?.optString("message")?.takeIf{it.isNotBlank()} ?: "Ошибка AcoustID")
            }
            val found=linkedMapOf<String,AudioMatch>()
            val results=json.optJSONArray("results") ?: JSONArray()
            for(i in 0 until results.length()) {
                val result=results.optJSONObject(i) ?: continue
                val score=result.optDouble("score",0.0).coerceIn(0.0,1.0)
                if(score<0.45) continue
                val recordings=result.optJSONArray("recordings") ?: continue
                for(j in 0 until recordings.length()) {
                    val rec=recordings.optJSONObject(j) ?: continue
                    val title=rec.optString("title").trim()
                    val artists=rec.optJSONArray("artists") ?: JSONArray()
                    val artist=(0 until artists.length()).mapNotNull{artists.optJSONObject(it)?.optString("name")?.takeIf{v->v.isNotBlank()}}.distinct().joinToString(", ")
                    if(title.isBlank() || artist.isBlank()) continue
                    val groups=rec.optJSONArray("releasegroups") ?: JSONArray()
                    val album=(0 until groups.length()).mapNotNull{groups.optJSONObject(it)?.optString("title")?.takeIf{v->v.isNotBlank()}}.firstOrNull().orEmpty()
                    val key=artist+"|"+title
                    val item=AudioMatch(title,artist,album,score)
                    if(found[key]==null || found[key]!!.score<score) found[key]=item
                }
            }
            found.values.sortedByDescending{it.score}.take(5)
        } finally { c.disconnect() }
    }
"""
if "private suspend fun identifyTrackBySound(" not in s:
    marker="private data class Station("
    if marker not in s: raise SystemExit("Station anchor missing.")
    s=s.replace(marker,helper+"\n"+marker,1)

anchor='var message by remember { mutableStateOf("Готов к воспроизведению") }'
if anchor not in s: raise SystemExit("Message state anchor missing.")
if "var acoustidUserKey by remember" not in s:
    s=s.replace(anchor,anchor+"""
var acoustidUserKey by remember {
    mutableStateOf(context.getSharedPreferences("acoustid", Context.MODE_PRIVATE).getString("user_key","").orEmpty())
}
var identifyTrack by remember { mutableStateOf<Track?>(null) }
var identifyCandidates by remember { mutableStateOf<List<AudioMatch>>(emptyList()) }
var identifySelectedIndex by remember { mutableIntStateOf(0) }
var identifyLoading by remember { mutableStateOf(false) }
var identifyStatus by remember { mutableStateOf("") }
val identifyScope = rememberCoroutineScope()
""",1)

call='onImportBackup = { importBackupLauncher.launch(arrayOf("application/json", "text/json")) }'
if call not in s: raise SystemExit("SettingsPage call anchor missing.")
if "acoustidUserKey = acoustidUserKey" not in s:
    s=s.replace(call,call+""",
                    acoustidUserKey = acoustidUserKey,
                    onAcoustidUserKeyChange = { value ->
                        acoustidUserKey = value
                        context.getSharedPreferences("acoustid", Context.MODE_PRIVATE).edit().putString("user_key",value.trim()).apply()
                    }""",1)

sig='onExportBackup: () -> Unit,\nonImportBackup: () -> Unit\n) {'
if sig not in s: raise SystemExit("SettingsPage signature missing.")
s=s.replace(sig,'onExportBackup: () -> Unit,\nonImportBackup: () -> Unit,\nacoustidUserKey: String,\nonAcoustidUserKeyChange: (String) -> Unit\n) {',1)

ui='Text("Готовые режимы", color = Color.White, fontWeight = FontWeight.Bold, modifier = Modifier.padding(top = 10.dp))'
if "Личный ключ AcoustID" not in s:
    if ui not in s: raise SystemExit("Settings UI anchor missing.")
    s=s.replace(ui,'''Text("Распознавание по звучанию", color = Color.White, fontWeight = FontWeight.Bold, modifier = Modifier.padding(top = 12.dp))
OutlinedTextField(
    value = acoustidUserKey, onValueChange = onAcoustidUserKeyChange,
    modifier = Modifier.fillMaxWidth(), singleLine = true,
    label = { Text("Личный ключ AcoustID") },
    placeholder = { Text("Вставь пользовательский API key") },
    supportingText = { Text("Понадобится с 1 января 2027 года. Получить: acoustid.org/api-key") },
    colors = OutlinedTextFieldDefaults.colors(
        focusedTextColor = Color.White, unfocusedTextColor = Color.White,
        focusedBorderColor = Color(0xFFFF5579), unfocusedBorderColor = Color(0xFF704052),
        focusedLabelColor = Color(0xFFFF9DB2), unfocusedLabelColor = Color(0xFFD8C5CC)
    )
)
''' + ui,1)

confirm='confirmButton = { TextButton(onClick = { details = null }) { Text("Закрыть", color = Color(0xFFF7F3F5)) } }'
if "Распознать по звучанию" not in s:
    if confirm not in s: raise SystemExit("Track detail action anchor missing.")
    s=s.replace(confirm,'''confirmButton = {
                Row {
                    TextButton(onClick = {
                        details = null
                        identifyTrack = track
                        identifyCandidates = emptyList()
                        identifySelectedIndex = 0
                        identifyStatus = "Создаю аудиоотпечаток…"
                        identifyLoading = true
                        identifyScope.launch {
                            try {
                                val found = identifyTrackBySound(context,track,acoustidUserKey)
                                identifyCandidates = found
                                identifyStatus = if(found.isEmpty()) "Совпадений в базе AcoustID не найдено." else "Выбери правильный вариант."
                            } catch(error:Exception) {
                                identifyStatus = error.message ?: "Не удалось распознать аудио."
                            } catch(error:LinkageError) {
                                identifyStatus = "Модуль Chromaprint не загрузился. Проверь сборку."
                            } finally { identifyLoading=false }
                        }
                    }) { Text("Распознать по звучанию",color=Color(0xFFFF9DB2)) }
                    TextButton(onClick={details=null}) { Text("Закрыть",color=Color(0xFFF7F3F5)) }
                }
            }''',1)

if "if (identifyTrack != null) {" not in s:
    marker='\n}\n\n}\n\n@Composable\nprivate fun Header('
    if marker not in s: raise SystemExit("Candidate dialog insertion point missing.")
    dialog=r"""

    if (identifyTrack != null) {
        AlertDialog(
            onDismissRequest = { if(!identifyLoading){identifyTrack=null;identifyCandidates=emptyList()} },
            title = { Text("Распознавание по звучанию",color=Color(0xFFF7F3F5)) },
            text = {
                Column(Modifier.fillMaxWidth().heightIn(max=360.dp).verticalScroll(rememberScrollState())) {
                    Text(identifyStatus,color=Color(0xFFD8C5CC),fontSize=12.sp)
                    if(identifyLoading){Spacer(Modifier.height(12.dp));CircularProgressIndicator(color=Color(0xFFFF5579))}
                    identifyCandidates.forEachIndexed { index,candidate ->
                        Row(
                            Modifier.fillMaxWidth().padding(top=8.dp)
                                .background(if(index==identifySelectedIndex)Color(0xFF4A1728) else Color(0xFF1A1016),RoundedCornerShape(12.dp))
                                .clickable{identifySelectedIndex=index}.padding(9.dp),
                            verticalAlignment=Alignment.CenterVertically
                        ) {
                            RadioButton(selected=index==identifySelectedIndex,onClick={identifySelectedIndex=index})
                            Column(Modifier.weight(1f)) {
                                Text(candidate.artist+" — "+candidate.title,color=Color.White,fontWeight=FontWeight.SemiBold)
                                Text((candidate.album.ifBlank{"Альбом не указан"})+" · совпадение "+(candidate.score*100).toInt()+"%",
                                    color=Color(0xFFD8C5CC),fontSize=11.sp)
                            }
                        }
                    }
                }
            },
            confirmButton = {
                TextButton(enabled=!identifyLoading && identifyCandidates.isNotEmpty(),onClick={
                    val original=identifyTrack
                    val match=identifyCandidates.getOrNull(identifySelectedIndex)
                    if(original!=null && match!=null){
                        val updated=original.copy(title=match.title,artist=match.artist,album=match.album.ifBlank{original.album})
                        context.getSharedPreferences("track_metadata",Context.MODE_PRIVATE).edit()
                            .putString(original.id.toString()+"_title",updated.title)
                            .putString(original.id.toString()+"_artist",updated.artist)
                            .putString(original.id.toString()+"_album",updated.album)
                            .putString(original.id.toString()+"_year",updated.year).apply()
                        tracks=tracks.map{if(it.id==original.id)updated else it}
                        if(currentTrack?.id==original.id)currentTrack=updated
                        message="Метаданные сохранены: "+updated.artist+" — "+updated.title
                    }
                    identifyTrack=null;identifyCandidates=emptyList()
                }){Text("Подтвердить",color=Color(0xFFFF9DB2))}
            },
            dismissButton = {
                TextButton(onClick={if(!identifyLoading){identifyTrack=null;identifyCandidates=emptyList()}}){Text("Отмена",color=Color.White)}
            }
        )
    }
"""
    s=s.replace(marker,dialog+marker,1)

p.write_text(s); g.write_text(gradle); settings.write_text(cfg)
checks={
 "pinned fpcalc dependency":'com.github.cy745:fpcalc:75daa4514f' in gradle,
 "JitPack repository":"https://jitpack.io" in cfg,
 "Chromaprint native call":"Fpcalc.calc(FpcalcParams(targetFd=it.fd,gMaxDuration=120))" in s,
 "AcoustID request":"https://api.acoustid.org/v2/lookup" in s and 'requestMethod="POST"' in s,
 "application key header":'Acoustid-App-Key' in s,
 "user key header":'Acoustid-User-Key' in s,
 "user key setting":'Личный ключ AcoustID' in s,
 "manual recognition action":'Распознать по звучанию' in s,
 "candidate confirmation":'Text("Подтвердить"' in s,
 "persist confirmed tags":'putString(original.id.toString()+"_title",updated.title)' in s,
 "version":'versionName = "1.9.1"' in gradle and "versionCode = 27" in gradle
}
for k,v in checks.items(): print(k+": "+("OK" if v else "MISSING"))
if not all(checks.values()): raise SystemExit("AcoustID patch validation failed")
print("AcoustID/Chromaprint integration applied.")

# Integrated into the 1.9.1 APK workflow after the metadata baseline patch.
