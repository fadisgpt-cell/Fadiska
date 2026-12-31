package ru.fadis.music

import android.Manifest
import android.app.DownloadManager
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.util.Base64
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
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.launch
import kotlinx.coroutines.supervisorScope
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull
import org.jsoup.Jsoup
import org.jsoup.nodes.Element
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.nio.charset.StandardCharsets
import java.util.Locale

private data class WebAudioResult(
    val title: String,
    val snippet: String,
    val url: String,
    val host: String,
    val source: String,
    val isDirectAudio: Boolean
)

private data class SearchEngine(
    val name: String,
    val baseUrl: String,
    val kind: SearchEngineKind
)

private enum class SearchEngineKind { DUCKDUCKGO, BING, BRAVE }

private data class EngineSearchResult(
    val engine: String,
    val results: List<WebAudioResult>,
    val error: String? = null
)

private val publicSearchEngines = listOf(
    SearchEngine("DuckDuckGo", "https://html.duckduckgo.com/html/?q=", SearchEngineKind.DUCKDUCKGO),
    SearchEngine("Bing", "https://www.bing.com/search?q=", SearchEngineKind.BING),
    SearchEngine("Brave Search", "https://search.brave.com/search?q=", SearchEngineKind.BRAVE)
)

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
        Text(
            "Поиск одновременно в DuckDuckGo, Bing и Brave Search. Результаты объединяются; скачать можно прямые аудиофайлы, которые сайт отдаёт без ограничений.",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        OutlinedTextField(
            value = query,
            onValueChange = { query = it },
            modifier = Modifier.fillMaxWidth(),
            singleLine = true,
            label = { Text("Исполнитель или название песни") },
            trailingIcon = {
                TextButton(enabled = query.isNotBlank() && !loading, onClick = {
                    val searchQuery = query.trim().take(200)
                    loading = true
                    results = emptyList()
                    status = "Ищу сразу в трёх поисковиках…"
                    scope.launch {
                        try {
                            val outcome = withContext(Dispatchers.IO) { searchPublicWeb(searchQuery) }
                            results = outcome.first
                            status = outcome.second
                        } catch (e: CancellationException) {
                            throw e
                        } catch (e: Exception) {
                            status = "Ошибка поиска: ${e.localizedMessage ?: "нет соединения"}."
                        } finally {
                            loading = false
                        }
                    }
                }) {
                    Icon(Icons.Default.Search, contentDescription = null)
                    Text("Найти")
                }
            }
        )
        TextButton(
            enabled = query.isNotBlank(),
            modifier = Modifier.fillMaxWidth(),
            onClick = {
                val encoded = URLEncoder.encode(query.trim().take(200), StandardCharsets.UTF_8.name())
                val target = Uri.parse("https://zaycev.net/search.html?spa=true&query_search=$encoded")
                runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, target)) }
                    .onFailure { Toast.makeText(context, "Не удалось открыть Zaycev.net", Toast.LENGTH_SHORT).show() }
            }
        ) {
            Icon(Icons.Default.OpenInBrowser, contentDescription = null)
            Text("Искать на Zaycev.net")
        }
        OutlinedTextField(
            value = directUrl,
            onValueChange = { directUrl = it },
            modifier = Modifier.fillMaxWidth(),
            singleLine = true,
            label = { Text("Прямая ссылка на аудиофайл") },
            placeholder = { Text("https://example.com/song.mp3") }
        )
        Button(onClick = { download(directUrl) }, enabled = directUrl.isNotBlank(), modifier = Modifier.fillMaxWidth()) {
            Icon(Icons.Default.Download, contentDescription = null)
            Text("Скачать в FADIS MUSIC")
        }
        if (loading) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                CircularProgressIndicator()
                Text("Проверяю DuckDuckGo, Bing и Brave Search…")
            }
        } else {
            Text(status, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            if (results.isEmpty() && query.isNotBlank()) {
                TextButton(onClick = {
                    val encoded = URLEncoder.encode(query.trim().take(200), StandardCharsets.UTF_8.name())
                    runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("https://www.google.com/search?q=$encoded"))) }
                }) {
                    Text("Открыть поиск в браузере")
                }
            }
        }
        LazyColumn(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            items(results, key = { it.url }) { result ->
                Card(
                    Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(16.dp),
                    colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant)
                ) {
                    Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(5.dp)) {
                        Text(result.title, style = MaterialTheme.typography.titleMedium, maxLines = 2, overflow = TextOverflow.Ellipsis)
                        if (result.snippet.isNotBlank()) {
                            Text(result.snippet, style = MaterialTheme.typography.bodySmall, maxLines = 3, overflow = TextOverflow.Ellipsis)
                        }
                        Text(
                            "${result.source} · ${result.host}",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            if (result.isDirectAudio) {
                                TextButton(onClick = { download(result.url) }) {
                                    Icon(Icons.Default.Download, contentDescription = null)
                                    Text("Скачать")
                                }
                            }
                            TextButton(onClick = {
                                runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(result.url))) }
                                    .onFailure { Toast.makeText(context, "Не удалось открыть ссылку", Toast.LENGTH_SHORT).show() }
                            }) {
                                Icon(Icons.Default.OpenInBrowser, contentDescription = null)
                                Text(if (result.isDirectAudio) "Открыть" else "Открыть сайт")
                            }
                        }
                    }
                }
            }
        }
    }
}

