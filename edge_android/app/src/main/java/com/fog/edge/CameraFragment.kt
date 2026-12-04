package com.fog.edge

import android.Manifest
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.Matrix
import android.os.Bundle
import android.util.Size
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.TextView
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageProxy
import androidx.camera.core.Preview
import androidx.camera.core.resolutionselector.ResolutionSelector
import androidx.camera.core.resolutionselector.ResolutionStrategy
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.core.content.ContextCompat
import androidx.fragment.app.Fragment
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.ByteArrayOutputStream
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicBoolean
import java.util.concurrent.atomic.AtomicInteger

class CameraFragment : Fragment() {

    private lateinit var previewView: PreviewView
    private lateinit var overlayView: DetectionOverlayView
    private lateinit var tvNodeBanner: TextView
    private lateinit var btnToggle: Button
    private lateinit var btnCapture: Button
    private lateinit var tvStatus: TextView

    private lateinit var cameraExecutor: ExecutorService
    private val isStreaming = AtomicBoolean(false)
    private val isSending = AtomicBoolean(false)
    private val captureOnce = AtomicBoolean(false)
    private val consecutiveFogErrors = AtomicInteger(0)

    @Volatile
    private var currentSettings = FogSettings()

    @Volatile
    private var lastFrameSentMs = 0L

