package com.fog.edge

import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.NetworkRequest

/**
 * Sigue la red Wi-Fi del celular. Las peticiones al fog salen atadas a ella, para que
 * Android no las mande por datos móviles cuando el Wi-Fi no tiene internet (problema de la Fase 5).
 *
 * Si el celular es el que comparte el hotspot no hay red Wi-Fi cliente: [current] queda en null
 * y se usa la ruta por defecto, que igual llega a la laptop por la subred local.
 */
object WifiNetwork {

    @Volatile
    var current: Network? = null
        private set

    private var connectivity: ConnectivityManager? = null

    private val callback = object : ConnectivityManager.NetworkCallback() {
        override fun onAvailable(network: Network) {
            current = network
        }

        override fun onLost(network: Network) {
            if (current == network) current = null
        }
    }

    fun start(context: Context) {
        if (connectivity != null) return
        val cm = context.applicationContext.getSystemService(ConnectivityManager::class.java)
        val request = NetworkRequest.Builder()
            .addTransportType(NetworkCapabilities.TRANSPORT_WIFI)
            .build()
        cm.registerNetworkCallback(request, callback)
        connectivity = cm
    }

    fun stop() {
        val cm = connectivity ?: return
        connectivity = null
        try {
            cm.unregisterNetworkCallback(callback)
        } catch (_: IllegalArgumentException) {
            // No estaba registrado.
        }
        current = null
    }
}
