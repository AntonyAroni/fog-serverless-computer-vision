package com.fog.edge

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.util.AttributeSet
import android.view.View
import kotlin.math.max

data class DetectionBox(
    val label: String,
    val confidence: Float,
    val x1: Float,
    val y1: Float,
    val x2: Float,
    val y2: Float
)

class DetectionOverlayView @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null
) : View(context, attrs) {

    private var boxes: List<DetectionBox> = emptyList()
    private var sourceWidth: Int = 1
    private var sourceHeight: Int = 1

    private val boxPaint = Paint().apply {
        color = Color.parseColor("#00E676")
        style = Paint.Style.STROKE
        strokeWidth = 6f
        isAntiAlias = true
    }

    private val labelBgPaint = Paint().apply {
        color = Color.parseColor("#CC00E676")
        style = Paint.Style.FILL
    }

    private val textPaint = Paint().apply {
        color = Color.BLACK
        textSize = 38f
        isFakeBoldText = true
        isAntiAlias = true
    }

    fun updateDetections(newBoxes: List<DetectionBox>, frameWidth: Int, frameHeight: Int) {
        boxes = newBoxes
        sourceWidth = max(frameWidth, 1)
        sourceHeight = max(frameHeight, 1)
        postInvalidate()
    }

    fun clear() {
        boxes = emptyList()
        postInvalidate()
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        if (boxes.isEmpty() || width == 0 || height == 0) return

        // Match PreviewView default FILL_CENTER scaling
        val scale = max(width.toFloat() / sourceWidth, height.toFloat() / sourceHeight)
        val dx = (width - sourceWidth * scale) / 2f
        val dy = (height - sourceHeight * scale) / 2f

        for (box in boxes) {
            val left = box.x1 * scale + dx
            val top = box.y1 * scale + dy
            val right = box.x2 * scale + dx
            val bottom = box.y2 * scale + dy

            val rect = RectF(left, top, right, bottom)
            canvas.drawRect(rect, boxPaint)

            val labelText = "${box.label} ${(box.confidence * 100).toInt()}%"
            val textWidth = textPaint.measureText(labelText)
            val textHeight = textPaint.fontMetrics.let { it.bottom - it.top }
            val pad = 10f

            val bgTop = max(0f, top - textHeight - pad)
            val bgRect = RectF(left, bgTop, left + textWidth + pad * 2, bgTop + textHeight + pad)
            canvas.drawRect(bgRect, labelBgPaint)
            canvas.drawText(labelText, left + pad, bgRect.bottom - pad / 2f, textPaint)
        }
    }
}
