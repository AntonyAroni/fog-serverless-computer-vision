package com.fog.edge

import org.json.JSONObject

data class InferResult(
    val detections: List<DetectionBox>,
    val countsText: String,
    val frameWidth: Int,
    val frameHeight: Int,
    val latencyMs: Double,
    val queuedToAws: Boolean,
    val eventType: String,
    val fromCloud: Boolean
)

data class EventItem(
    val deviceId: String,
    val fogNodeId: String,
    val timestamp: String,
    val eventType: String,
    val label: String,
    val confidence: Double,
    val fogLatencyMs: Double?,
    val alert: String?,
    val alertRule: String?,
    val fotoUrl: String?
)

data class EventsPage(
    val items: List<EventItem>,
    val next: String?
)

object ApiParsers {

    fun parseInferResponse(raw: String, fromCloud: Boolean): InferResult {
        val json = JSONObject(raw)
        val latencyMs = if (fromCloud) {
            json.optDouble("latency_ms", 0.0)
        } else {
            json.optDouble("fog_latency_ms", 0.0)
        }
        val frameW = json.optInt("frame_width", 640)
        val frameH = json.optInt("frame_height", 480)
        val queued = json.optBoolean("queued_to_aws", false)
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

        return InferResult(
            detections = boxes,
            countsText = counts,
            frameWidth = frameW,
            frameHeight = frameH,
            latencyMs = latencyMs,
            queuedToAws = queued,
            eventType = eventType,
            fromCloud = fromCloud
        )
    }

    fun parseEventsResponse(raw: String): List<EventItem> = parseEventsPage(raw).items

    fun parseEventsPage(raw: String): EventsPage {
        val json = JSONObject(raw)
        val items = json.optJSONArray("items") ?: return EventsPage(emptyList(), null)
        val list = mutableListOf<EventItem>()
        for (i in 0 until items.length()) {
            val obj = items.getJSONObject(i)
            list.add(
                EventItem(
                    deviceId = obj.optString("device_id", ""),
                    fogNodeId = obj.optString("fog_node_id", ""),
                    timestamp = obj.optString("timestamp", ""),
                    eventType = obj.optString("event_type", ""),
                    label = obj.optString("label", "none"),
                    confidence = obj.optDouble("confidence", 0.0),
                    fogLatencyMs = if (obj.has("fog_latency_ms")) obj.optDouble("fog_latency_ms") else null,
                    alert = obj.optString("alert", "").takeIf { it.isNotEmpty() },
                    alertRule = obj.optString("alert_rule", "").takeIf { it.isNotEmpty() },
                    fotoUrl = obj.optString("foto_url", "").takeIf { it.isNotEmpty() && it != "null" }
                )
            )
        }
        val nextToken = json.optString("next", "").takeIf { it.isNotEmpty() && it != "null" }
        return EventsPage(list, nextToken)
    }
}
