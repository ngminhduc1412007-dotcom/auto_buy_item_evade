"""Tự động giữ chuột trái mua Cola trong Roblox Evade (Windows).

Sử dụng Windows API SendInput (ctypes) để mô phỏng nhấn/nhả chuột trái ở mức
hệ thống tại đúng vị trí con trỏ hiện tại và pynput để bắt phím toàn cục.
"""

import ctypes
from ctypes import wintypes
from dataclasses import dataclass
from datetime import datetime
import math
import random
import sys
import threading
from typing import Any, Callable, Dict, FrozenSet, Optional, Set

# ==============================================================================
# CẤU HÌNH NHANH (Chỉnh sửa trực tiếp các giá trị bên dưới theo nhu cầu)
# ==============================================================================

# Chế độ hoạt động:
# - "hold"  : Giữ chuột trái rồi nhả theo chu kỳ (mặc định cho mua Cola Evade)
# - "click" : Click nhanh liên tục
MODE = "hold"

# Thời gian giữ chuột trái ở chế độ "hold" (tính bằng giây).
# Mặc định random nhẹ từ 1.6s đến 1.9s. Đặt hai số bằng nhau nếu muốn cố định.
HOLD_MIN_SEC = 1.6
HOLD_MAX_SEC = 1.9

# Thời gian nghỉ sau khi nhả chuột ở chế độ "hold" (giây) để game kịp nhận diện.
REST_MIN_SEC = 0.2
REST_MAX_SEC = 0.3

# Thời gian giữ và nghỉ ở chế độ "click" (giây).
CLICK_HOLD_SEC = 0.03
CLICK_REST_MIN_SEC = 0.08
CLICK_REST_MAX_SEC = 0.12

# Phím Bắt đầu / Tạm dừng (Toggle Start/Stop). Hỗ trợ tổ hợp phím như "alt+1", "ctrl+f6".
TOGGLE_KEY = "alt+1"

# Phím thoát hẳn chương trình.
# Gợi ý: dùng "f12" để tránh đụng phím "esc" mở menu của Roblox (có thể đổi thành "esc").
EXIT_KEY = "f12"

# ==============================================================================
# KHAI BÁO WINDOWS API (SendInput)
# ==============================================================================

ULONG_PTR = ctypes.c_size_t
INPUT_MOUSE = 0
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _INPUTunion(ctypes.Union):
    _fields_ = [
        ("mi", MOUSEINPUT),
        ("ki", KEYBDINPUT),
        ("hi", HARDWAREINPUT),
    ]


class INPUT(ctypes.Structure):
    _anonymous_ = ("_input",)
    _fields_ = [
        ("type", wintypes.DWORD),
        ("_input", _INPUTunion),
    ]


try:
    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _user32.SendInput.argtypes = (
        wintypes.UINT,
        ctypes.POINTER(INPUT),
        ctypes.c_int,
    )
    _user32.SendInput.restype = wintypes.UINT
except AttributeError:
    _user32 = None


def _send_mouse_flag(dw_flags: int) -> bool:
    """Gửi sự kiện chuột trái tại vị trí hiện tại (không di chuyển con trỏ)."""
    if _user32 is None:
        return False

    inp = INPUT(
        type=INPUT_MOUSE,
        mi=MOUSEINPUT(
            dx=0,
            dy=0,
            mouseData=0,
            dwFlags=dw_flags,
            time=0,
            dwExtraInfo=0,
        ),
    )
    sent = _user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))
    return sent == 1


# ==============================================================================
# CẤU HÌNH & XỬ LÝ PHÍM
# ==============================================================================


