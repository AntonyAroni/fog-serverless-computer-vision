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
import androidx.recyclerview.widget.LinearLayoutManager
import androidx.recyclerview.widget.RecyclerView
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

class HistoryFragment : Fragment() {

    private lateinit var etDateFilter: EditText
    private lateinit var etClassFilter: EditText
    private lateinit var btnRefresh: Button
    private lateinit var tvStatus: TextView
    private lateinit var recyclerView: RecyclerView
    private val adapter = EventAdapter()

    override fun onCreateView(
        inflater: LayoutInflater,
        container: ViewGroup?,
        savedInstanceState: Bundle?
    ): View = inflater.inflate(R.layout.fragment_history, container, false)

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        super.onViewCreated(view, savedInstanceState)
        etDateFilter = view.findViewById(R.id.etDateFilter)
        etClassFilter = view.findViewById(R.id.etClassFilter)
        btnRefresh = view.findViewById(R.id.btnRefreshHistory)
        tvStatus = view.findViewById(R.id.tvHistoryStatus)
        recyclerView = view.findViewById(R.id.rvHistory)

        recyclerView.layoutManager = LinearLayoutManager(requireContext())
        recyclerView.adapter = adapter

        btnRefresh.setOnClickListener { loadHistory() }
        loadHistory()
    }

    private fun loadHistory() {
        val mainActivity = activity as? MainActivity ?: return
        tvStatus.text = "Consultando AWS..."
        viewLifecycleOwner.lifecycleScope.launch {
            val settings = mainActivity.appSettings.settingsFlow.first()
            val dateVal = etDateFilter.text.toString().trim().takeIf { it.isNotEmpty() }
            val classVal = etClassFilter.text.toString().trim().takeIf { it.isNotEmpty() }

            val result = withContext(Dispatchers.IO) {
                runCatching {
                    val collected = mutableListOf<EventItem>()
                    var nextCursor: String? = null
                    for (attempt in 0 until 3) {
                        val page = AwsApiClient.fetchEventsPage(
                            deviceId = settings.deviceId,
                            dateDesde = dateVal,
                            label = classVal,
                            alertOnly = false,
                            limit = 30,
                            nextToken = nextCursor
                        )
                        collected.addAll(page.items)
                        nextCursor = page.next
                        if (collected.isNotEmpty() || nextCursor == null) break
                    }
                    collected.toList()
                }
            }
            if (!isAdded) return@launch
            result.onSuccess { items ->
                adapter.submitList(items)
                tvStatus.text = "${items.size} eventos (${settings.deviceId})"
            }.onFailure { err ->
                tvStatus.text = "Error: ${err.message}"
            }
        }
    }
}
