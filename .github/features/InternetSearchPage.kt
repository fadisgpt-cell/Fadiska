package ru.fadis.music

import android.Manifest
import android.app.DownloadManager
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.widget.Toast
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Download
import androidx.compose.material.icons.filled.OpenInBrowser
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.jsoup.Jsoup
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.util.Locale

private data class WebAudioResult(val title: String, val snippet: String, val url: String, val host: String, val isDirectAudio: Boolean)

@Composable
fun InternetSearchPage() {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var query by remember { mutableStateOf("") }
    var directUrl by remember { mutableStateOf("") }
    var results by remember { mutableStateOf(emptyList<WebAudioResult>()) }
    var loading by remember { mutableStateOf(false) }
    var status by remember { mutableStateOf("Введи исполнителя или название песни.") }
    var pendingDownload by remember { mutableStateOf<String?>(null) }

    fun enqueue(url: String) {
        try {
            enqueueAudioDownload(context, url)
            Toast.makeText(context, "Загрузка добавлена. Файл появится в Music/FADIS MUSIC", Toast.LENGTH_LONG).show()
        } catch (e: Exception) {
            Toast.makeText(context, e.message ?: "Не удалось начать загрузку", Toast.LENGTH_LONG).show()
        }
    }

    val permissionLauncher = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        val url = pendingDownload
        pendingDownload = null
        if (granted && url != null) enqueue(url)
        else Toast.makeText(context, "Для сохранения файла требуется разрешение на хранилище", Toast.LENGTH_LONG).show()
    }

    fun download(url: String) {
        val safe = validateDirectAudioUrl(url)
        if (safe == null) {
            status = "Нужна прямая HTTPS-ссылка на аудиофайл MP3, M4A, AAC, FLAC, OGG, OPUS или WAV."
            return
        }
        if (Build.VERSION.SDK_INT < 29 && ContextCompat.checkSelfPermission(context, Manifest.permission.WRITE_EXTERNAL_STORAGE) != PackageManager.PERMISSION_GRANTED) {
            pendingDownload = safe
            permissionLauncher.launch(Manifest.permission.WRITE_EXTERNAL_STORAGE)
        } else enqueue(safe)
    }

    Column(Modifier.fillMaxSize().padding(horizontal = 14.dp, vertical = 10.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Text("Интернет-поиск музыки", style = MaterialTheme.typography.titleLarge)
        Text("Поиск по публичным веб-страницам. Скачать можно только аудиофайлы, которые сайт отдаёт напрямую; ограничения сайтов не обходятся.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        OutlinedTextField(
            value = query, onValueChange = { query = it }, modifier = Modifier.fillMaxWidth(), singleLine = true,
            label = { Text("Исполнитель или название песни") },
            trailingIcon = {
                TextButton(enabled = query.isNotBlank() && !loading, onClick = {
                    loading = true
                    status = "Ищу в интернете…"
                    scope.launch {
                        val outcome = withContext(Dispatchers.IO) { searchPublicWeb(query.trim().take(200)) }
                        results = outcome.first
                        status = outcome.second
                        loading = false
                    }
                }) { Icon(Icons.Default.Search, contentDescription = null); Text("Найти") }
            }
        )
        OutlinedTextField(value = directUrl, onValueChange = { directUrl = it }, modifier = Modifier.fillMaxWidth(), singleLine = true, label = { Text("Прямая ссылка на аудиофайл") }, placeholder = { Text("https://example.com/song.mp3") })
        Button(onClick = { download(directUrl) }, enabled = directUrl.isNotBlank(), modifier = Modifier.fillMaxWidth()) {
            Icon(Icons.Default.Download, contentDescription = null); Text("Скачать в FADIS MUSIC")
        }
        if (loading) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) { CircularProgressIndicator(); Text("Поиск…") }
        } else {
            Text(status, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            if (results.isEmpty() && query.isNotBlank()) {
                TextButton(onClick = {
                    val encoded = URLEncoder.encode(query.trim().take(200), Charsets.UTF_8.name())
                    runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("https://duckduckgo.com/?q=$encoded"))) }
                }) { Text("Открыть поиск в браузере") }
            }
        }
        LazyColumn(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            items(results, key = { it.url }) { result ->
                Card(Modifier.fillMaxWidth(), shape = RoundedCornerShape(16.dp), colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant)) {
                    Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(5.dp)) {
                        Text(result.title, style = MaterialTheme.typography.titleMedium, maxLines = 2, overflow = TextOverflow.Ellipsis)
                        if (result.snippet.isNotBlank()) Text(result.snippet, style = MaterialTheme.typography.bodySmall, maxLines = 3, overflow = TextOverflow.Ellipsis)
                        Text(result.host, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            if (result.isDirectAudio) TextButton(onClick = { download(result.url) }) { Icon(Icons.Default.Download, contentDescription = null); Text("Скачать") }
                            TextButton(onClick = {
                                runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(result.url))) }
                                    .onFailure { Toast.makeText(context, "Не удалось открыть ссылку", Toast.LENGTH_SHORT).show() }
                            }) { Icon(Icons.Default.OpenInBrowser, contentDescription = null); Text(if (result.isDirectAudio) "Открыть" else "Открыть сайт") }
                        }
                    }
                }
            }
        }
    }
}