private suspend fun searchPublicWeb(query: String): Pair<List<WebAudioResult>, String> {
    val searchQueries = buildMusicSearchQueries(query)
    val attempts = supervisorScope {
        publicSearchEngines.map { engine ->
            async(Dispatchers.IO) {
                val queryAttempts = supervisorScope {
                    searchQueries.map { candidate ->
                        async(Dispatchers.IO) {
                            val encoded = URLEncoder.encode(candidate, StandardCharsets.UTF_8.name())
                            withTimeoutOrNull(14_000L) { searchOneEngine(engine, encoded) }
                                ?: EngineSearchResult(engine.name, emptyList(), "тайм-аут")
                        }
                    }.awaitAll()
                }
                EngineSearchResult(
                    engine = engine.name,
                    results = queryAttempts.flatMap { it.results }.distinctBy { it.url.lowercase(Locale.ROOT) },
                    error = queryAttempts.mapNotNull { it.error }.distinct().joinToString(", ").ifBlank { null }
                )
            }
        }.awaitAll()
    }

    val ranked = attempts.flatMap { it.results }
        .distinctBy { it.url.lowercase(Locale.ROOT) }
        .mapNotNull { result ->
            val score = musicRelevanceScore(result, query)
            if (score <= 0) null else result to score
        }
        .sortedByDescending { it.second }
        .map { it.first }
        .take(40)

    if (ranked.isNotEmpty()) {
        val successful = attempts.count { engine -> engine.results.any { musicRelevanceScore(it, query) > 0 } }
        val directCount = ranked.count { it.isDirectAudio }
        val summary = buildString {
            append("Найдено музыкальных результатов: ${ranked.size}. Поисковиков с релевантными результатами: ${successful}/${publicSearchEngines.size}.")
            if (directCount > 0) append(" Прямых аудиофайлов: ${directCount}.")
            else append(" Прямых аудиофайлов не найдено — это ссылки на страницы.")
        }
        return ranked to summary
    }

    val engineStatus = attempts.joinToString("; ") { engine ->
        val error = engine.error
        if (error.isNullOrBlank()) "${engine.engine}: нет подходящих результатов"
        else "${engine.engine}: ${error}"
    }
    return emptyList<WebAudioResult>() to
        "Музыкальных результатов не найдено. Ответы поисковиков: $engineStatus. Попробуй добавить название трека или открыть поиск в браузере."
}

