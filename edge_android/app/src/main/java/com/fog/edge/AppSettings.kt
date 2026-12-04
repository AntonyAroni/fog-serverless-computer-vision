package com.fog.edge

import android.content.Context
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.intPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

private val Context.dataStore by preferencesDataStore(name = "fog_settings")

data class FogSettings(
    val deviceId: String = "edge-android-01",
    val manualFogUrl: String = "",
    val fps: Int = 3,
    val jpegQuality: Int = 75
) {
    val throttleMs: Long
        get() = (1000L / fps.coerceIn(1, 5))
}

class AppSettings(private val context: Context) {

    private object Keys {
        val DEVICE_ID = stringPreferencesKey("device_id")
        val MANUAL_FOG_URL = stringPreferencesKey("manual_fog_url")
        val FPS = intPreferencesKey("fps")
        val JPEG_QUALITY = intPreferencesKey("jpeg_quality")
    }

    val settingsFlow: Flow<FogSettings> = context.dataStore.data.map { prefs ->
        FogSettings(
            deviceId = prefs[Keys.DEVICE_ID]?.takeIf { it.isNotBlank() } ?: "edge-android-01",
            manualFogUrl = prefs[Keys.MANUAL_FOG_URL].orEmpty(),
            fps = (prefs[Keys.FPS] ?: 3).coerceIn(1, 5),
            jpegQuality = (prefs[Keys.JPEG_QUALITY] ?: 75).coerceIn(40, 95)
        )
    }

    suspend fun save(settings: FogSettings) {
        context.dataStore.edit { prefs ->
            prefs[Keys.DEVICE_ID] = settings.deviceId.trim().ifEmpty { "edge-android-01" }
            prefs[Keys.MANUAL_FOG_URL] = settings.manualFogUrl.trim()
            prefs[Keys.FPS] = settings.fps.coerceIn(1, 5)
            prefs[Keys.JPEG_QUALITY] = settings.jpegQuality.coerceIn(40, 95)
        }
    }
}
