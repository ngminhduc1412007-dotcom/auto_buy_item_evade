package com.autobuycola.evade

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.annotation.SuppressLint
import android.content.res.ColorStateList
import android.graphics.Color
import android.graphics.Path
import android.graphics.PixelFormat
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.LayoutInflater
import android.view.MotionEvent
import android.view.View
import android.view.WindowManager
import android.view.accessibility.AccessibilityEvent
import android.widget.Button
import android.widget.TextView
import kotlin.random.Random

class AutoHoldAccessibilityService : AccessibilityService() {

    companion object {
        @Volatile
        var instance: AutoHoldAccessibilityService? = null
            private set
    }

    private lateinit var windowManager: WindowManager
    private val mainHandler = Handler(Looper.getMainLooper())

    private var targetView: View? = null
    private var targetParams: WindowManager.LayoutParams? = null

    private var controlsView: View? = null
    private var controlsParams: WindowManager.LayoutParams? = null
    private var btnToggle: Button? = null
    private var tvCount: TextView? = null

    private var isRunning = false
    private var cycleCount = 0
    private var generation = 0L

    override fun onServiceConnected() {
        super.onServiceConnected()
        instance = this
        windowManager = getSystemService(WINDOW_SERVICE) as WindowManager
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        // Không cần xử lý sự kiện UI hệ thống; chỉ dùng dịch vụ để chèn gesture & overlay.
    }

    override fun onInterrupt() {
        stopAutoLoop()
    }

    override fun onUnbind(intent: android.content.Intent?): Boolean {
        hideOverlay()
        if (instance === this) {
            instance = null
        }
        return super.onUnbind(intent)
    }

    override fun onDestroy() {
        hideOverlay()
        if (instance === this) {
            instance = null
        }
        super.onDestroy()
    }

    fun showOverlay() {
        mainHandler.post {
            if (targetView != null && controlsView != null) {
                return@post
            }
            createOverlays()
        }
    }

    fun hideOverlay() {
        mainHandler.post {
            stopAutoLoop()
            removeViewSafely(targetView)
            removeViewSafely(controlsView)
            targetView = null
            targetParams = null
            controlsView = null
            controlsParams = null
            btnToggle = null
            tvCount = null
        }
    }

    private fun removeViewSafely(view: View?) {
        if (view != null) {
            try {
                windowManager.removeView(view)
            } catch (_: IllegalArgumentException) {
            }
        }
    }

    @SuppressLint("InflateParams")
    private fun createOverlays() {
        val inflater = LayoutInflater.from(this)
        val dm = resources.displayMetrics
        val defaultTargetX = (dm.widthPixels / 2) - dpToPx(24)
        val defaultTargetY = (dm.heightPixels / 2) - dpToPx(24)
        val (savedX, savedY) = AutoBuyPrefs.loadTargetPosition(this, defaultTargetX, defaultTargetY)

        val tView = inflater.inflate(R.layout.overlay_target, null)
        val tParams = WindowManager.LayoutParams(
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
            PixelFormat.TRANSLUCENT,
        ).apply {
            gravity = Gravity.TOP or Gravity.START
            x = savedX
            y = savedY
        }
        attachDragListener(tView, tParams) { finalX, finalY ->
            AutoBuyPrefs.saveTargetPosition(this, finalX, finalY)
        }
        windowManager.addView(tView, tParams)
        targetView = tView
        targetParams = tParams

        val cView = inflater.inflate(R.layout.overlay_controls, null)
        val cParams = WindowManager.LayoutParams(
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE,
            PixelFormat.TRANSLUCENT,
        ).apply {
            gravity = Gravity.TOP or Gravity.START
            x = dpToPx(16)
            y = dpToPx(80)
        }

        val dragHandle = cView.findViewById<View>(R.id.tvDragHandle)
        attachDragListener(dragHandle, cParams, moveTarget = cView)

        btnToggle = cView.findViewById(R.id.btnOverlayToggle)
        tvCount = cView.findViewById(R.id.tvOverlayCount)
        val btnClose = cView.findViewById<Button>(R.id.btnOverlayClose)

        btnToggle?.setOnClickListener {
            if (isRunning) {
                stopAutoLoop()
            } else {
                startAutoLoop()
            }
        }
        btnClose.setOnClickListener {
            hideOverlay()
        }

        windowManager.addView(cView, cParams)
        controlsView = cView
        controlsParams = cParams
        updateOverlayControlsUi()
    }