private fun buildMusicSearchQueries(query: String): List<String> {
    val clean = query.trim().take(120)
    if (clean.isBlank()) return emptyList()
    val lower = clean.lowercase(Locale.ROOT)
    val hasMusicContext = listOf("music", "song", "track", "album", "музык", "песн", "трек", "альбом", "рэп", "rapper")
        .any { lower.contains(it) }
    if (hasMusicContext) return listOf(clean, "$clean official music")
    return listOf(
        clean,
        "$clean music songs artist",
        "$clean музыка песни исполнитель"
    ).distinct()
}

private fun musicRelevanceScore(result: WebAudioResult, query: String): Int {
    val text = "${result.title} ${result.snippet} ${result.host}".lowercase(Locale.ROOT)
    val queryTokens = query.lowercase(Locale.ROOT)
        .split(Regex("[^\\p{L}\\p{N}]+"))
        .filter { it.length >= 2 }
    val tokenHits = queryTokens.count { text.contains(it) }
    if (queryTokens.isNotEmpty() && tokenHits == 0) return 0

    val musicTerms = listOf(
        "music", "song", "songs", "track", "album", "artist", "rapper", "rap", "hip-hop",
        "discography", "lyrics", "audio", "official video", "music video", "single",
        "spotify", "soundcloud", "bandcamp", "deezer", "apple music", "youtube music",
        "музык", "песн", "трек", "альбом", "исполнител", "рэпер", "рэп", "дискограф",
        "текст пес", "аудио", "клип", "официальн"
    )
    val musicHits = musicTerms.count { text.contains(it) }
    val musicDomain = listOf("spotify.com", "soundcloud.com", "bandcamp.com", "music.youtube.com",
        "music.apple.com", "deezer.com", "vk.com").any { result.host.contains(it) }
    val historicalNoise = listOf(
        "ancient egypt", "gods and kings", "chronicles of", "egyptian pharaoh",
        "древний египет", "история египта", "египетские фараоны", "фараоны египта"
    ).any { text.contains(it) }
    if (historicalNoise && !musicDomain) return 0
    if (!musicDomain && musicHits == 0) return 0
    return tokenHits * 5 + musicHits * 2 + if (musicDomain) 8 else 0
}

private fun searchOneEngine(engine: SearchEngine, encodedQuery: String): EngineSearchResult {
    val requestUrl = engine.baseUrl + encodedQuery
    val connection = (URL(requestUrl).openConnection() as HttpURLConnection).apply {
        requestMethod = "GET"
        connectTimeout = 8_000
        readTimeout = 10_000
        instanceFollowRedirects = true
        setRequestProperty(
            "User-Agent",
            "Mozilla/5.0 (Linux; Android 16) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
        )
        setRequestProperty("Accept-Language", "ru-RU,ru;q=0.9,en;q=0.7")
        setRequestProperty("Accept", "text/html,application/xhtml+xml")
    }

    return try {
        val code = connection.responseCode
        if (code !in 200..299) {
            EngineSearchResult(engine.name, emptyList(), "HTTP $code")
        } else {
            val html = connection.inputStream.bufferedReader(StandardCharsets.UTF_8).use { reader ->
                buildString {
                    while (length < 1_500_000) {
                        val line = reader.readLine() ?: break
                        append(line).append('\\n')
                    }
                }
            }
            val document = Jsoup.parse(html, requestUrl)
            val parsed = when (engine.kind) {
                SearchEngineKind.DUCKDUCKGO -> parseDuckDuckGo(document)
                SearchEngineKind.BING -> parseBing(document)
                SearchEngineKind.BRAVE -> parseBrave(document)
            }
            val results = parsed.mapNotNull { item ->
                val title = item.first.text().trim()
                val target = resolveSearchResultUrl(item.first.attr("href"), requestUrl, engine.kind) ?: return@mapNotNull null
                val uri = Uri.parse(target)
                val host = uri.host ?: return@mapNotNull null
                if (host.equals("duckduckgo.com", true) || host.endsWith(".duckduckgo.com", true) ||
                    host.equals("bing.com", true) || host.endsWith(".bing.com", true) ||
                    host.equals("search.brave.com", true)) return@mapNotNull null
                WebAudioResult(
                    title = title.ifBlank { host },
                    snippet = item.second,
                    url = target,
                    host = host.removePrefix("www."),
                    source = engine.name,
                    isDirectAudio = isSupportedAudioPath(uri.lastPathSegment.orEmpty())
                )
            }.distinctBy { it.url }.take(30)
            EngineSearchResult(engine.name, results)
        }
    } catch (e: CancellationException) {
        throw e
    } catch (e: Exception) {
        EngineSearchResult(engine.name, emptyList(), e.localizedMessage ?: "ошибка запроса")
    } finally {
        connection.disconnect()
    }
}

