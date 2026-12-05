package com.fog.edge

import android.os.Bundle
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.EditText
import android.widget.TextView
import androidx.fragment.app.Fragment
import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch

class SettingsFragment : Fragment() {

    private lateinit var etDeviceId: EditText
    private lateinit var etManualFogUrl: EditText
    private lateinit var etFps: EditText
    private lateinit var etJpegQuality: EditText
    private lateinit var btnSave: Button
    private lateinit var btnRescan: Button
    private lateinit var tvStatus: TextView

    override fun onCreateView(
        inflater: LayoutInflater,
        container: ViewGroup?,
        savedInstanceState: Bundle?
    ): View = inflater.inflate(R.layout.fragment_settings, container, false)

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        super.onViewCreated(view, savedInstanceState)
        etDeviceId = view.findViewById(R.id.etDeviceId)
        etManualFogUrl = view.findViewById(R.id.etManualFogUrl)
        etFps = view.findViewById(R.id.etFps)
        etJpegQuality = view.findViewById(R.id.etJpegQuality)
        btnSave = view.findViewById(R.id.btnSaveSettings)
        btnRescan = view.findViewById(R.id.btnRescanMdns)
        tvStatus = view.findViewById(R.id.tvSettingsStatus)

        val mainActivity = requireActivity() as MainActivity

        viewLifecycleOwner.lifecycleScope.launch {
            val current = mainActivity.appSettings.settingsFlow.first()
            etDeviceId.setText(current.deviceId)
            etManualFogUrl.setText(current.manualFogUrl)
            etFps.setText(current.fps.toString())
            etJpegQuality.setText(current.jpegQuality.toString())

            val mdnsUrl = mainActivity.discoveredFogUrl.value
            if (mdnsUrl.isNotBlank()) {
                tvStatus.text = "mDNS activo: ${mainActivity.discoveredNodeName.value} ($mdnsUrl)"
            }
        }

        btnSave.setOnClickListener {
            val updated = FogSettings(
                deviceId = etDeviceId.text.toString(),
                manualFogUrl = etManualFogUrl.text.toString(),
                fps = etFps.text.toString().toIntOrNull() ?: 3,
                jpegQuality = etJpegQuality.text.toString().toIntOrNull() ?: 75
            )
            viewLifecycleOwner.lifecycleScope.launch {
                mainActivity.appSettings.save(updated)
                tvStatus.text = "Ajustes guardados (device_id=${updated.deviceId.trim().ifEmpty { "edge-android-01" }}, ${updated.fps.coerceIn(1, 5)} FPS)"
            }
        }

        btnRescan.setOnClickListener {
            mainActivity.restartMdns()
            tvStatus.text = "Buscando nodo _fogcv._tcp por mDNS..."
        }
    }
}