    @SuppressLint("ClickableViewAccessibility")
    private fun attachDragListener(
        touchView: View,
        params: WindowManager.LayoutParams,
        moveTarget: View = touchView,
        onDrop: ((Int, Int) -> Unit)? = null,
    ) {
        var startX = 0
        var startY = 0
        var touchStartX = 0f
        var touchStartY = 0f

        touchView.setOnTouchListener { _, event ->
            when (event.actionMasked) {
                MotionEvent.ACTION_DOWN -> {
                    startX = params.x
                    startY = params.y
                    touchStartX = event.rawX
                    touchStartY = event.rawY
                    true
                }
                MotionEvent.ACTION_MOVE -> {
                    params.x = startX + (event.rawX - touchStartX).toInt()
                    params.y = startY + (event.rawY - touchStartY).toInt()
                    try {
                        windowManager.updateViewLayout(moveTarget, params)
                    } catch (_: IllegalArgumentException) {
                    }
                    true
                }
                MotionEvent.ACTION_UP -> {
                    onDrop?.invoke(params.x, params.y)
                    true
                }
                else -> false
            }
        }
    }

    private fun startAutoLoop() {
        if (isRunning) return
        isRunning = true
        generation += 1L
        setTargetTouchable(false)
        updateOverlayControlsUi()
        scheduleNextGesture(generation, 50L)
    }

    private fun stopAutoLoop() {
        isRunning = false
        generation += 1L
        mainHandler.removeCallbacksAndMessages(null)
        setTargetTouchable(true)
        updateOverlayControlsUi()
    }

    private fun setTargetTouchable(touchable: Boolean) {
        val view = targetView ?: return
        val params = targetParams ?: return
        params.flags = if (touchable) {
            params.flags and WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE.inv()
        } else {
            params.flags or WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE
        }
        try {
            windowManager.updateViewLayout(view, params)
        } catch (_: IllegalArgumentException) {
        }
    }

    private fun scheduleNextGesture(currentGen: Long, delayMs: Long) {
        mainHandler.postDelayed({
            if (!isRunning || currentGen != generation) {
                return@postDelayed
            }
            performHoldStep(currentGen)
        }, delayMs)
    }

    private fun performHoldStep(currentGen: Long) {
        val tView = targetView ?: return
        val settings = AutoBuyPrefs.load(this)

        val loc = IntArray(2)
        tView.getLocationOnScreen(loc)
        val cx = (loc[0] + tView.width / 2f).coerceAtLeast(1f)
        val cy = (loc[1] + tView.height / 2f).coerceAtLeast(1f)

        val rawHoldMs = if (settings.mode == AutoBuySettings.MODE_HOLD) {
            randomRange(settings.holdMinMs, settings.holdMaxMs)
        } else {
            settings.clickHoldMs
        }
        val maxDuration = GestureDescription.getMaxGestureDuration()
        val holdMs = rawHoldMs.coerceIn(1L, maxDuration)

        val rawRestMs = if (settings.mode == AutoBuySettings.MODE_HOLD) {
            randomRange(settings.restMinMs, settings.restMaxMs)
        } else {
            randomRange(settings.clickRestMinMs, settings.clickRestMaxMs)
        }
        val restMs = rawRestMs.coerceAtLeast(0L)

        val path = Path().apply {
            moveTo(cx, cy)
        }
        val stroke = GestureDescription.StrokeDescription(path, 0L, holdMs)
        val gesture = GestureDescription.Builder().addStroke(stroke).build()

        val dispatched = dispatchGesture(
            gesture,
            object : GestureResultCallback() {
                override fun onCompleted(gestureDescription: GestureDescription?) {
                    if (!isRunning || currentGen != generation) return
                    cycleCount += 1
                    updateOverlayControlsUi()
                    scheduleNextGesture(currentGen, restMs)
                }

                override fun onCancelled(gestureDescription: GestureDescription?) {
                    if (!isRunning || currentGen != generation) return
                    scheduleNextGesture(currentGen, restMs.coerceAtLeast(100L))
                }
            },
            mainHandler,
        )

        if (!dispatched && isRunning && currentGen == generation) {
            scheduleNextGesture(currentGen, 250L)
        }
    }

    private fun randomRange(minVal: Long, maxVal: Long): Long {
        if (maxVal <= minVal) return minVal
        return Random.nextLong(minVal, maxVal + 1L)
    }

    private fun updateOverlayControlsUi() {
        tvCount?.text = cycleCount.toString()
        btnToggle?.apply {
            if (isRunning) {
                text = "⏸ Dừng"
                backgroundTintList = ColorStateList.valueOf(Color.parseColor("#EF4444"))
            } else {
                text = "▶ Bắt đầu"
                backgroundTintList = ColorStateList.valueOf(Color.parseColor("#10B981"))
            }
        }
    }

    private fun dpToPx(dp: Int): Int {
        return (dp * resources.displayMetrics.density).toInt()
    }
}