@dataclass
class AutoBuyConfig:
    """Cấu hình cho vòng lặp tự động giữ/click chuột mua Cola."""

    mode: str = MODE
    hold_min_sec: float = HOLD_MIN_SEC
    hold_max_sec: float = HOLD_MAX_SEC
    rest_min_sec: float = REST_MIN_SEC
    rest_max_sec: float = REST_MAX_SEC
    click_hold_sec: float = CLICK_HOLD_SEC
    click_rest_min_sec: float = CLICK_REST_MIN_SEC
    click_rest_max_sec: float = CLICK_REST_MAX_SEC
    toggle_key: str = TOGGLE_KEY
    exit_key: str = EXIT_KEY

    @classmethod
    def from_defaults(cls) -> "AutoBuyConfig":
        """Tạo cấu hình từ các hằng số ở đầu module."""
        return cls(
            mode=MODE,
            hold_min_sec=HOLD_MIN_SEC,
            hold_max_sec=HOLD_MAX_SEC,
            rest_min_sec=REST_MIN_SEC,
            rest_max_sec=REST_MAX_SEC,
            click_hold_sec=CLICK_HOLD_SEC,
            click_rest_min_sec=CLICK_REST_MIN_SEC,
            click_rest_max_sec=CLICK_REST_MAX_SEC,
            toggle_key=TOGGLE_KEY,
            exit_key=EXIT_KEY,
        )

    def validate(self) -> None:
        """Kiểm tra tính hợp lệ của toàn bộ tham số cấu hình."""
        if self.mode not in ("hold", "click"):
            raise ValueError(f"MODE phải là 'hold' hoặc 'click', hiện tại: {self.mode!r}")

        numeric_checks = [
            ("HOLD_MIN_SEC", self.hold_min_sec),
            ("HOLD_MAX_SEC", self.hold_max_sec),
            ("REST_MIN_SEC", self.rest_min_sec),
            ("REST_MAX_SEC", self.rest_max_sec),
            ("CLICK_HOLD_SEC", self.click_hold_sec),
            ("CLICK_REST_MIN_SEC", self.click_rest_min_sec),
            ("CLICK_REST_MAX_SEC", self.click_rest_max_sec),
        ]
        for name, value in numeric_checks:
            if not math.isfinite(value) or value < 0:
                raise ValueError(f"{name} phải là số hợp lệ >= 0 (hiện tại: {value})")

        if self.hold_min_sec > self.hold_max_sec:
            raise ValueError("Thời gian giữ tối thiểu phải <= thời gian giữ tối đa")
        if self.rest_min_sec > self.rest_max_sec:
            raise ValueError("Thời gian nghỉ tối thiểu phải <= thời gian nghỉ tối đa")
        if self.click_rest_min_sec > self.click_rest_max_sec:
            raise ValueError("Thời gian nghỉ click tối thiểu phải <= tối đa")

        if not self.toggle_key or not self.toggle_key.strip():
            raise ValueError("Phím Bắt đầu/Dừng không được để trống")
        if not self.exit_key or not self.exit_key.strip():
            raise ValueError("Phím Thoát không được để trống")


def validate_config() -> None:
    """Kiểm tra tính hợp lệ của các biến cấu hình đầu file."""
    AutoBuyConfig.from_defaults().validate()


def resolve_key(key_name: str, key_enum: Any, key_code_cls: Any) -> Any:
    """Chuyển tên phím dạng chuỗi sang đối tượng phím của pynput."""
    normalized = key_name.strip().lower()
    aliases = {
        "return": "enter",
        "escape": "esc",
    }
    normalized = aliases.get(normalized, normalized)

    if hasattr(key_enum, normalized):
        return getattr(key_enum, normalized)
    if len(normalized) == 1:
        return key_code_cls.from_char(normalized)
    raise ValueError(f"Không nhận diện được phím cấu hình: {key_name!r}")


def keys_match(pressed: Any, target: Any, key_enum: Any) -> bool:
    """So khớp phím vừa nhấn với phím mục tiêu (gồm cả Enter bàn phím phụ)."""
    if pressed == target:
        return True

    enter_key = getattr(key_enum, "enter", None)
    if target == enter_key and getattr(pressed, "vk", None) == 13:
        return True

    target_char = getattr(target, "char", None)
    pressed_char = getattr(pressed, "char", None)
    if target_char and pressed_char:
        return pressed_char.lower() == target_char.lower()

    return False


_MODIFIER_ALIASES: Dict[str, str] = {
    "alt": "alt",
    "alt_l": "alt",
    "alt_r": "alt",
    "alt_gr": "alt",
    "option": "alt",
    "ctrl": "ctrl",
    "control": "ctrl",
    "ctrl_l": "ctrl",
    "ctrl_r": "ctrl",
    "shift": "shift",
    "shift_l": "shift",
    "shift_r": "shift",
}

