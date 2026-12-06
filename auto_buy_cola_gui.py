"""Giao diện cửa sổ Windows (Tkinter) cho Auto Buy Cola - Roblox Evade."""

import ctypes
from datetime import datetime
import queue
import struct
import sys
import threading
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Dict, List, Optional, Tuple

from auto_buy_cola import (
    AutoBuyConfig,
    AutoBuyEngine,
    HotkeyTracker,
    INPUT,
    parse_hotkey,
)

# ==============================================================================
# BẢNG MÀU & HẰNG SỐ GIAO DIỆN
# ==============================================================================

BG_MAIN = "#0F172A"
BG_CARD = "#1E293B"
BG_INPUT = "#0B1220"
BG_BORDER = "#334155"
BG_BUTTON_SEC = "#334155"
BG_BUTTON_SEC_HOVER = "#475569"

TEXT_MAIN = "#F8FAFC"
TEXT_MUTED = "#94A3B8"
TEXT_DISABLED = "#64748B"

ACCENT_GREEN = "#10B981"
ACCENT_GREEN_HOVER = "#059669"
ACCENT_AMBER = "#F59E0B"
ACCENT_AMBER_HOVER = "#D97706"
ACCENT_RED = "#EF4444"
ACCENT_RED_HOVER = "#DC2626"
ACCENT_BLUE = "#3B82F6"
ACCENT_BLUE_HOVER = "#2563EB"

FONT_FAMILY = "Segoe UI"
MAX_LOG_LINES = 200
POLL_INTERVAL_MS = 40
BUTTON_START_COUNTDOWN_SEC = 2


def _enable_dpi_awareness() -> None:
    """Bật DPI awareness trên Windows để chữ sắc nét trên màn hình scale cao."""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def _timestamp() -> str:
    return datetime.now().strftime("%H:%M:%S")


