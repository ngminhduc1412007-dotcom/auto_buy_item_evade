package com.autobuycola.evade

import android.content.Context

data class AutoBuySettings(
    val mode: String = MODE_HOLD,
    val holdMinMs: Long = 1600L,
    val holdMaxMs: Long = 1900L,
    val restMinMs: Long = 200L,
    val restMaxMs: Long = 300L,
    val clickHoldMs: Long = 40L,
    val clickRestMinMs: Long = 100L,
    val clickRestMaxMs: Long = 150L,
) {
    companion object {
        const val MODE_HOLD = "hold"
        const val MODE_CLICK = "click"
    }
}

object AutoBuyPrefs {
    private const val PREFS_NAME = "auto_buy_cola_prefs"

    private const val KEY_MODE = "mode"
    private const val KEY_HOLD_MIN_MS = "hold_min_ms"
    private const val KEY_HOLD_MAX_MS = "hold_max_ms"
    private const val KEY_REST_MIN_MS = "rest_min_ms"
    private const val KEY_REST_MAX_MS = "rest_max_ms"
    private const val KEY_CLICK_HOLD_MS = "click_hold_ms"
    private const val KEY_CLICK_REST_MIN_MS = "click_rest_min_ms"
    private const val KEY_CLICK_REST_MAX_MS = "click_rest_max_ms"
    private const val KEY_TARGET_X = "target_x"
    private const val KEY_TARGET_Y = "target_y"

    fun load(context: Context): AutoBuySettings {
        val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        return AutoBuySettings(
            mode = prefs.getString(KEY_MODE, AutoBuySettings.MODE_HOLD) ?: AutoBuySettings.MODE_HOLD,
            holdMinMs = prefs.getLong(KEY_HOLD_MIN_MS, 1600L),
            holdMaxMs = prefs.getLong(KEY_HOLD_MAX_MS, 1900L),
            restMinMs = prefs.getLong(KEY_REST_MIN_MS, 200L),
            restMaxMs = prefs.getLong(KEY_REST_MAX_MS, 300L),
            clickHoldMs = prefs.getLong(KEY_CLICK_HOLD_MS, 40L),
            clickRestMinMs = prefs.getLong(KEY_CLICK_REST_MIN_MS, 100L),
            clickRestMaxMs = prefs.getLong(KEY_CLICK_REST_MAX_MS, 150L),
        )
    }

    fun save(context: Context, settings: AutoBuySettings) {
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .edit()
            .putString(KEY_MODE, settings.mode)
            .putLong(KEY_HOLD_MIN_MS, settings.holdMinMs)
            .putLong(KEY_HOLD_MAX_MS, settings.holdMaxMs)
            .putLong(KEY_REST_MIN_MS, settings.restMinMs)
            .putLong(KEY_REST_MAX_MS, settings.restMaxMs)
            .putLong(KEY_CLICK_HOLD_MS, settings.clickHoldMs)
            .putLong(KEY_CLICK_REST_MIN_MS, settings.clickRestMinMs)
            .putLong(KEY_CLICK_REST_MAX_MS, settings.clickRestMaxMs)
            .apply()
    }

    fun loadTargetPosition(context: Context, defaultX: Int, defaultY: Int): Pair<Int, Int> {
        val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        val x = prefs.getInt(KEY_TARGET_X, defaultX)
        val y = prefs.getInt(KEY_TARGET_Y, defaultY)
        return Pair(x, y)
    }

    fun saveTargetPosition(context: Context, x: Int, y: Int) {
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .edit()
            .putInt(KEY_TARGET_X, x)
            .putInt(KEY_TARGET_Y, y)
            .apply()
    }
}