_MODIFIER_VK_MAP: Dict[int, str] = {
    18: "alt",
    164: "alt",
    165: "alt",
    17: "ctrl",
    162: "ctrl",
    163: "ctrl",
    16: "shift",
    160: "shift",
    161: "shift",
}


@dataclass(frozen=True)
class HotkeySpec:
    """Biểu diễn một phím tắt đơn hoặc tổ hợp phím (ví dụ: alt+1)."""

    modifiers: FrozenSet[str]
    main_key: Any
    main_char: Optional[str] = None
    raw: str = ""


def get_modifier_name(key: Any, key_enum: Any) -> Optional[str]:
    """Trả về tên chuẩn ('alt', 'ctrl', 'shift') nếu key là phím bổ trợ."""
    for attr_name, mod_name in (
        ("alt", "alt"),
        ("alt_l", "alt"),
        ("alt_r", "alt"),
        ("alt_gr", "alt"),
        ("ctrl", "ctrl"),
        ("ctrl_l", "ctrl"),
        ("ctrl_r", "ctrl"),
        ("shift", "shift"),
        ("shift_l", "shift"),
        ("shift_r", "shift"),
    ):
        enum_val = getattr(key_enum, attr_name, None)
        if enum_val is not None and key == enum_val:
            return mod_name

    vk = getattr(key, "vk", None)
    if isinstance(vk, int):
        return _MODIFIER_VK_MAP.get(vk)
    return None


def parse_hotkey(hotkey_str: str, key_enum: Any, key_code_cls: Any) -> HotkeySpec:
    """Phân tích chuỗi phím tắt như 'alt+1', 'ctrl+f6' hoặc 'f12'."""
    raw = hotkey_str.strip()
    if not raw:
        raise ValueError("Phím tắt không được để trống")

    parts = [part.strip().lower() for part in raw.split("+")]
    if any(not part for part in parts):
        raise ValueError(f"Cú pháp tổ hợp phím không hợp lệ: {hotkey_str!r}")

    mods: Set[str] = set()
    for mod_token in parts[:-1]:
        mod_name = _MODIFIER_ALIASES.get(mod_token)
        if mod_name is None:
            raise ValueError(
                f"Phím bổ trợ không hợp lệ: {mod_token!r} (chỉ hỗ trợ alt, ctrl, shift)"
            )
        mods.add(mod_name)

    main_token = parts[-1]
    if main_token in _MODIFIER_ALIASES:
        raise ValueError(f"Phím chính không thể chỉ là phím bổ trợ: {hotkey_str!r}")

    main_key = resolve_key(main_token, key_enum, key_code_cls)
    main_char = main_token if len(main_token) == 1 else None
    return HotkeySpec(
        modifiers=frozenset(mods),
        main_key=main_key,
        main_char=main_char,
        raw=raw,
    )


def main_key_matches(pressed: Any, spec: HotkeySpec, key_enum: Any) -> bool:
    """So khớp phím chính, gồm cả mã VK khi giữ Alt/Ctrl trên Windows."""
    if keys_match(pressed, spec.main_key, key_enum):
        return True

    if spec.main_char is not None:
        vk = getattr(pressed, "vk", None)
        if isinstance(vk, int):
            ch = spec.main_char.upper()
            if ("0" <= ch <= "9" or "A" <= ch <= "Z") and vk == ord(ch):
                return True
            if "0" <= ch <= "9" and vk == (96 + int(ch)):
                return True

    return False


class HotkeyTracker:
    """Theo dõi trạng thái tổ hợp phím toàn cục kèm chống lặp phím khi giữ."""

    def __init__(self, spec: HotkeySpec, key_enum: Any) -> None:
        self.spec = spec
        self.key_enum = key_enum
        self._active_modifiers: Set[str] = set()
        self._triggered = False
        self._lock = threading.Lock()

    def handle_press(self, key: Any) -> bool:
        """Trả về True đúng 1 lần khi tổ hợp phím được nhấn đủ."""
        with self._lock:
            mod = get_modifier_name(key, self.key_enum)
            if mod is not None:
                self._active_modifiers.add(mod)
                return False

            if not self.spec.modifiers.issubset(self._active_modifiers):
                return False

            if main_key_matches(key, self.spec, self.key_enum):
                if self._triggered:
                    return False
                self._triggered = True
                return True
            return False

    def handle_release(self, key: Any) -> None:
        """Cập nhật trạng thái nhả phím bổ trợ hoặc phím chính."""
        with self._lock:
            mod = get_modifier_name(key, self.key_enum)
            if mod is not None:
                self._active_modifiers.discard(mod)
                if mod in self.spec.modifiers:
                    self._triggered = False
                return

            if main_key_matches(key, self.spec, self.key_enum):
                self._triggered = False


