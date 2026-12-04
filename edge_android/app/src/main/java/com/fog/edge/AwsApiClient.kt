package com.fog.edge

import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import java.io.IOException
import java.util.concurrent.TimeUnit

object AwsApiClient {

    val httpClient: OkHttpClient = OkHttpClient.Builder()
        .connectTimeout(3, TimeUnit.SECONDS)
        .readTimeout(10, TimeUnit.SECONDS)
        .writeTimeout(10, TimeUnit.SECONDS)
        .build()

    fun normalizeInferUrl(rawBaseOrInfer: String): String {
        val trimmed = rawBaseOrInfer.trim().trimEnd('/')
        if (trimmed.isEmpty()) return ""
        return if (trimmed.endsWith("/infer")) trimmed else "$trimmed/infer"
    }

    @Throws(IOException::class)
    fun inferFog(
        fogBaseUrl: String,
        deviceId: String,
        jpegBytes: ByteArray,
        edgeLatencyMs: Double
    ): InferResult {
        val inferUrl = normalizeInferUrl(fogBaseUrl)
        val parsed = inferUrl.toHttpUrlOrNull() ?: throw IOException("URL de Fog inválida")
        val url = parsed.newBuilder()
            .addQueryParameter("device_id", deviceId)
            .addQueryParameter("edge_latency_ms", "%.1f".format(edgeLatencyMs))
            .build()

        val body = MultipartBody.Builder()
            .setType(MultipartBody.FORM)
            .addFormDataPart("frame", "frame.jpg", jpegBytes.toRequestBody("image/jpeg".toMediaType()))
            .build()

        val req = Request.Builder().url(url).post(body).build()
        httpClient.newCall(req).execute().use { resp ->
            val raw = resp.body?.string().orEmpty()
            if (!resp.isSuccessful) throw IOException("Fog HTTP ${resp.code}")
            return ApiParsers.parseInferResponse(raw, fromCloud = false)
        }
    }

    @Throws(IOException::class)
    fun inferCloud(deviceId: String, jpegBytes: ByteArray): InferResult {
        val base = BuildConfig.AWS_API_URL.trim().trimEnd('/')
        val apiKey = BuildConfig.AWS_API_KEY_LECTURA.trim()
        if (base.isEmpty() || apiKey.isEmpty()) {
            throw IOException("Falta AWS_API_URL o AWS_API_KEY_LECTURA en local.properties")
        }

        val url = "$base/infer".toHttpUrlOrNull()?.newBuilder()
            ?.addQueryParameter("device_id", deviceId)
            ?.build() ?: throw IOException("URL de AWS inválida")

        val req = Request.Builder()
            .url(url)
            .addHeader("x-api-key", apiKey)
            .post(jpegBytes.toRequestBody("image/jpeg".toMediaType()))
            .build()

        httpClient.newCall(req).execute().use { resp ->
            val raw = resp.body?.string().orEmpty()
            if (!resp.isSuccessful) throw IOException("Nube HTTP ${resp.code}: $raw")
            return ApiParsers.parseInferResponse(raw, fromCloud = true)
        }
    }

    @Throws(IOException::class)
    fun fetchEvents(
        deviceId: String? = null,
        dateDesde: String? = null,
        label: String? = null,
        alertOnly: Boolean = false,
        limit: Int = 30
    ): List<EventItem> {
        val base = BuildConfig.AWS_API_URL.trim().trimEnd('/')
        val apiKey = BuildConfig.AWS_API_KEY_LECTURA.trim()
        if (base.isEmpty() || apiKey.isEmpty()) {
            throw IOException("Falta AWS_API_URL o AWS_API_KEY_LECTURA en local.properties")
        }

        val builder = "$base/events".toHttpUrlOrNull()?.newBuilder()
            ?.addQueryParameter("limit", limit.toString())
            ?: throw IOException("URL de AWS inválida")

        if (!deviceId.isNullOrBlank()) builder.addQueryParameter("device_id", deviceId.trim())
        if (!dateDesde.isNullOrBlank()) builder.addQueryParameter("desde", dateDesde.trim())
        if (!label.isNullOrBlank()) builder.addQueryParameter("label", label.trim())
        if (alertOnly) builder.addQueryParameter("alert", "1")

        val req = Request.Builder()
            .url(builder.build())
            .addHeader("x-api-key", apiKey)
            .get()
            .build()

        httpClient.newCall(req).execute().use { resp ->
            val raw = resp.body?.string().orEmpty()
            if (!resp.isSuccessful) throw IOException("AWS HTTP ${resp.code}")
            return ApiParsers.parseEventsResponse(raw)
        }
    }
}