private fun parseDuckDuckGo(document: org.jsoup.nodes.Document): List<Pair<Element, String>> =
    document.select(".result, [data-testid=result]").mapNotNull { item ->
        val anchor = item.selectFirst("a.result__a, a[data-testid=result-title-a], h2 a")
            ?: return@mapNotNull null
        anchor to (item.selectFirst(".result__snippet, [data-testid=result-snippet]")?.text().orEmpty())
    }

private fun parseBing(document: org.jsoup.nodes.Document): List<Pair<Element, String>> =
    document.select("li.b_algo, .b_algo").mapNotNull { item ->
        val anchor = item.selectFirst("h2 a, a.tilk, a[href]")
            ?: return@mapNotNull null
        if (anchor.text().isBlank()) return@mapNotNull null
        anchor to (item.selectFirst(".b_caption p, p")?.text().orEmpty())
    }

private fun parseBrave(document: org.jsoup.nodes.Document): List<Pair<Element, String>> =
    document.select(".snippet, .snippet-content").mapNotNull { item ->
        val anchor = item.selectFirst("a.snippet-title, a.result-header, a[data-testid=snippet-title]")
            ?: return@mapNotNull null
        if (anchor.text().isBlank()) return@mapNotNull null
        anchor to (item.selectFirst(".snippet-description, .snippet-description p, p")?.text().orEmpty())
    }

private fun resolveSearchResultUrl(raw: String, baseUrl: String, engine: SearchEngineKind): String? {
    if (raw.isBlank()) return null
    val absolute = runCatching { URL(URL(baseUrl), raw).toString() }.getOrNull() ?: return null
    val parsed = Uri.parse(absolute)
    val decoded = when (engine) {
        SearchEngineKind.DUCKDUCKGO -> parsed.getQueryParameter("uddg")
        SearchEngineKind.BING -> {
            val value = parsed.getQueryParameter("u")
            if (value.isNullOrBlank()) null else runCatching {
                val payload = value.removePrefix("a1")
                String(Base64.decode(payload, Base64.URL_SAFE or Base64.NO_WRAP or Base64.NO_PADDING), StandardCharsets.UTF_8)
            }.getOrNull()
        }
        SearchEngineKind.BRAVE -> null
    }
    val candidate = decoded ?: absolute
    val target = runCatching { Uri.parse(candidate) }.getOrNull() ?: return null
    if (!target.scheme.equals("https", true) && !target.scheme.equals("http", true)) return null
    if (target.host.isNullOrBlank()) return null
    return target.toString()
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
        "mp3" -> "audio/mpeg"
        "m4a" -> "audio/mp4"
        "aac" -> "audio/aac"
        "flac" -> "audio/flac"
        "ogg", "opus" -> "audio/ogg"
        "wav" -> "audio/wav"
        else -> "application/octet-stream"
    }
    val request = DownloadManager.Request(Uri.parse(safeUrl))
        .setTitle(cleaned)
        .setDescription("FADIS MUSIC — загрузка аудио")
        .setMimeType(mime)
        .setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
        .setAllowedOverMetered(true)
        .setAllowedOverRoaming(false)
        .setDestinationInExternalPublicDir(Environment.DIRECTORY_MUSIC, "FADIS MUSIC/$fileName")
    (context.getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager).enqueue(request)
}