def _timestamp() -> str:
    return datetime.now().strftime("%H:%M:%S")


# ==============================================================================
# ENGINE ĐIỀU KHIỂN CHUỘT (DÙNG CHUNG CHO CLI & GUI)
# ==============================================================================


class AutoBuyEngine:
    """Bộ điều khiển vòng lặp giữ/nhả chuột an toàn đa luồng."""

    def __init__(
        self,
        config: Optional[AutoBuyConfig] = None,
        on_event: Optional[Callable[[str, Dict[str, Any]], None]] = None,
    ) -> None:
        self.config = config if config is not None else AutoBuyConfig.from_defaults()
        self.config.validate()
        self.on_event = on_event

        self.state_lock = threading.Lock()
        self.running_event = threading.Event()
        self.interrupt_event = threading.Event()
        self.exit_event = threading.Event()

        self.mouse_held = False
        self.cycle_count = 0
        self.phase = "idle"
        self._sendinput_warned = False
        self._worker_thread: Optional[threading.Thread] = None

    def _emit(self, event_type: str, payload: Dict[str, Any]) -> None:
        if self.on_event is not None:
            try:
                self.on_event(event_type, payload)
            except Exception:
                pass

    def _send_mouse(self, dw_flags: int) -> bool:
        ok = _send_mouse_flag(dw_flags)
        if not ok and not self._sendinput_warned:
            self._sendinput_warned = True
            self._emit(
                "warning",
                {
                    "message": (
                        "SendInput không gửi được sự kiện chuột. "
                        "Hãy thử chạy bằng quyền Administrator (Run as administrator)."
                    )
                },
            )
        return ok

    def _release_mouse_unlocked(self) -> None:
        """Nhả chuột trái nếu đang giữ. Chỉ gọi khi đã giữ state_lock."""
        if self.mouse_held:
            self._send_mouse(MOUSEEVENTF_LEFTUP)
            self.mouse_held = False

    def _press_mouse_if_running(self) -> bool:
        """Nhấn giữ chuột trái nếu vẫn đang ở trạng thái chạy."""
        emit_warning = False
        with self.state_lock:
            if not self.running_event.is_set() or self.exit_event.is_set():
                return False
            if not self.mouse_held:
                ok = _send_mouse_flag(MOUSEEVENTF_LEFTDOWN)
                if not ok and not self._sendinput_warned:
                    self._sendinput_warned = True
                    emit_warning = True
                self.mouse_held = True
            self.phase = "holding"
            count = self.cycle_count

        if emit_warning:
            self._emit(
                "warning",
                {
                    "message": (
                        "SendInput không gửi được sự kiện chuột. "
                        "Hãy thử chạy bằng quyền Administrator (Run as administrator)."
                    )
                },
            )
        self._emit("phase_changed", {"phase": "holding", "cycle_count": count})
        return True

    def release_mouse(self) -> None:
        """Nhả chuột trái an toàn (thread-safe)."""
        emit_warning = False
        with self.state_lock:
            if self.mouse_held:
                ok = _send_mouse_flag(MOUSEEVENTF_LEFTUP)
                if not ok and not self._sendinput_warned:
                    self._sendinput_warned = True
                    emit_warning = True
                self.mouse_held = False
        if emit_warning:
            self._emit(
                "warning",
                {
                    "message": (
                        "SendInput không gửi được sự kiện chuột. "
                        "Hãy thử chạy bằng quyền Administrator (Run as administrator)."
                    )
                },
            )

    def start_worker(self) -> None:
        """Khởi động luồng nền nếu chưa chạy."""
        with self.state_lock:
            if self._worker_thread is not None and self._worker_thread.is_alive():
                return
            self.exit_event.clear()
            self._worker_thread = threading.Thread(target=self._worker_loop, daemon=True)
            self._worker_thread.start()

    def start(self) -> bool:
        """Bắt đầu vòng lặp tự động."""
        with self.state_lock:
            if self.exit_event.is_set() or self.running_event.is_set():
                return False
            self.interrupt_event.clear()
            self.running_event.set()
            count = self.cycle_count

        self._emit("running_changed", {"running": True, "cycle_count": count})
        return True

    def stop(self) -> bool:
        """Tạm dừng vòng lặp và nhả chuột ngay lập tức."""
        emit_warning = False
        with self.state_lock:
            was_running = self.running_event.is_set()
            self.running_event.clear()
            self.interrupt_event.set()
            if self.mouse_held:
                ok = _send_mouse_flag(MOUSEEVENTF_LEFTUP)
                if not ok and not self._sendinput_warned:
                    self._sendinput_warned = True
                    emit_warning = True
                self.mouse_held = False
            self.phase = "idle"
            count = self.cycle_count

        if emit_warning:
            self._emit(
                "warning",
                {
                    "message": (
                        "SendInput không gửi được sự kiện chuột. "
                        "Hãy thử chạy bằng quyền Administrator (Run as administrator)."
                    )
                },
            )

        if was_running:
            self._emit("phase_changed", {"phase": "idle", "cycle_count": count})
            self._emit("running_changed", {"running": False, "cycle_count": count})
        return was_running

    def toggle(self) -> bool:
        """Đảo trạng thái Bắt đầu / Tạm dừng và trả về trạng thái chạy mới."""
        if self.running_event.is_set():
            self.stop()
            return False
        self.start()
        return True

    def reset_count(self) -> None:
        """Đặt lại bộ đếm số lần đã thực hiện về 0."""
        with self.state_lock:
            self.cycle_count = 0
        self._emit("cycle_completed", {"cycle_count": 0})

    def update_config(self, new_config: AutoBuyConfig) -> None:
        """Kiểm tra và cập nhật cấu hình đang dùng."""
        new_config.validate()
        with self.state_lock:
            self.config = new_config

    def get_snapshot(self) -> Dict[str, Any]:
        """Lấy ảnh chụp trạng thái hiện tại (thread-safe)."""
        with self.state_lock:
            return {
                "running": self.running_event.is_set(),
                "phase": self.phase,
                "cycle_count": self.cycle_count,
                "mouse_held": self.mouse_held,
                "config": self.config,
            }

    def shutdown(self) -> None:
        """Dừng hẳn engine, nhả chuột và chờ luồng nền kết thúc."""
        with self.state_lock:
            self.exit_event.set()
            self.running_event.clear()
            self.interrupt_event.set()
            if self.mouse_held:
                _send_mouse_flag(MOUSEEVENTF_LEFTUP)
                self.mouse_held = False
            self.phase = "idle"
            worker = self._worker_thread

        if worker is not None and worker.is_alive():
            worker.join(timeout=1.0)

    def _worker_loop(self) -> None:
        try:
            while not self.exit_event.is_set():
                if not self.running_event.wait(timeout=0.1):
                    continue

                with self.state_lock:
                    cfg = self.config

                if cfg.mode == "hold":
                    hold_sec = random.uniform(cfg.hold_min_sec, cfg.hold_max_sec)
                    rest_sec = random.uniform(cfg.rest_min_sec, cfg.rest_max_sec)
                else:
                    hold_sec = cfg.click_hold_sec
                    rest_sec = random.uniform(cfg.click_rest_min_sec, cfg.click_rest_max_sec)

                if not self._press_mouse_if_running():
                    continue

                interrupted = self.interrupt_event.wait(timeout=hold_sec)
                self.release_mouse()

                if interrupted or not self.running_event.is_set() or self.exit_event.is_set():
                    with self.state_lock:
                        self.phase = "idle"
                        count = self.cycle_count
                    self._emit("phase_changed", {"phase": "idle", "cycle_count": count})
                    continue

                with self.state_lock:
                    self.cycle_count += 1
                    count = self.cycle_count
                    self.phase = "resting"

                self._emit("cycle_completed", {"cycle_count": count})
                self._emit("phase_changed", {"phase": "resting", "cycle_count": count})

                if rest_sec > 0:
                    self.interrupt_event.wait(timeout=rest_sec)

                if not self.running_event.is_set() or self.exit_event.is_set():
                    with self.state_lock:
                        self.phase = "idle"
                        count = self.cycle_count
                    self._emit("phase_changed", {"phase": "idle", "cycle_count": count})
        finally:
            self.release_mouse()
            with self.state_lock:
                self.phase = "idle"


