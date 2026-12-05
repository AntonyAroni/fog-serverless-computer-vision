package com.fog.edge

import android.os.Bundle
import androidx.appcompat.app.AppCompatActivity
import androidx.fragment.app.Fragment
import androidx.lifecycle.lifecycleScope
import com.google.android.material.bottomnavigation.BottomNavigationView
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.launch

class MainActivity : AppCompatActivity() {

    lateinit var appSettings: AppSettings
        private set

    val discoveredFogUrl = MutableStateFlow("")
    val discoveredNodeName = MutableStateFlow("")

    private lateinit var mdnsDiscovery: MdnsDiscovery

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        appSettings = AppSettings(applicationContext)
        lifecycleScope.launch { appSettings.ensureDeviceId() }
        WifiNetwork.start(applicationContext)
        mdnsDiscovery = MdnsDiscovery(
            context = applicationContext,
            onNodeFound = { url, name ->
                discoveredFogUrl.value = url
                discoveredNodeName.value = name
            },
            onNodeLost = {
                discoveredFogUrl.value = ""
                discoveredNodeName.value = ""
            }
        )
        mdnsDiscovery.start()

        val bottomNav = findViewById<BottomNavigationView>(R.id.bottomNav)
        if (savedInstanceState == null) {
            openTab(CameraFragment())
        }

        bottomNav.setOnItemSelectedListener { item ->
            val fragment: Fragment = when (item.itemId) {
                R.id.nav_camera -> CameraFragment()
                R.id.nav_history -> HistoryFragment()
                R.id.nav_alerts -> AlertsFragment()
                R.id.nav_settings -> SettingsFragment()
                else -> CameraFragment()
            }
            openTab(fragment)
            true
        }
    }

    fun restartMdns() {
        discoveredFogUrl.value = ""
        discoveredNodeName.value = ""
        mdnsDiscovery.start()
    }

    private fun openTab(fragment: Fragment) {
        supportFragmentManager.beginTransaction()
            .replace(R.id.fragmentContainer, fragment)
            .commit()
    }

    override fun onDestroy() {
        super.onDestroy()
        mdnsDiscovery.stop()
        if (isFinishing) WifiNetwork.stop()
    }
}
