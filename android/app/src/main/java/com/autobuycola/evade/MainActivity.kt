package com.autobuycola.evade

import android.content.ComponentName
import android.content.Intent
import android.graphics.Color
import android.os.Bundle
import android.provider.Settings
import android.text.TextUtils
import android.widget.Button
import android.widget.EditText
import android.widget.RadioButton
import android.widget.RadioGroup
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import kotlin.math.roundToLong

class MainActivity : AppCompatActivity() {

    private lateinit var tvServiceStatus: TextView
    private lateinit var rgMode: RadioGroup
    private lateinit var rbHold: RadioButton
    private lateinit var rbClick: RadioButton
    private lateinit var etHoldMin: EditText
    private lateinit var etHoldMax: EditText
    private lateinit var etRestMin: EditText
    private lateinit var etRestMax: EditText
    private lateinit var etClickHold: EditText
    private lateinit var etClickRestMin: EditText
    private lateinit var etClickRestMax: EditText

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        tvServiceStatus = findViewById(R.id.tvServiceStatus)
        rgMode = findViewById(R.id.rgMode)
        rbHold = findViewById(R.id.rbHold)
        rbClick = findViewById(R.id.rbClick)
        etHoldMin = findViewById(R.id.etHoldMin)
        etHoldMax = findViewById(R.id.etHoldMax)
        etRestMin = findViewById(R.id.etRestMin)
        etRestMax = findViewById(R.id.etRestMax)
        etClickHold = findViewById(R.id.etClickHold)
        etClickRestMin = findViewById(R.id.etClickRestMin)
        etClickRestMax = findViewById(R.id.etClickRestMax)

        loadSettingsIntoViews()

        findViewById<Button>(R.id.btnOpenAccessibility).setOnClickListener {
            startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
        }

        findViewById<Button>(R.id.btnSaveConfig).setOnClickListener {
            saveSettingsFromViews()
        }

        findViewById<Button>(R.id.btnShowOverlay).setOnClickListener {
            val service = AutoHoldAccessibilityService.instance
            if (service == null) {
                Toast.makeText(
                    this,
                    "Hãy bật 'Auto Buy Cola (Evade)' trong Trợ năng trước.",
                    Toast.LENGTH_LONG,
                ).show()
                startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
            } else {
                if (saveSettingsFromViews(showToast = false)) {
                    service.showOverlay()
                    Toast.makeText(
                        this,
                        "Đã bật bảng nổi! Hãy mở Roblox Evade và kéo tâm ngắm vào nút Cola.",
                        Toast.LENGTH_SHORT,
                    ).show()
                }
            }
        }

        findViewById<Button>(R.id.btnHideOverlay).setOnClickListener {
            AutoHoldAccessibilityService.instance?.hideOverlay()
        }
    }

    override fun onResume() {
        super.onResume()
        updateServiceStatus()
    }

    private fun loadSettingsIntoViews() {
        val s = AutoBuyPrefs.load(this)
        if (s.mode == AutoBuySettings.MODE_CLICK) {
            rbClick.isChecked = true
        } else {
            rbHold.isChecked = true
        }
        etHoldMin.setText(formatSeconds(s.holdMinMs))
        etHoldMax.setText(formatSeconds(s.holdMaxMs))
        etRestMin.setText(formatSeconds(s.restMinMs))
        etRestMax.setText(formatSeconds(s.restMaxMs))
        etClickHold.setText(formatSeconds(s.clickHoldMs))
        etClickRestMin.setText(formatSeconds(s.clickRestMinMs))
        etClickRestMax.setText(formatSeconds(s.clickRestMaxMs))
    }

    private fun saveSettingsFromViews(showToast: Boolean = true): Boolean {
        return try {
            val holdMinMs = parseSecondsToMs(etHoldMin, "Giữ tối thiểu")
            val holdMaxMs = parseSecondsToMs(etHoldMax, "Giữ tối đa")
            val restMinMs = parseSecondsToMs(etRestMin, "Nghỉ tối thiểu")
            val restMaxMs = parseSecondsToMs(etRestMax, "Nghỉ tối đa")
            val clickHoldMs = parseSecondsToMs(etClickHold, "Nhấn click")
            val clickRestMinMs = parseSecondsToMs(etClickRestMin, "Nghỉ click tối thiểu")
            val clickRestMaxMs = parseSecondsToMs(etClickRestMax, "Nghỉ click tối đa")

            if (holdMinMs > holdMaxMs) {
                throw IllegalArgumentException("Thời gian giữ tối thiểu phải <= tối đa")
            }
            if (restMinMs > restMaxMs) {
                throw IllegalArgumentException("Thời gian nghỉ tối thiểu phải <= tối đa")
            }
            if (clickRestMinMs > clickRestMaxMs) {
                throw IllegalArgumentException("Thời gian nghỉ click tối thiểu phải <= tối đa")
            }

            val mode = if (rgMode.checkedRadioButtonId == R.id.rbClick) {
                AutoBuySettings.MODE_CLICK
            } else {
                AutoBuySettings.MODE_HOLD
            }

            AutoBuyPrefs.save(
                this,
                AutoBuySettings(
                    mode = mode,
                    holdMinMs = holdMinMs,
                    holdMaxMs = holdMaxMs,
                    restMinMs = restMinMs,
                    restMaxMs = restMaxMs,
                    clickHoldMs = clickHoldMs,
                    clickRestMinMs = clickRestMinMs,
                    clickRestMaxMs = clickRestMaxMs,
                ),
            )
            if (showToast) {
                Toast.makeText(this, "Đã lưu cấu hình.", Toast.LENGTH_SHORT).show()
            }
            true
        } catch (e: IllegalArgumentException) {
            Toast.makeText(this, e.message ?: "Giá trị không hợp lệ", Toast.LENGTH_LONG).show()
            false
        }
    }

    private fun parseSecondsToMs(editText: EditText, label: String): Long {
        val raw = editText.text.toString().trim().replace(',', '.')
        val sec = raw.toDoubleOrNull()
            ?: throw IllegalArgumentException("$label phải là số hợp lệ")
        if (sec < 0.0) {
            throw IllegalArgumentException("$label không được âm")
        }
        return (sec * 1000.0).roundToLong()
    }

    private fun formatSeconds(ms: Long): String {
        val sec = ms / 1000.0
        return String.format(java.util.Locale.US, "%.2f", sec).trimEnd('0').trimEnd('.')
    }

    private fun updateServiceStatus() {
        val enabled = isAccessibilityServiceEnabled()
        if (enabled) {
            tvServiceStatus.text = "● Đã bật dịch vụ trợ năng"
            tvServiceStatus.setTextColor(Color.parseColor("#10B981"))
        } else {
            tvServiceStatus.text = "● Chưa bật dịch vụ trợ năng"
            tvServiceStatus.setTextColor(Color.parseColor("#F59E0B"))
        }
    }

    private fun isAccessibilityServiceEnabled(): Boolean {
        val expectedComponent = ComponentName(this, AutoHoldAccessibilityService::class.java)
        val enabledServices = Settings.Secure.getString(
            contentResolver,
            Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES,
        ) ?: return false

        val splitter = TextUtils.SimpleStringSplitter(':')
        splitter.setString(enabledServices)
        while (splitter.hasNext()) {
            val componentName = ComponentName.unflattenFromString(splitter.next())
            if (componentName == expectedComponent) {
                return true
            }
        }
        return false
    }
}

