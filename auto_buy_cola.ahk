#Requires AutoHotkey v2.0
#SingleInstance Force
SendMode "Input"

; ==============================================================================
; CẤU HÌNH NHANH (Chỉnh sửa trực tiếp theo nhu cầu, đơn vị: mili-giây)
; ==============================================================================

; Chế độ hoạt động: "hold" (giữ chuột) hoặc "click" (click nhanh)
Mode := "hold"

; Thời gian giữ chuột trái ở chế độ "hold" (1600 - 1900 ms = 1.6 - 1.9 giây)
HoldMinMs := 1600
HoldMaxMs := 1900

; Thời gian nghỉ sau khi nhả chuột ở chế độ "hold" (200 - 300 ms = 0.2 - 0.3 giây)
RestMinMs := 200
RestMaxMs := 300

; Thời gian giữ và nghỉ ở chế độ "click" (mili-giây)
ClickHoldMs := 30
ClickRestMinMs := 80
ClickRestMaxMs := 120

; ==============================================================================
; TRẠNG THÁI & CỬA SỔ HIỂN THỊ NHỎ (KHÔNG CHIẾM FOCUS GAME)
; ==============================================================================

global isRunning := false
global isHolding := false
global phase := "idle"
global cycleCount := 0

statusGui := Gui("+AlwaysOnTop +ToolWindow", "Auto Buy Cola (AHK v2)")
statusGui.SetFont("s10", "Segoe UI")
statusText := statusGui.AddText("w270", "Trạng thái: Đã tạm dừng")
countText := statusGui.AddText("w270", "Số lần đã thực hiện: 0")
hintText := statusGui.AddText("w270", "Alt + 1: Bắt đầu/Dừng | F12: Thoát")
statusGui.Show("NoActivate x20 y20")

OnExit(Cleanup)

; ==============================================================================
; PHÍM ĐIỀU KHIỂN
; ==============================================================================

; Nhấn Alt + 1 để Bắt đầu / Tạm dừng
!1:: {
    global isRunning, phase
    KeyWait "1"

    if (isRunning) {
        StopLoop()
    } else {
        isRunning := true
        phase := "idle"
        UpdateStatusUI()
        StepLoop()
    }
}

; Phím thoát an toàn (có thể đổi "F12::" thành "Esc::" nếu muốn)
F12:: {
    ExitApp()
}

; ==============================================================================
; LOGIC GIỮ / NHẢ CHUỘT TẠI VỊ TRÍ HIỆN TẠI
; ==============================================================================

StepLoop(*) {
    global isRunning, isHolding, phase, cycleCount
    global Mode, HoldMinMs, HoldMaxMs, RestMinMs, RestMaxMs
    global ClickHoldMs, ClickRestMinMs, ClickRestMaxMs

    if (!isRunning) {
        ReleaseMouse()
        SetTimer(StepLoop, 0)
        return
    }

    if (phase = "idle" || phase = "resting") {
        Click "Left Down"
        isHolding := true
        phase := "holding"

        holdMs := (Mode = "hold") ? Random(HoldMinMs, HoldMaxMs) : ClickHoldMs
        SetTimer(StepLoop, -holdMs)
    } else if (phase = "holding") {
        ReleaseMouse()
        cycleCount += 1
        UpdateStatusUI()

        if (!isRunning) {
            return
        }

        phase := "resting"
        restMs := (Mode = "hold") ? Random(RestMinMs, RestMaxMs) : Random(ClickRestMinMs, ClickRestMaxMs)
        SetTimer(StepLoop, -restMs)
    }
}

StopLoop() {
    global isRunning, phase
    isRunning := false
    phase := "idle"
    SetTimer(StepLoop, 0)
    ReleaseMouse()
    UpdateStatusUI()
}

ReleaseMouse() {
    global isHolding
    if (isHolding) {
        Click "Left Up"
        isHolding := false
    }
}

UpdateStatusUI() {
    global isRunning, cycleCount, statusText, countText
    statusText.Text := isRunning ? "Trạng thái: Đang chạy..." : "Trạng thái: Đã tạm dừng"
    countText.Text := "Số lần đã thực hiện: " . cycleCount
}

Cleanup(ExitReason, ExitCode) {
    SetTimer(StepLoop, 0)
    ReleaseMouse()
}

