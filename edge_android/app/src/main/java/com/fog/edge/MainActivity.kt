package com.fog.edge

import android.Manifest
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.graphics.Matrix
import android.os.Bundle
import android.util.Size
import android.widget.Button
import android.widget.EditText
import android.widget.TextView
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageProxy
import androidx.camera.core.Preview
import androidx.camera.core.resolutionselector.ResolutionSelector
import androidx.camera.core.resolutionselector.ResolutionStrategy
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.core.content.ContextCompat
import okhttp3.Call
import okhttp3.Callback
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.Response
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.IOException
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean

class MainActivity : AppCompatActivity() {

    private lateinit var previewView: PreviewView
    private lateinit var overlayView: DetectionOverlayView
    private lateinit var etFogUrl: EditText
    private lateinit var btnToggle: Button
    private lateinit var tvStatus: TextView

    private lateinit var cameraExecutor: ExecutorService
    private val httpClient = OkHttpClient.Builder()
        .connectTimeout(3, TimeUnit.SECONDS)
        .readTimeout(5, TimeUnit.SECONDS)
        .build()

    private val isStreaming = AtomicBoolean(false)
    private val isSending = AtomicBoolean(false)
    private var lastFrameSentMs = 0L

    private val deviceId = "edge-android-01"
    private val throttleMs = 300L // ~3.3 FPS on local Wi-Fi for smooth live overlay
    private val jpegQuality = 75