class AutoBuyApp:
    """Ứng dụng cửa sổ điều khiển Auto Buy Cola cho Roblox Evade."""

    def __init__(
        self,
        root: tk.Tk,
        keyboard_module: Optional[Any] = None,
    ) -> None:
        self.root = root
        self.keyboard = keyboard_module
        self.ui_queue: "queue.Queue[Tuple[str, Any]]" = queue.Queue()

        self._editing_input = threading.Event()
        self._listener: Optional[Any] = None
        self._toggle_tracker: Optional[HotkeyTracker] = None
        self._exit_tracker: Optional[HotkeyTracker] = None

        self._countdown_after_id: Optional[str] = None
        self._countdown_remaining = 0
        self._closing = False
        self._poll_after_id: Optional[str] = None

        self.config = AutoBuyConfig.from_defaults()
        self.engine = AutoBuyEngine(config=self.config, on_event=self._on_engine_event)

        self._configure_window()
        self._configure_styles()
        self._init_variables()
        self._build_ui()
        self._sync_mode_fields()

        self.engine.start_worker()
        self._restart_hotkey_listener(self.config.toggle_key, self.config.exit_key)

        self.root.protocol("WM_DELETE_WINDOW", self._shutdown_and_close)
        self._append_log(
            f"Sẵn sàng. Đưa chuột lên nút mua Cola rồi nhấn {self.config.toggle_key.upper()} "
            "hoặc bấm Bắt đầu."
        )
        self._refresh_status_ui()
        self._schedule_poll()

    # --------------------------------------------------------------------------
    # THIẾT LẬP CỬA SỔ & STYLE
    # --------------------------------------------------------------------------

    def _configure_window(self) -> None:
        self.root.title("Auto Buy Cola — Roblox Evade")
        self.root.configure(bg=BG_MAIN)
        self.root.resizable(False, False)
        self.root.attributes("-topmost", True)

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure("TCombobox", fieldbackground=BG_INPUT, background=BG_CARD, foreground=TEXT_MAIN)
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", BG_INPUT), ("!disabled", BG_INPUT)],
            foreground=[("!disabled", TEXT_MAIN)],
            selectbackground=[("!disabled", ACCENT_BLUE)],
            selectforeground=[("!disabled", TEXT_MAIN)],
        )

    def _init_variables(self) -> None:
        self.mode_var = tk.StringVar(value=self.config.mode)
        self.hold_min_var = tk.StringVar(value=f"{self.config.hold_min_sec:g}")
        self.hold_max_var = tk.StringVar(value=f"{self.config.hold_max_sec:g}")
        self.rest_min_var = tk.StringVar(value=f"{self.config.rest_min_sec:g}")
        self.rest_max_var = tk.StringVar(value=f"{self.config.rest_max_sec:g}")

        self.click_hold_var = tk.StringVar(value=f"{self.config.click_hold_sec:g}")
        self.click_rest_min_var = tk.StringVar(value=f"{self.config.click_rest_min_sec:g}")
        self.click_rest_max_var = tk.StringVar(value=f"{self.config.click_rest_max_sec:g}")

        self.toggle_key_var = tk.StringVar(value=self.config.toggle_key)
        self.exit_key_var = tk.StringVar(value=self.config.exit_key)
        self.always_on_top_var = tk.BooleanVar(value=True)

    # --------------------------------------------------------------------------
    # XÂY DỰNG GIAO DIỆN
    # --------------------------------------------------------------------------

    def _build_ui(self) -> None:
        container = tk.Frame(self.root, bg=BG_MAIN, padx=14, pady=12)
        container.pack(fill="both", expand=True)

        self._build_status_card(container)
        self._build_config_card(container)
        self._build_controls_row(container)
        self._build_log_card(container)

    def _make_card(self, parent: tk.Widget, title: Optional[str] = None) -> tk.Frame:
        outer = tk.Frame(
            parent,
            bg=BG_CARD,
            highlightbackground=BG_BORDER,
            highlightthickness=1,
            padx=12,
            pady=10,
        )
        outer.pack(fill="x", pady=(0, 10))
        if title:
            tk.Label(
                outer,
                text=title,
                bg=BG_CARD,
                fg=TEXT_MUTED,
                font=(FONT_FAMILY, 9, "bold"),
                anchor="w",
            ).pack(fill="x", pady=(0, 6))
        return outer

    def _build_status_card(self, parent: tk.Widget) -> None:
        card = self._make_card(parent)

        top_row = tk.Frame(card, bg=BG_CARD)
        top_row.pack(fill="x")

        self.status_label = tk.Label(
            top_row,
            text="● ĐÃ TẠM DỪNG",
            bg=BG_CARD,
            fg=ACCENT_AMBER,
            font=(FONT_FAMILY, 13, "bold"),
            anchor="w",
        )
        self.status_label.pack(side="left")

        self.phase_label = tk.Label(
            top_row,
            text="Chuột: Chờ",
            bg=BG_CARD,
            fg=TEXT_MUTED,
            font=(FONT_FAMILY, 9),
            anchor="e",
        )
        self.phase_label.pack(side="right")

        bottom_row = tk.Frame(card, bg=BG_CARD)
        bottom_row.pack(fill="x", pady=(6, 0))

        self.count_label = tk.Label(
            bottom_row,
            text="Số lần đã thực hiện: 0",
            bg=BG_CARD,
            fg=TEXT_MAIN,
            font=(FONT_FAMILY, 10),
            anchor="w",
        )
        self.count_label.pack(side="left")

        self.reset_btn = tk.Button(
            bottom_row,
            text="Đặt lại",
            command=self._on_reset_count,
            bg=BG_BUTTON_SEC,
            fg=TEXT_MAIN,
            activebackground=BG_BUTTON_SEC_HOVER,
            activeforeground=TEXT_MAIN,
            relief="flat",
            bd=0,
            padx=10,
            pady=2,
            font=(FONT_FAMILY, 9),
            cursor="hand2",
        )
        self.reset_btn.pack(side="right")

    def _build_config_card(self, parent: tk.Widget) -> None:
        card = self._make_card(parent, "CẤU HÌNH THAO TÁC")

        # Chế độ
        mode_row = tk.Frame(card, bg=BG_CARD)
        mode_row.pack(fill="x", pady=(0, 8))

        tk.Label(
            mode_row,
            text="Chế độ:",
            bg=BG_CARD,
            fg=TEXT_MAIN,
            font=(FONT_FAMILY, 9, "bold"),
            width=11,
            anchor="w",
        ).pack(side="left")

        for label, value in (("Giữ chuột (Hold)", "hold"), ("Click nhanh (Click)", "click")):
            rb = tk.Radiobutton(
                mode_row,
                text=label,
                variable=self.mode_var,
                value=value,
                command=self._sync_mode_fields,
                bg=BG_CARD,
                fg=TEXT_MAIN,
                selectcolor=BG_INPUT,
                activebackground=BG_CARD,
                activeforeground=TEXT_MAIN,
                font=(FONT_FAMILY, 9),
                cursor="hand2",
            )
            rb.pack(side="left", padx=(0, 12))

        self._input_widgets: List[tk.Widget] = []
        self._hold_entries: List[tk.Entry] = []
        self._click_entries: List[tk.Entry] = []

        # Hold timings
        hold_frame = tk.Frame(card, bg=BG_CARD)
        hold_frame.pack(fill="x", pady=2)
        self._hold_entries.extend(
            self._add_range_row(hold_frame, "Giữ chuột (s):", self.hold_min_var, self.hold_max_var)
        )

        rest_frame = tk.Frame(card, bg=BG_CARD)
        rest_frame.pack(fill="x", pady=2)
        self._hold_entries.extend(
            self._add_range_row(rest_frame, "Nghỉ sau giữ (s):", self.rest_min_var, self.rest_max_var)
        )

        # Click timings
        click_hold_frame = tk.Frame(card, bg=BG_CARD)
        click_hold_frame.pack(fill="x", pady=(6, 2))
        tk.Label(
            click_hold_frame,
            text="Nhấn click (s):",
            bg=BG_CARD,
            fg=TEXT_MAIN,
            font=(FONT_FAMILY, 9),
            width=15,
            anchor="w",
        ).pack(side="left")
        click_hold_entry = self._create_entry(click_hold_frame, self.click_hold_var, width=8)
        click_hold_entry.pack(side="left")
        self._click_entries.append(click_hold_entry)

        click_rest_frame = tk.Frame(card, bg=BG_CARD)
        click_rest_frame.pack(fill="x", pady=2)
        self._click_entries.extend(
            self._add_range_row(
                click_rest_frame,
                "Nghỉ click (s):",
                self.click_rest_min_var,
                self.click_rest_max_var,
            )
        )

        # Hotkeys
        hotkey_frame = tk.Frame(card, bg=BG_CARD)
        hotkey_frame.pack(fill="x", pady=(8, 4))

        tk.Label(
            hotkey_frame,
            text="Phím Bật/Dừng:",
            bg=BG_CARD,
            fg=TEXT_MAIN,
            font=(FONT_FAMILY, 9),
            width=15,
            anchor="w",
        ).pack(side="left")

        self.toggle_combo = ttk.Combobox(
            hotkey_frame,
            textvariable=self.toggle_key_var,
            values=("alt+1", "alt+2", "f6", "f8", "enter"),
            width=9,
            font=(FONT_FAMILY, 9),
        )
        self.toggle_combo.pack(side="left", padx=(0, 12))
        self._register_input_widget(self.toggle_combo)

        tk.Label(
            hotkey_frame,
            text="Phím Thoát:",
            bg=BG_CARD,
            fg=TEXT_MAIN,
            font=(FONT_FAMILY, 9),
            anchor="w",
        ).pack(side="left", padx=(0, 6))

        self.exit_combo = ttk.Combobox(
            hotkey_frame,
            textvariable=self.exit_key_var,
            values=("f12", "esc", "f10", "end"),
            width=9,
            font=(FONT_FAMILY, 9),
        )
        self.exit_combo.pack(side="left")
        self._register_input_widget(self.exit_combo)

        # Bottom config row: Always on Top + Apply button
        footer_row = tk.Frame(card, bg=BG_CARD)
        footer_row.pack(fill="x", pady=(8, 0))

        self.topmost_check = tk.Checkbutton(
            footer_row,
            text="Luôn hiện trên cùng",
            variable=self.always_on_top_var,
            command=self._on_toggle_topmost,
            bg=BG_CARD,
            fg=TEXT_MAIN,
            selectcolor=BG_INPUT,
            activebackground=BG_CARD,
            activeforeground=TEXT_MAIN,
            font=(FONT_FAMILY, 9),
            cursor="hand2",
        )
        self.topmost_check.pack(side="left")

        self.apply_btn = tk.Button(
            footer_row,
            text="Áp dụng cấu hình",
            command=self._on_apply_config,
            bg=ACCENT_BLUE,
            fg=TEXT_MAIN,
            activebackground=ACCENT_BLUE_HOVER,
            activeforeground=TEXT_MAIN,
            relief="flat",
            bd=0,
            padx=12,
            pady=4,
            font=(FONT_FAMILY, 9, "bold"),
            cursor="hand2",
        )
        self.apply_btn.pack(side="right")

        self.feedback_label = tk.Label(
            card,
            text="",
            bg=BG_CARD,
            fg=ACCENT_GREEN,
            font=(FONT_FAMILY, 8),
            anchor="w",
        )
        self.feedback_label.pack(fill="x", pady=(4, 0))

    def _create_entry(self, parent: tk.Widget, variable: tk.StringVar, width: int = 8) -> tk.Entry:
        entry = tk.Entry(
            parent,
            textvariable=variable,
            width=width,
            bg=BG_INPUT,
            fg=TEXT_MAIN,
            insertbackground=TEXT_MAIN,
            disabledbackground="#162032",
            disabledforeground=TEXT_DISABLED,
            relief="flat",
            highlightbackground=BG_BORDER,
            highlightthickness=1,
            font=(FONT_FAMILY, 9),
        )
        self._register_input_widget(entry)
        return entry

    def _add_range_row(
        self,
        parent: tk.Widget,
        label_text: str,
        min_var: tk.StringVar,
        max_var: tk.StringVar,
    ) -> List[tk.Entry]:
        tk.Label(
            parent,
            text=label_text,
            bg=BG_CARD,
            fg=TEXT_MAIN,
            font=(FONT_FAMILY, 9),
            width=15,
            anchor="w",
        ).pack(side="left")

        e_min = self._create_entry(parent, min_var, width=8)
        e_min.pack(side="left")

        tk.Label(
            parent,
            text="đến",
            bg=BG_CARD,
            fg=TEXT_MUTED,
            font=(FONT_FAMILY, 9),
            padx=8,
        ).pack(side="left")

        e_max = self._create_entry(parent, max_var, width=8)
        e_max.pack(side="left")
        return [e_min, e_max]

    def _register_input_widget(self, widget: tk.Widget) -> None:
        self._input_widgets.append(widget)
        widget.bind("<FocusIn>", lambda _e: self._editing_input.set())
        widget.bind("<FocusOut>", lambda _e: self._editing_input.clear())
        widget.bind("<Return>", self._on_input_return)

    def _on_input_return(self, _event: Any) -> str:
        self._on_apply_config()
        self.root.focus_set()
        self._editing_input.clear()
        return "break"

    def _build_controls_row(self, parent: tk.Widget) -> None:
        row = tk.Frame(parent, bg=BG_MAIN)
        row.pack(fill="x", pady=(0, 10))

        self.toggle_btn = tk.Button(
            row,
            text="▶ Bắt đầu (ALT+1)",
            command=self._on_toggle_button_click,
            bg=ACCENT_GREEN,
            fg=TEXT_MAIN,
            activebackground=ACCENT_GREEN_HOVER,
            activeforeground=TEXT_MAIN,
            relief="flat",
            bd=0,
            pady=9,
            font=(FONT_FAMILY, 10, "bold"),
            cursor="hand2",
        )
        self.toggle_btn.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self.exit_btn = tk.Button(
            row,
            text="Thoát (F12)",
            command=self._shutdown_and_close,
            bg=BG_BUTTON_SEC,
            fg=TEXT_MAIN,
            activebackground=ACCENT_RED_HOVER,
            activeforeground=TEXT_MAIN,
            relief="flat",
            bd=0,
            padx=16,
            pady=9,
            font=(FONT_FAMILY, 10, "bold"),
            cursor="hand2",
        )
        self.exit_btn.pack(side="right")

    def _build_log_card(self, parent: tk.Widget) -> None:
        card = self._make_card(parent, "NHẬT KÝ HOẠT ĐỘNG")

        log_frame = tk.Frame(card, bg=BG_INPUT)
        log_frame.pack(fill="both", expand=True)

        scrollbar = ttk.Scrollbar(log_frame, orient="vertical")
        scrollbar.pack(side="right", fill="y")

        self.log_text = tk.Text(
            log_frame,
            height=6,
            width=54,
            bg=BG_INPUT,
            fg=TEXT_MAIN,
            relief="flat",
            borderwidth=0,
            font=("Consolas", 9),
            wrap="word",
            state="disabled",
            yscrollcommand=scrollbar.set,
        )
        self.log_text.pack(side="left", fill="both", expand=True, padx=6, pady=4)
        scrollbar.config(command=self.log_text.yview)

    # --------------------------------------------------------------------------
    # CẤU HÌNH & PHÍM TẮT TOÀN CỤC
    # --------------------------------------------------------------------------

    def _sync_mode_fields(self) -> None:
        is_hold = self.mode_var.get() == "hold"
        hold_state = "normal" if is_hold else "disabled"
        click_state = "disabled" if is_hold else "normal"

        for entry in self._hold_entries:
            entry.configure(state=hold_state)
        for entry in self._click_entries:
            entry.configure(state=click_state)

    def _parse_float(self, raw: str, field_label: str) -> float:
        text = raw.strip().replace(",", ".")
        try:
            return float(text)
        except ValueError as exc:
            raise ValueError(f"{field_label} phải là số hợp lệ (nhận được: {raw!r})") from exc

    def _build_config_from_inputs(self) -> AutoBuyConfig:
        cfg = AutoBuyConfig(
            mode=self.mode_var.get().strip().lower(),
            hold_min_sec=self._parse_float(self.hold_min_var.get(), "Giữ tối thiểu"),
            hold_max_sec=self._parse_float(self.hold_max_var.get(), "Giữ tối đa"),
            rest_min_sec=self._parse_float(self.rest_min_var.get(), "Nghỉ sau giữ tối thiểu"),
            rest_max_sec=self._parse_float(self.rest_max_var.get(), "Nghỉ sau giữ tối đa"),
            click_hold_sec=self._parse_float(self.click_hold_var.get(), "Nhấn click"),
            click_rest_min_sec=self._parse_float(
                self.click_rest_min_var.get(), "Nghỉ click tối thiểu"
            ),
            click_rest_max_sec=self._parse_float(
                self.click_rest_max_var.get(), "Nghỉ click tối đa"
            ),
            toggle_key=self.toggle_key_var.get().strip().lower(),
            exit_key=self.exit_key_var.get().strip().lower(),
        )
        cfg.validate()
        if self.keyboard is not None:
            parse_hotkey(cfg.toggle_key, self.keyboard.Key, self.keyboard.KeyCode)
            parse_hotkey(cfg.exit_key, self.keyboard.Key, self.keyboard.KeyCode)
        return cfg

    def _set_feedback(self, message: str, is_error: bool = False) -> None:
        self.feedback_label.configure(
            text=message,
            fg=ACCENT_RED if is_error else ACCENT_GREEN,
        )

    def apply_config(self) -> bool:
        """Đọc, kiểm tra và áp dụng cấu hình từ giao diện vào engine."""
        try:
            new_cfg = self._build_config_from_inputs()
        except ValueError as exc:
            self._set_feedback(f"Lỗi: {exc}", is_error=True)
            self._append_log(f"[Lỗi cấu hình] {exc}")
            return False

        hotkeys_changed = (
            new_cfg.toggle_key != self.config.toggle_key
            or new_cfg.exit_key != self.config.exit_key
        )
        self.engine.update_config(new_cfg)
        self.config = new_cfg

        if hotkeys_changed:
            self._restart_hotkey_listener(new_cfg.toggle_key, new_cfg.exit_key)

        self._set_feedback("Đã áp dụng cấu hình.", is_error=False)
        self._append_log(
            f"Đã cập nhật cấu hình ({new_cfg.mode.upper()}, "
            f"Toggle={new_cfg.toggle_key.upper()}, Exit={new_cfg.exit_key.upper()})."
        )
        self._refresh_status_ui()
        return True

    def _on_apply_config(self) -> None:
        self.apply_config()

    def _on_toggle_topmost(self) -> None:
        self.root.attributes("-topmost", bool(self.always_on_top_var.get()))

    def _on_reset_count(self) -> None:
        self.engine.reset_count()
        self._append_log("Đã đặt lại bộ đếm về 0.")

    def _stop_hotkey_listener(self) -> None:
        listener = self._listener
        self._listener = None
        if listener is not None:
            try:
                listener.stop()
            except Exception:
                pass

    def _restart_hotkey_listener(self, toggle_key: str, exit_key: str) -> None:
        self._stop_hotkey_listener()
        if self.keyboard is None:
            return

        toggle_spec = parse_hotkey(
            toggle_key, self.keyboard.Key, self.keyboard.KeyCode
        )
        exit_spec = parse_hotkey(
            exit_key, self.keyboard.Key, self.keyboard.KeyCode
        )
        toggle_tracker = HotkeyTracker(toggle_spec, self.keyboard.Key)
        exit_tracker = HotkeyTracker(exit_spec, self.keyboard.Key)
        self._toggle_tracker = toggle_tracker
        self._exit_tracker = exit_tracker

        def on_press(key: Any) -> Optional[bool]:
            if exit_tracker.handle_press(key):
                self.ui_queue.put(("hotkey_exit", None))
                return False

            if toggle_tracker.handle_press(key):
                if not self._editing_input.is_set():
                    self.ui_queue.put(("hotkey_toggle", None))
            return None

        def on_release(key: Any) -> None:
            exit_tracker.handle_release(key)
            toggle_tracker.handle_release(key)

        listener = self.keyboard.Listener(on_press=on_press, on_release=on_release)
        listener.daemon = True
        listener.start()
        self._listener = listener

    # --------------------------------------------------------------------------
    # ĐIỀU KHIỂN BẮT ĐẦU / TẠM DỪNG / ĐẾM NGƯỢC
    # --------------------------------------------------------------------------

    def _cancel_countdown(self) -> None:
        if self._countdown_after_id is not None:
            try:
                self.root.after_cancel(self._countdown_after_id)
            except tk.TclError:
                pass
            self._countdown_after_id = None
        self._countdown_remaining = 0

    def _on_toggle_button_click(self) -> None:
        self.root.focus_set()
        self._editing_input.clear()

        if self._countdown_after_id is not None:
            self._cancel_countdown()
            self._append_log("Đã hủy đếm ngược.")
            self._refresh_status_ui()
            return

        snapshot = self.engine.get_snapshot()
        if snapshot["running"]:
            self.engine.stop()
            return

        if not self.apply_config():
            return

        self._countdown_remaining = BUTTON_START_COUNTDOWN_SEC
        self._append_log(
            f"Chuẩn bị chạy sau {BUTTON_START_COUNTDOWN_SEC}s — hãy đưa chuột lên nút Cola trong game!"
        )
        self._tick_countdown()

    def _tick_countdown(self) -> None:
        if self._closing:
            return
        if self._countdown_remaining <= 0:
            self._countdown_after_id = None
            self.engine.start()
            self._refresh_status_ui()
            return

        self._countdown_after_id = self.root.after(1000, self._decrement_and_tick)
        self._refresh_status_ui()

    def _decrement_and_tick(self) -> None:
        self._countdown_remaining -= 1
        self._tick_countdown()

    def _handle_global_toggle(self) -> None:
        if self._countdown_after_id is not None:
            self._cancel_countdown()
            self.engine.start()
            return
        self.engine.toggle()

    # --------------------------------------------------------------------------
    # CẦU NỐI SỰ KIỆN ĐA LUỒNG & CẬP NHẬT UI
    # --------------------------------------------------------------------------

    def _on_engine_event(self, event_type: str, payload: Dict[str, Any]) -> None:
        self.ui_queue.put(("engine", (event_type, payload)))

    def _schedule_poll(self) -> None:
        if not self._closing:
            self._poll_after_id = self.root.after(POLL_INTERVAL_MS, self._poll_queue)

    def _poll_queue(self) -> None:
        self.process_pending_events()
        self._schedule_poll()

    def process_pending_events(self) -> None:
        """Xử lý toàn bộ sự kiện đang chờ trong hàng đợi trên luồng chính."""
        while True:
            try:
                kind, data = self.ui_queue.get_nowait()
            except queue.Empty:
                break

            if self._closing:
                continue

            if kind == "hotkey_toggle":
                self._handle_global_toggle()
            elif kind == "hotkey_exit":
                self._shutdown_and_close()
                return
            elif kind == "engine":
                event_type, payload = data
                self._handle_engine_ui_event(event_type, payload)

    def _handle_engine_ui_event(self, event_type: str, payload: Dict[str, Any]) -> None:
        if event_type == "warning":
            self._append_log(f"[Cảnh báo] {payload['message']}")
        elif event_type == "running_changed":
            if payload["running"]:
                self._append_log(">>> Đang chạy...")
            else:
                self._append_log(
                    f">>> Đã tạm dừng (Tổng số lần: {payload['cycle_count']})"
                )
        self._refresh_status_ui()

    def _refresh_status_ui(self) -> None:
        if self._closing:
            return

        snapshot = self.engine.get_snapshot()
        running = snapshot["running"]
        phase = snapshot["phase"]
        count = snapshot["cycle_count"]
        toggle_name = self.config.toggle_key.upper()
        exit_name = self.config.exit_key.upper()

        self.count_label.configure(text=f"Số lần đã thực hiện: {count}")

        phase_map = {
            "idle": "Chuột: Chờ",
            "holding": "Chuột: Đang giữ chuột trái",
            "resting": "Chuột: Đang nghỉ",
        }
        self.phase_label.configure(text=phase_map.get(phase, f"Chuột: {phase}"))

        if self._countdown_after_id is not None:
            secs = max(1, self._countdown_remaining)
            self.status_label.configure(
                text=f"● ĐẾM NGƯỢC: {secs}s...",
                fg=ACCENT_AMBER,
            )
            self.toggle_btn.configure(
                text=f"✖ Hủy đếm ngược ({secs}s)",
                bg=ACCENT_AMBER,
                activebackground=ACCENT_AMBER_HOVER,
            )
        elif running:
            self.status_label.configure(text="● ĐANG CHẠY...", fg=ACCENT_GREEN)
            self.toggle_btn.configure(
                text=f"⏸ Tạm dừng ({toggle_name})",
                bg=ACCENT_RED,
                activebackground=ACCENT_RED_HOVER,
            )
        else:
            self.status_label.configure(text="● ĐÃ TẠM DỪNG", fg=ACCENT_AMBER)
            self.toggle_btn.configure(
                text=f"▶ Bắt đầu ({toggle_name})",
                bg=ACCENT_GREEN,
                activebackground=ACCENT_GREEN_HOVER,
            )

        self.exit_btn.configure(text=f"Thoát ({exit_name})")

    def _append_log(self, message: str) -> None:
        line = f"[{_timestamp()}] {message}\n"
        self.log_text.configure(state="normal")
        self.log_text.insert("end", line)
        line_count = int(self.log_text.index("end-1c").split(".")[0])
        if line_count > MAX_LOG_LINES:
            excess = line_count - MAX_LOG_LINES
            self.log_text.delete("1.0", f"{excess + 1}.0")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _shutdown_and_close(self) -> None:
        if self._closing:
            return
        self._closing = True
        self._cancel_countdown()
        if self._poll_after_id is not None:
            try:
                self.root.after_cancel(self._poll_after_id)
            except tk.TclError:
                pass
            self._poll_after_id = None
        self._stop_hotkey_listener()
        self.engine.shutdown()
        try:
            self.root.destroy()
        except tk.TclError:
            pass


