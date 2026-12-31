package ru.fadis.music

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Intent
import android.net.VpnService
import android.os.Build
import android.os.ParcelFileDescriptor
import java.io.FileInputStream
import java.io.FileOutputStream
import java.io.DataInputStream
import java.io.DataOutputStream
import java.net.InetSocketAddress
import java.net.Socket
import javax.net.ssl.SNIHostName
import javax.net.ssl.SSLSocket
import javax.net.ssl.SSLSocketFactory
import java.util.concurrent.atomic.AtomicBoolean

/**
 * App-scoped DNS filter. Only packets addressed to the private DNS endpoint
 * are routed into this VPN; all other app traffic bypasses the TUN interface.
 */
class AppDnsVpnService : VpnService() {
    private val active = AtomicBoolean(false)
    @Volatile private var tunnel: ParcelFileDescriptor? = null
    @Volatile private var worker: Thread? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACTION_STOP -> stopTunnel()
            ACTION_START, null -> startTunnel()
        }
        return START_NOT_STICKY
    }

    private fun startTunnel() {
        if (active.get()) return
        createNotificationChannel()
        startForeground(NOTIFICATION_ID, buildNotification())

        val descriptor = try {
            Builder()
                .setSession("FADIS MUSIC — AdGuard DNS")
                .setMtu(1500)
                .addAddress(TUN_ADDRESS, 32)
                .addRoute(VIRTUAL_DNS, 32)
                .addDnsServer(VIRTUAL_DNS)
                .addAllowedApplication(packageName)
                .establish()
        } catch (_: Exception) {
            null
        }

        if (descriptor == null) {
            saveState(false)
            stopForeground(STOP_FOREGROUND_REMOVE)
            stopSelf()
            return
        }

        tunnel = descriptor
        active.set(true)
        saveState(true)
        worker = Thread({ relayDns(descriptor) }, "FadisAdGuardDns").apply { start() }
    }

    private fun relayDns(descriptor: ParcelFileDescriptor) {
        try {
            FileInputStream(descriptor.fileDescriptor).use { input ->
                FileOutputStream(descriptor.fileDescriptor).use { output ->
                    val packet = ByteArray(32767)
                    while (active.get()) {
                        val count = input.read(packet)
                        if (count <= 0) continue
                        val response = handleDnsPacket(packet, count) ?: continue
                        output.write(response)
                        output.flush()
                    }
                }
            }
        } catch (_: Exception) {
            // Closing the TUN descriptor is the normal way to end the read loop.
        } finally {
            if (active.get()) {
                active.set(false)
                saveState(false)
                stopSelf()
            }
        }
    }

    private fun handleDnsPacket(packet: ByteArray, length: Int): ByteArray? {
        if (length < 28) return null
        val version = (packet[0].toInt() ushr 4) and 0x0f
        val ipHeaderLength = (packet[0].toInt() and 0x0f) * 4
        if (version != 4 || ipHeaderLength < 20 || length < ipHeaderLength + 8) return null
        if ((packet[9].toInt() and 0xff) != 17) return null // UDP only
        val fragment = readU16(packet, 6)
        if ((fragment and 0x1fff) != 0) return null
        if (!matchesVirtualDns(packet, 16)) return null

        val sourcePort = readU16(packet, ipHeaderLength)
        val destinationPort = readU16(packet, ipHeaderLength + 2)
        if (destinationPort != 53) return null
        val udpLength = readU16(packet, ipHeaderLength + 4)
        val dnsStart = ipHeaderLength + 8
        val dnsLength = udpLength - 8
        if (dnsLength < 12 || dnsStart + dnsLength > length) return null

        val query = packet.copyOfRange(dnsStart, dnsStart + dnsLength)
        val answer = queryAdGuard(query) ?: makeServFail(query)
        return buildIpv4UdpResponse(packet, ipHeaderLength, sourcePort, answer)
    }

    private fun queryAdGuard(query: ByteArray): ByteArray? {
        // AdGuard DNS-over-TLS: RFC 7858 length-prefixed DNS messages on TCP/853.
        val servers = arrayOf("94.140.14.14", "94.140.15.15")
        for (server in servers) {
            var rawSocket: Socket? = null
            var tlsSocket: SSLSocket? = null
            try {
                rawSocket = Socket()
                if (!protect(rawSocket)) return null
                rawSocket.connect(InetSocketAddress(server, DOT_PORT), 4000)
                rawSocket.soTimeout = 4000

                val factory = SSLSocketFactory.getDefault() as SSLSocketFactory
                tlsSocket = factory.createSocket(rawSocket, DOT_HOST, DOT_PORT, true) as SSLSocket
                tlsSocket.soTimeout = 4000
                val parameters = tlsSocket.sslParameters
                parameters.endpointIdentificationAlgorithm = "HTTPS"
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.N) {
                    parameters.serverNames = listOf(SNIHostName(DOT_HOST))
                }
                tlsSocket.sslParameters = parameters
                tlsSocket.startHandshake()

                val output = DataOutputStream(tlsSocket.outputStream)
                output.writeShort(query.size)
                output.write(query)
                output.flush()

                val input = DataInputStream(tlsSocket.inputStream)
                val responseLength = input.readUnsignedShort()
                if (responseLength < 12 || responseLength > 4096) continue
                val response = ByteArray(responseLength)
                input.readFully(response)
                return response
            } catch (_: Exception) {
                // Retry using AdGuard's secondary resolver IP with the same TLS hostname.
            } finally {
                try { tlsSocket?.close() } catch (_: Exception) {}
                try { rawSocket?.close() } catch (_: Exception) {}
            }
        }
        return null
    }

    private fun makeServFail(query: ByteArray): ByteArray {
        val response = query.copyOf()
        if (response.size >= 4) {
            val flags = readU16(response, 2)
            writeU16(response, 2, (flags or 0x8000 or 0x0002) and 0xfff2)
        }
        return response
    }

    private fun buildIpv4UdpResponse(
        request: ByteArray,
        requestIpHeaderLength: Int,
        clientPort: Int,
        dns: ByteArray
    ): ByteArray? {
        val udpLength = 8 + dns.size
        val totalLength = 20 + udpLength
        if (totalLength > 1500) return null

        val response = ByteArray(totalLength)
        response[0] = 0x45
        writeU16(response, 2, totalLength)
        writeU16(response, 4, 0)
        writeU16(response, 6, 0x4000)
        response[8] = 64
        response[9] = 17
        // Reply source is the virtual DNS server; destination is the original client.
        VIRTUAL_DNS_BYTES.copyInto(response, 12)
        request.copyOfRange(12, 16).copyInto(response, 16)
        writeU16(response, 10, internetChecksum(response, 0, 20))

        writeU16(response, 20, 53)
        writeU16(response, 22, clientPort)
        writeU16(response, 24, udpLength)
        dns.copyInto(response, 28)

        val pseudoAndUdp = ByteArray(12 + udpLength)
        response.copyOfRange(12, 20).copyInto(pseudoAndUdp, 0)
        pseudoAndUdp[9] = 17
        writeU16(pseudoAndUdp, 10, udpLength)
        response.copyOfRange(20, totalLength).copyInto(pseudoAndUdp, 12)
        var udpChecksum = internetChecksum(pseudoAndUdp, 0, pseudoAndUdp.size)
        if (udpChecksum == 0) udpChecksum = 0xffff
        writeU16(response, 26, udpChecksum)
        return response
    }

    private fun matchesVirtualDns(packet: ByteArray, offset: Int): Boolean {
        for (i in VIRTUAL_DNS_BYTES.indices) {
            if (packet[offset + i] != VIRTUAL_DNS_BYTES[i]) return false
        }
        return true
    }

    private fun internetChecksum(data: ByteArray, offset: Int, length: Int): Int {
        var sum = 0L
        var index = offset
        val end = offset + length
        while (index + 1 < end) {
            sum += ((data[index].toInt() and 0xff) shl 8) or (data[index + 1].toInt() and 0xff)
            index += 2
        }
        if (index < end) sum += (data[index].toInt() and 0xff) shl 8
        while ((sum ushr 16) != 0L) sum = (sum and 0xffff) + (sum ushr 16)
        return sum.inv().toInt() and 0xffff
    }

    private fun readU16(data: ByteArray, offset: Int): Int =
        ((data[offset].toInt() and 0xff) shl 8) or (data[offset + 1].toInt() and 0xff)

    private fun writeU16(data: ByteArray, offset: Int, value: Int) {
        data[offset] = (value ushr 8).toByte()
        data[offset + 1] = value.toByte()
    }

    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(CHANNEL_ID, "FADIS DNS", NotificationManager.IMPORTANCE_LOW)
            getSystemService(NotificationManager::class.java).createNotificationChannel(channel)
        }
    }

    private fun buildNotification(): Notification {
        val builder = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            Notification.Builder(this, CHANNEL_ID)
        } else {
            @Suppress("DEPRECATION")
            Notification.Builder(this)
        }
        return builder
            .setSmallIcon(android.R.drawable.stat_sys_warning)
            .setContentTitle("FADIS MUSIC — AdGuard DNS")
            .setContentText("Фильтрация рекламы и трекеров включена только для FADIS MUSIC")
            .setOngoing(true)
            .build()
    }

    private fun saveState(enabled: Boolean) {
        getSharedPreferences(PREFS, MODE_PRIVATE).edit().putBoolean(KEY_ENABLED, enabled).apply()
    }

    private fun stopTunnel() {
        active.set(false)
        saveState(false)
        try { tunnel?.close() } catch (_: Exception) {}
        tunnel = null
        worker?.interrupt()
        worker = null
        stopForeground(STOP_FOREGROUND_REMOVE)
        stopSelf()
    }

    override fun onDestroy() {
        active.set(false)
        saveState(false)
        try { tunnel?.close() } catch (_: Exception) {}
        tunnel = null
        super.onDestroy()
    }

    companion object {
        const val ACTION_START = "ru.fadis.music.action.START_APP_DNS"
        const val ACTION_STOP = "ru.fadis.music.action.STOP_APP_DNS"
        const val PREFS = "app_dns"
        const val KEY_ENABLED = "enabled"
        private const val CHANNEL_ID = "fadis_app_dns"
        private const val NOTIFICATION_ID = 4207
        private const val TUN_ADDRESS = "10.111.0.2"
        private const val VIRTUAL_DNS = "10.111.0.1"
        private const val DOT_HOST = "dns.adguard-dns.com"
        private const val DOT_PORT = 853
        private val VIRTUAL_DNS_BYTES = byteArrayOf(10, 111, 0, 1)
    }
}