    private val permissionLauncher = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) startCamera()
        else Toast.makeText(requireContext(), "Permiso de cámara requerido", Toast.LENGTH_LONG).show()
    }

    override fun onCreateView(
        inflater: LayoutInflater,
        container: ViewGroup?,
        savedInstanceState: Bundle?
    ): View = inflater.inflate(R.layout.fragment_camera, container, false)

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        super.onViewCreated(view, savedInstanceState)
        previewView = view.findViewById(R.id.previewView)
        overlayView = view.findViewById(R.id.overlayView)
        tvNodeBanner = view.findViewById(R.id.tvNodeBanner)
        btnToggle = view.findViewById(R.id.btnToggle)
        btnCapture = view.findViewById(R.id.btnCapture)
        tvStatus = view.findViewById(R.id.tvStatus)

        cameraExecutor = Executors.newSingleThreadExecutor()

        val mainActivity = requireActivity() as MainActivity
        viewLifecycleOwner.lifecycleScope.launch {
            viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
                launch {
                    mainActivity.appSettings.settingsFlow.collect { settings ->
                        currentSettings = settings
                        refreshNodeBanner()
                    }
                }
                launch {
                    mainActivity.discoveredFogUrl.collect {
                        consecutiveFogErrors.set(0)
                        refreshNodeBanner()
                    }
                }
            }
        }

        btnToggle.setOnClickListener {
            val next = !isStreaming.get()
            isStreaming.set(next)
            btnToggle.text = if (next) "Detener" else "Iniciar"
            tvStatus.text = if (next) "Enviando..." else "Detenido"
            if (!next) overlayView.clear()
        }

        btnCapture.setOnClickListener {
            captureOnce.set(true)
            tvStatus.text = "Capturando frame..."
        }

        if (ContextCompat.checkSelfPermission(requireContext(), Manifest.permission.CAMERA)
            == PackageManager.PERMISSION_GRANTED
        ) {
            startCamera()
        } else {
            permissionLauncher.launch(Manifest.permission.CAMERA)
        }
    }

    private fun activeFogUrl(): String {
        val mainActivity = activity as? MainActivity
        val mdnsUrl = mainActivity?.discoveredFogUrl?.value.orEmpty()
        return mdnsUrl.ifBlank { currentSettings.manualFogUrl.trim() }
    }

    private fun refreshNodeBanner() {
        if (!isAdded) return
        val mainActivity = activity as? MainActivity ?: return
        val mdnsUrl = mainActivity.discoveredFogUrl.value
        val mdnsName = mainActivity.discoveredNodeName.value
        val manualUrl = currentSettings.manualFogUrl.trim()
        val errors = consecutiveFogErrors.get()

        when {
            errors >= 2 -> {
                tvNodeBanner.setTextColor(Color.parseColor("#FFB74D"))
                tvNodeBanner.text = "Modo sin Fog (Nube AWS /infer) — Fog no responde"
            }
            mdnsUrl.isNotBlank() -> {
                tvNodeBanner.setTextColor(Color.parseColor("#00E676"))
                tvNodeBanner.text = "Fog mDNS: $mdnsName ($mdnsUrl)"
            }
            manualUrl.isNotBlank() -> {
                tvNodeBanner.setTextColor(Color.parseColor("#81D4FA"))
                tvNodeBanner.text = "Fog manual: $manualUrl"
            }
            else -> {
                tvNodeBanner.setTextColor(Color.parseColor("#FFB74D"))
                tvNodeBanner.text = "Sin nodo Fog — usando Nube AWS (/infer)"
            }
        }
    }

    private fun startCamera() {
        val cameraProviderFuture = ProcessCameraProvider.getInstance(requireContext())
        cameraProviderFuture.addListener({
            if (!isAdded) return@addListener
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
                    viewLifecycleOwner,
                    CameraSelector.DEFAULT_BACK_CAMERA,
                    preview,
                    imageAnalysis
                )
            } catch (exc: Exception) {
                tvStatus.text = "Error cámara: ${exc.message}"
            }
        }, ContextCompat.getMainExecutor(requireContext()))
    }

    private fun processFrame(imageProxy: ImageProxy) {
        try {
            val singleShot = captureOnce.getAndSet(false)
            if (!isStreaming.get() && !singleShot) return

            val settings = currentSettings
            val now = System.currentTimeMillis()
            if (!singleShot && (now - lastFrameSentMs < settings.throttleMs)) return

            if (!isSending.compareAndSet(false, true)) return

            lastFrameSentMs = now
            val tEncodeStart = System.nanoTime()
            val jpegBytes = imageProxyToJpeg(imageProxy, settings.jpegQuality)
            val edgeLatencyMs = (System.nanoTime() - tEncodeStart) / 1_000_000.0

            dispatchFrame(jpegBytes, edgeLatencyMs, settings)
        } finally {
            imageProxy.close()
        }
    }

    private fun imageProxyToJpeg(imageProxy: ImageProxy, quality: Int): ByteArray {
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
        bitmap.compress(Bitmap.CompressFormat.JPEG, quality, out)
        bitmap.recycle()
        return out.toByteArray()
    }

    private fun dispatchFrame(jpegBytes: ByteArray, edgeLatencyMs: Double, settings: FogSettings) {
        viewLifecycleOwner.lifecycleScope.launch(Dispatchers.Main) {
            val fogUrl = activeFogUrl()
            val useCloudOnly = fogUrl.isBlank() || consecutiveFogErrors.get() >= 2

            val tRttStart = System.nanoTime()
            val outcome = withContext(Dispatchers.IO) {
                runCatching {
                    if (useCloudOnly) {
                        AwsApiClient.inferCloud(settings.deviceId, jpegBytes)
                    } else {
                        try {
                            val res = AwsApiClient.inferFog(fogUrl, settings.deviceId, jpegBytes, edgeLatencyMs)
                            consecutiveFogErrors.set(0)
                            res
                        } catch (fogErr: Exception) {
                            val errs = consecutiveFogErrors.incrementAndGet()
                            if (errs >= 2) {
                                AwsApiClient.inferCloud(settings.deviceId, jpegBytes)
                            } else {
                                throw fogErr
                            }
                        }
                    }
                }
            }
            val rttMs = (System.nanoTime() - tRttStart) / 1_000_000.0
            isSending.set(false)
            if (!isAdded) return@launch

            refreshNodeBanner()
            outcome.onSuccess { res ->
                // Always update overlay on the main thread
                overlayView.updateDetections(res.detections, res.frameWidth, res.frameHeight)
                val kb = jpegBytes.size / 1024
                val modeTag = if (res.fromCloud) "NUBE" else "FOG"
                tvStatus.text = "$modeTag RTT: ${"%.0f".format(rttMs)}ms | Inf: ${res.latencyMs}ms | ${kb}KB\nObjs: ${res.countsText}"
            }.onFailure { err ->
                tvStatus.text = "Error: ${err.message}"
            }
        }
    }

    override fun onDestroyView() {
        super.onDestroyView()
        if (::cameraExecutor.isInitialized) {
            cameraExecutor.shutdown()
        }
    }
}