# ==============================================================================
# GIAO DIỆN CONSOLE & KHỞI CHẠY CLI
# ==============================================================================


def print_banner(cfg: Optional[AutoBuyConfig] = None) -> None:
    """In thông tin cấu hình và hướng dẫn phím điều khiển."""
    active_cfg = cfg if cfg is not None else AutoBuyConfig.from_defaults()
    print("=" * 60)
    print("  AUTO BUY COLA - ROBLOX EVADE (Windows SendInput)")
    print("=" * 60)
    print(f"Chế độ         : {active_cfg.mode.upper()}")
    if active_cfg.mode == "hold":
        print(f"Thời gian giữ  : {active_cfg.hold_min_sec:.2f}s - {active_cfg.hold_max_sec:.2f}s")
        print(f"Thời gian nghỉ : {active_cfg.rest_min_sec:.2f}s - {active_cfg.rest_max_sec:.2f}s")
    else:
        print(f"Thời gian giữ  : {active_cfg.click_hold_sec:.2f}s (click nhanh)")
        print(
            f"Thời gian nghỉ : {active_cfg.click_rest_min_sec:.2f}s - "
            f"{active_cfg.click_rest_max_sec:.2f}s"
        )
    print(f"Bắt đầu / Dừng : Nhấn [{active_cfg.toggle_key.upper()}]")
    print(f"Thoát chương trình: Nhấn [{active_cfg.exit_key.upper()}]")
    print("-" * 60)
    print(f"Hướng dẫn: Đưa chuột lên nút mua Cola trong game rồi nhấn {active_cfg.toggle_key.upper()}.")
    print(f"[{_timestamp()}] Trạng thái: Đã tạm dừng (nhấn {active_cfg.toggle_key.upper()} để bắt đầu)")


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    try:
        from pynput import keyboard
    except ImportError:
        print("Thiếu thư viện 'pynput'. Hãy cài đặt bằng lệnh:")
        print("    py -m pip install pynput")
        print("hoặc:")
        print("    pip install pynput")
        return 1

    try:
        cfg = AutoBuyConfig.from_defaults()
        cfg.validate()
        toggle_spec = parse_hotkey(cfg.toggle_key, keyboard.Key, keyboard.KeyCode)
        exit_spec = parse_hotkey(cfg.exit_key, keyboard.Key, keyboard.KeyCode)
    except ValueError as exc:
        print(f"[Lỗi cấu hình] {exc}")
        return 1

    print_banner(cfg)

    def on_engine_event(event_type: str, payload: Dict[str, Any]) -> None:
        if event_type == "warning":
            print(f"[{_timestamp()}] [Cảnh báo] {payload['message']}")
        elif event_type == "running_changed":
            if payload["running"]:
                print(f"[{_timestamp()}] >>> Đang chạy...")
            else:
                print(
                    f"[{_timestamp()}] >>> Đã tạm dừng "
                    f"(Tổng số lần đã thực hiện: {payload['cycle_count']})"
                )

    engine = AutoBuyEngine(config=cfg, on_event=on_engine_event)
    engine.start_worker()

    toggle_tracker = HotkeyTracker(toggle_spec, keyboard.Key)
    exit_tracker = HotkeyTracker(exit_spec, keyboard.Key)

    def on_press(key: Any) -> Optional[bool]:
        if exit_tracker.handle_press(key):
            snapshot = engine.get_snapshot()
            engine.shutdown()
            print(
                f"[{_timestamp()}] >>> Đang thoát chương trình... "
                f"(Tổng số lần: {snapshot['cycle_count']})"
            )
            return False

        if toggle_tracker.handle_press(key):
            engine.toggle()
        return None

    def on_release(key: Any) -> None:
        exit_tracker.handle_release(key)
        toggle_tracker.handle_release(key)

    try:
        with keyboard.Listener(on_press=on_press, on_release=on_release) as listener:
            listener.join()
    except KeyboardInterrupt:
        engine.shutdown()
        print(f"\n[{_timestamp()}] >>> Đã dừng bằng Ctrl+C.")
    finally:
        engine.shutdown()

    return 0


if __name__ == "__main__":
    sys.exit(main())