    private val permissionLauncher = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) {
            startCamera()
        } else {
            Toast.makeText(this, "Permiso de cámara requerido", Toast.LENGTH_LONG).show()
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        previewView = findViewById(R.id.previewView)
        overlayView = findViewById(R.id.overlayView)
        etFogUrl = findViewById(R.id.etFogUrl)
        btnToggle = findViewById(R.id.btnToggle)
        tvStatus = findViewById(R.id.tvStatus)

        cameraExecutor = Executors.newSingleThreadExecutor()

        btnToggle.setOnClickListener {
            val next = !isStreaming.get()
            isStreaming.set(next)
            btnToggle.text = if (next) "Detener Fog" else "Iniciar Fog"
            tvStatus.text = if (next) "Enviando frames..." else "Detenido"
            if (!next) overlayView.clear()
        }

        if (ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA)
            == PackageManager.PERMISSION_GRANTED
        ) {
            startCamera()
        } else {
            permissionLauncher.launch(Manifest.permission.CAMERA)
        }
    }

    private fun startCamera() {
        val cameraProviderFuture = ProcessCameraProvider.getInstance(this)
        cameraProviderFuture.addListener({
            val cameraProvider = cameraProviderFuture.get()

            val preview = Preview.Builder().build().also {
                it.setSurfaceProvider(previewView.surfaceProvider)
            }

            val resolutionSelector = ResolutionSelector.Builder()
                .setResolutionStrategy(
                    ResolutionStrategy(
                        Size(640, 480),
                        ResolutionStrategy.FALLBACK_RULE_CLOSEST_HIGHER_THEN_LOWER
                    )
                )
                .build()

            val imageAnalysis = ImageAnalysis.Builder()
                .setResolutionSelector(resolutionSelector)
                .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
                .build()
                .also { analysis ->
                    analysis.setAnalyzer(cameraExecutor) { imageProxy ->
                        processFrame(imageProxy)
                    }
                }

            try {
                cameraProvider.unbindAll()
                cameraProvider.bindToLifecycle(
                    this,
                    CameraSelector.DEFAULT_BACK_CAMERA,
                    preview,
                    imageAnalysis
                )
            } catch (exc: Exception) {
                runOnUiThread {
                    tvStatus.text = "Error cámara: ${exc.message}"
                }
            }
        }, ContextCompat.getMainExecutor(this))
    }

    private fun processFrame(imageProxy: ImageProxy) {
        try {
            if (!isStreaming.get()) return

            val now = System.currentTimeMillis()
            if (now - lastFrameSentMs < throttleMs) return

            // Drop-frame policy: skip if previous HTTP request is still in flight
            if (!isSending.compareAndSet(false, true)) return

            lastFrameSentMs = now
            val tStart = System.nanoTime()
            val jpegBytes = imageProxyToJpeg(imageProxy)
            val edgeLatencyMs = (System.nanoTime() - tStart) / 1_000_000.0

            sendToFog(jpegBytes, edgeLatencyMs)
        } finally {
            imageProxy.close()
        }
    }

    private fun imageProxyToJpeg(imageProxy: ImageProxy): ByteArray {
        val rawBitmap = imageProxy.toBitmap()
        val rotation = imageProxy.imageInfo.rotationDegrees
        val bitmap = if (rotation != 0) {
            val matrix = Matrix().apply { postRotate(rotation.toFloat()) }
            Bitmap.createBitmap(rawBitmap, 0, 0, rawBitmap.width, rawBitmap.height, matrix, true)
                .also { rawBitmap.recycle() }
        } else {
            rawBitmap
        }

        val out = ByteArrayOutputStream()
        bitmap.compress(Bitmap.CompressFormat.JPEG, jpegQuality, out)
        bitmap.recycle()
        return out.toByteArray()
    }

    private fun sendToFog(jpegBytes: ByteArray, edgeLatencyMs: Double) {
        val baseUrl = etFogUrl.text.toString().trim()
        if (baseUrl.isEmpty()) {
            isSending.set(false)
            return
        }

        val urlWithParams = "$baseUrl?device_id=$deviceId&edge_latency_ms=${"%.1f".format(edgeLatencyMs)}"
        val body = MultipartBody.Builder()
            .setType(MultipartBody.FORM)
            .addFormDataPart(
                "frame",
                "frame.jpg",
                jpegBytes.toRequestBody("image/jpeg".toMediaType())
            )
            .build()

        val request = Request.Builder()
            .url(urlWithParams)
            .post(body)
            .build()

        httpClient.newCall(request).enqueue(object : Callback {
            override fun onFailure(call: Call, e: IOException) {
                isSending.set(false)
                runOnUiThread {
                    tvStatus.text = "Error red Fog: ${e.message}"
                }
            }

            override fun onResponse(call: Call, response: Response) {
                isSending.set(false)
                response.use { resp ->
                    val raw = resp.body?.string().orEmpty()
                    if (!resp.isSuccessful) {
                        runOnUiThread {
                            tvStatus.text = "HTTP ${resp.code}"
                        }
                        return
                    }
                    try {
                        val json = JSONObject(raw)
                        val fogMs = json.optDouble("fog_latency_ms", 0.0)
                        val frameW = json.optInt("frame_width", 640)
                        val frameH = json.optInt("frame_height", 480)
                        val forwarded = json.optBoolean("forwarded_to_aws", false)
                        val eventType = json.optString("event_type", "-")
                        val counts = json.optJSONObject("counts")?.toString() ?: "{}"
                        val detArray = json.optJSONArray("detections")
                        val boxes = mutableListOf<DetectionBox>()
                        if (detArray != null) {
                            for (i in 0 until detArray.length()) {
                                val item = detArray.getJSONObject(i)
                                val bbox = item.optJSONArray("bbox") ?: continue
                                if (bbox.length() == 4) {
                                    boxes.add(
                                        DetectionBox(
                                            label = item.optString("label", "obj"),
                                            confidence = item.optDouble("confidence", 0.0).toFloat(),
                                            x1 = bbox.getDouble(0).toFloat(),
                                            y1 = bbox.getDouble(1).toFloat(),
                                            x2 = bbox.getDouble(2).toFloat(),
                                            y2 = bbox.getDouble(3).toFloat()
                                        )
                                    )
                                }
                            }
                        }
                        overlayView.updateDetections(boxes, frameW, frameH)
                        val kb = jpegBytes.size / 1024
                        runOnUiThread {
                            tvStatus.text = "Fog: ${fogMs}ms | ${kb}KB\nObjs: $counts\nAWS: $forwarded ($eventType)"
                        }
                    } catch (_: Exception) {
                        runOnUiThread {
                            tvStatus.text = "OK (${resp.code})"
                        }
                    }
                }
            }
        })
    }

    override fun onDestroy() {
        super.onDestroy()
        cameraExecutor.shutdown()
    }
}
