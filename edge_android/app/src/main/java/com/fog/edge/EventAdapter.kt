package com.fog.edge

import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import android.widget.ImageView
import android.widget.TextView
import androidx.recyclerview.widget.RecyclerView
import coil.load

class EventAdapter : RecyclerView.Adapter<EventAdapter.EventViewHolder>() {

    private var items: List<EventItem> = emptyList()

    fun submitList(newItems: List<EventItem>) {
        items = newItems
        notifyDataSetChanged()
    }

    override fun onCreateViewHolder(parent: ViewGroup, viewType: Int): EventViewHolder {
        val view = LayoutInflater.from(parent.context).inflate(R.layout.item_event, parent, false)
        return EventViewHolder(view)
    }

    override fun onBindViewHolder(holder: EventViewHolder, position: Int) {
        holder.bind(items[position])
    }

    override fun getItemCount(): Int = items.size

    class EventViewHolder(itemView: View) : RecyclerView.ViewHolder(itemView) {
        private val ivThumb: ImageView = itemView.findViewById(R.id.ivThumb)
        private val tvTitle: TextView = itemView.findViewById(R.id.tvTitle)
        private val tvMeta: TextView = itemView.findViewById(R.id.tvMeta)
        private val tvTime: TextView = itemView.findViewById(R.id.tvTime)
        private val tvAlertBadge: TextView = itemView.findViewById(R.id.tvAlertBadge)

        fun bind(item: EventItem) {
            val pct = (item.confidence * 100).toInt()
            tvTitle.text = "${item.label} ($pct%)"
            val fogStr = item.fogLatencyMs?.let { " | fog: ${it}ms" } ?: ""
            tvMeta.text = "${item.eventType} | ${item.deviceId}$fogStr"
            tvTime.text = item.timestamp

            if (item.alert == "1" || !item.alertRule.isNullOrBlank()) {
                tvAlertBadge.visibility = View.VISIBLE
                tvAlertBadge.text = "ALERTA: ${item.alertRule ?: "regla"}"
            } else {
                tvAlertBadge.visibility = View.GONE
            }

            if (!item.fotoUrl.isNullOrBlank()) {
                ivThumb.load(item.fotoUrl) {
                    crossfade(true)
                    placeholder(android.R.drawable.ic_menu_gallery)
                    error(android.R.drawable.ic_menu_report_image)
                }
            } else {
                ivThumb.setImageResource(android.R.drawable.ic_menu_gallery)
            }
        }
    }
}