private suspend fun searchPublicWeb(query: String): Pair<List<WebAudioResult>, String> {
    return try {
        val encoded = URLEncoder.encode(query, Charsets.UTF_8.name())
        val connection = (URL("https://html.duckduckgo.com/html/?q=$encoded").openConnection() as HttpURLConnection).apply {
            requestMethod = "GET"; connectTimeout = 12_000; readTimeout = 15_000
            setRequestProperty("User-Agent", "Mozilla/5.0 (Linux; Android 16) AppleWebKit/537.36 Chrome/131 Mobile Safari/537.36")
            setRequestProperty("Accept-Language", "ru-RU,ru;q=0.9,en;q=0.7")
            setRequestProperty("Accept", "text/html,application/xhtml+xml")
        }
        try {
            val code = connection.responseCode
            if (code !in 200..299) return emptyList<WebAudioResult>() to "Поисковый сайт вернул HTTP $code. Попробуй позже или открой поиск в браузере."
            val html = connection.inputStream.bufferedReader(Charsets.UTF_8).use { reader ->
                buildString { while (length < 2_000_000) { val line = reader.readLine() ?: break; append(line).append('\n') } }
            }
            val found = Jsoup.parse(html).select(".result").mapNotNull { item ->
                val anchor = item.selectFirst("a.result__a") ?: return@mapNotNull null
                val raw = anchor.attr("href")
                val target = runCatching { Uri.parse(raw).getQueryParameter("uddg") ?: raw }.getOrDefault(raw)
                val safeUrl = target.trim().takeIf { it.startsWith("https://", true) } ?: return@mapNotNull null
                val host = Uri.parse(safeUrl).host ?: return@mapNotNull null
                WebAudioResult(anchor.text().ifBlank { host }, item.selectFirst(".result__snippet")?.text().orEmpty(), safeUrl, host, isSupportedAudioPath(Uri.parse(safeUrl).lastPathSegment.orEmpty()))
            }.distinctBy { it.url }.take(25)
            if (found.isEmpty()) emptyList<WebAudioResult>() to "Результатов не найдено. Поисковик мог ограничить автоматические запросы; попробуй открыть поиск в браузере."
            else found to "Найдено результатов: ${found.size}. Страницы открываются в браузере; прямые аудиофайлы можно скачать здесь."
        } finally { connection.disconnect() }
    } catch (e: CancellationException) {
        throw e
    } catch (e: Exception) {
        emptyList<WebAudioResult>() to "Ошибка поиска: ${e.localizedMessage ?: "нет соединения"}."
    }
}

private fun isSupportedAudioPath(path: String): Boolean =
    path.substringAfterLast('.', "").lowercase(Locale.ROOT) in setOf("mp3", "m4a", "aac", "flac", "ogg", "opus", "wav")

private fun validateDirectAudioUrl(raw: String): String? {
    val parsed = runCatching { Uri.parse(raw.trim()) }.getOrNull() ?: return null
    if (!parsed.scheme.equals("https", true) || parsed.host.isNullOrBlank()) return null
    if (!isSupportedAudioPath(parsed.lastPathSegment.orEmpty())) return null
    return parsed.toString()
}

private fun enqueueAudioDownload(context: Context, url: String) {
    val safeUrl = validateDirectAudioUrl(url) ?: throw IllegalArgumentException("Ссылка не похожа на прямой HTTPS-аудиофайл")
    val uri = Uri.parse(safeUrl)
    val rawName = Uri.decode(uri.lastPathSegment.orEmpty()).substringBefore('?')
    val cleaned = rawName.replace(Regex("[^A-Za-z0-9А-Яа-я._ -]"), "_").trim().trim('.').take(100).ifBlank { "audio.mp3" }
    val ext = cleaned.substringAfterLast('.', "mp3").lowercase(Locale.ROOT)
    val base = cleaned.substringBeforeLast('.', cleaned).ifBlank { "audio" }
    val fileName = "${base}_${System.currentTimeMillis()}.$ext"
    val mime = when (ext) {
        "mp3" -> "audio/mpeg"; "m4a" -> "audio/mp4"; "aac" -> "audio/aac"; "flac" -> "audio/flac"
        "ogg", "opus" -> "audio/ogg"; "wav" -> "audio/wav"; else -> "application/octet-stream"
    }
    val request = DownloadManager.Request(Uri.parse(safeUrl))
        .setTitle(cleaned).setDescription("FADIS MUSIC — загрузка аудио").setMimeType(mime)
        .setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
        .setAllowedOverMetered(true).setAllowedOverRoaming(false)
        .setDestinationInExternalPublicDir(Environment.DIRECTORY_MUSIC, "FADIS MUSIC/$fileName")
    (context.getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager).enqueue(request)
}
