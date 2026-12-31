package ru.fadis.music

import android.app.Activity
import android.app.DownloadManager
import android.content.Context
import android.net.Uri
import android.net.VpnService
import android.os.Build
import android.os.Environment
import android.webkit.CookieManager
import android.webkit.DownloadListener
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Toast
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ArrowBack
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.ui.unit.dp
import android.content.Intent
import android.webkit.URLUtil
import java.io.ByteArrayInputStream
import java.net.URL
import java.net.URLEncoder
import java.nio.charset.StandardCharsets

@Composable
fun InternetSearchPage() {
    val context = LocalContext.current
    val webViewState = remember { mutableStateOf<WebView?>(null) }
    val query = remember { mutableStateOf("") }
    val pageTitle = remember { mutableStateOf("Zaycev.net") }
    val dnsEnabled = remember {
        mutableStateOf(context.getSharedPreferences(AppDnsVpnService.PREFS, Context.MODE_PRIVATE)
            .getBoolean(AppDnsVpnService.KEY_ENABLED, false))
    }

    fun startDnsService() {
        val intent = Intent(context, AppDnsVpnService::class.java).setAction(AppDnsVpnService.ACTION_START)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) context.startForegroundService(intent)
        else context.startService(intent)
        dnsEnabled.value = true
    }

    val vpnPermissionLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.StartActivityForResult()
    ) { result ->
        if (result.resultCode == Activity.RESULT_OK) startDnsService()
    }

    fun toggleDns() {
        if (dnsEnabled.value) {
            context.startService(Intent(context, AppDnsVpnService::class.java).setAction(AppDnsVpnService.ACTION_STOP))
            dnsEnabled.value = false
        } else {
            val permissionIntent = VpnService.prepare(context)
            if (permissionIntent == null) startDnsService()
            else vpnPermissionLauncher.launch(permissionIntent)
        }
    }

    fun search() {
        val value = query.value.trim().take(200)
        if (value.isBlank()) return
        val encoded = URLEncoder.encode(value, StandardCharsets.UTF_8.name())
        webViewState.value?.loadUrl("https://zaycev.net/search.html?spa=true&query_search=$encoded")
    }

    Column(
        Modifier.fillMaxSize().padding(horizontal = 10.dp, vertical = 8.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        Text("Музыкальный каталог Zaycev.net", style = MaterialTheme.typography.titleLarge)
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            TextButton(onClick = { toggleDns() }) {
                Text(if (dnsEnabled.value) "Отключить AdGuard DNS" else "Включить AdGuard DNS")
            }
            Text(
                if (dnsEnabled.value) "Фильтр активен" else "Фильтр выключен",
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
            OutlinedTextField(
                value = query.value,
                onValueChange = { query.value = it },
                modifier = Modifier.weight(1f),
                singleLine = true,
                label = { Text("Исполнитель или песня") },
                trailingIcon = {
                    IconButton(onClick = { search() }) {
                        Icon(Icons.Default.Search, contentDescription = "Искать")
                    }
                }
            )
            IconButton(onClick = { webViewState.value?.goBack() }, enabled = webViewState.value?.canGoBack() == true) {
                Icon(Icons.Default.ArrowBack, contentDescription = "Назад")
            }
            IconButton(onClick = { webViewState.value?.reload() }) {
                Icon(Icons.Default.Refresh, contentDescription = "Обновить")
            }
        }
        Text(pageTitle.value, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        AndroidView(
            modifier = Modifier.fillMaxSize().weight(1f),
            factory = { ctx ->
                WebView(ctx).apply {
                    webViewState.value = this
                    settings.javaScriptEnabled = true
                    settings.domStorageEnabled = true
                    settings.loadsImagesAutomatically = true
                    settings.mediaPlaybackRequiresUserGesture = true
                    CookieManager.getInstance().setAcceptCookie(true)
                    webChromeClient = WebChromeClient()
                    webViewClient = object : WebViewClient() {
                        private val blockedAdHosts = setOf(
                            "doubleclick.net",
                            "googlesyndication.com",
                            "googleadservices.com",
                            "adservice.google.com",
                            "adnxs.com",
                            "adform.net",
                            "adroll.com",
                            "criteo.com",
                            "taboola.com",
                            "outbrain.com",
                            "mgid.com",
                            "popads.net",
                            "propellerads.com",
                            "smartadserver.com",
                            "adsterra.com",
                            "adfox.ru",
                            "yandexadexchange.net"
                        )

                        private fun isAdHost(host: String?): Boolean {
                            val normalized = host?.lowercase()?.trimEnd('.') ?: return false
                            return blockedAdHosts.any { normalized == it || normalized.endsWith(".$it") }
                        }

                        override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse? {
                            if (isAdHost(request.url.host)) {
                                return WebResourceResponse(
                                    "text/plain",
                                    "utf-8",
                                    ByteArrayInputStream(ByteArray(0))
                                )
                            }
                            return super.shouldInterceptRequest(view, request)
                        }

                        override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                            val uri = request.url
                            return !(uri.scheme.equals("https", true) &&
                                (uri.host.equals("zaycev.net", true) || (uri.host?.endsWith(".zaycev.net", true) == true)))
                        }
                        override fun onPageFinished(view: WebView, url: String) {
                            pageTitle.value = view.title?.take(100) ?: "Zaycev.net"
                        }
                    }
                    setDownloadListener(DownloadListener { url, userAgent, contentDisposition, mimeType, _ ->
                        val uri = runCatching { Uri.parse(url) }.getOrNull()
                        if (uri == null || !uri.scheme.equals("https", true)) {
                            Toast.makeText(ctx, "Разрешены только защищённые HTTPS-загрузки", Toast.LENGTH_LONG).show()
                        } else {
                            runCatching {
                                val request = DownloadManager.Request(uri)
                                    .setTitle(URL(url).path.substringAfterLast('/').ifBlank { "Музыкальный файл" })
                                    .setDescription("Загрузка из Zaycev.net")
                                    .setMimeType(mimeType)
                                    .addRequestHeader("User-Agent", userAgent ?: "")
                                    .addRequestHeader("Cookie", CookieManager.getInstance().getCookie(url) ?: "")
                                    .setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
                                    .setDestinationInExternalPublicDir(Environment.DIRECTORY_MUSIC, "FADIS MUSIC/" + URLUtil.guessFileName(url, contentDisposition, mimeType))
                                (ctx.getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager).enqueue(request)
                                Toast.makeText(ctx, "Загрузка добавлена в Music/FADIS MUSIC", Toast.LENGTH_LONG).show()
                            }.onFailure {
                                Toast.makeText(ctx, "Сайт не предоставил файл для загрузки", Toast.LENGTH_LONG).show()
                            }
                        }
                    })
                    loadUrl("https://zaycev.net/")
                }
            },
            update = { webViewState.value = it }
        )
    }

    DisposableEffect(Unit) {
        onDispose {
            webViewState.value?.apply {
                stopLoading()
                destroy()
            }
            webViewState.value = null
        }
    }
}