def _run_self_test() -> int:
    """Kiểm tra nhanh khả năng chạy của gói đóng gói mà không mở cửa sổ hoặc click chuột."""
    from pynput import keyboard  # noqa: F401

    cfg = AutoBuyConfig.from_defaults()
    cfg.validate()

    ptr_bits = struct.calcsize("P") * 8
    expected_size = 40 if ptr_bits == 64 else 28
    actual_size = ctypes.sizeof(INPUT)
    if actual_size != expected_size:
        raise RuntimeError(f"INPUT struct size mismatch: {actual_size} != {expected_size}")

    temp_root = tk.Tk()
    temp_root.withdraw()
    temp_root.destroy()
    return 0


def main() -> int:
    _enable_dpi_awareness()

    if "--self-test" in sys.argv:
        return _run_self_test()

    try:
        from pynput import keyboard
    except ImportError:
        err_msg = (
            "Thiếu thư viện 'pynput'.\n\n"
            "Hãy mở terminal tại thư mục dự án và chạy:\n"
            "    py -m pip install -r requirements.txt"
        )
        if sys.stderr is not None:
            print(err_msg, file=sys.stderr)
        try:
            temp_root = tk.Tk()
            temp_root.withdraw()
            messagebox.showerror("Thiếu thư viện pynput", err_msg)
            temp_root.destroy()
        except Exception:
            pass
        return 1

    root = tk.Tk()
    AutoBuyApp(root, keyboard_module=keyboard)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
