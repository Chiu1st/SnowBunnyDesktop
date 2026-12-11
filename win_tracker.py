"""Real-time Win32 visible window top-edge tracker & Taskbar geometry detector.

Finds exact visible top ledges of open user windows (using DWMWA_EXTENDED_FRAME_BOUNDS & DWMWA_CLOAKED
so invisible UWP ghosts and window drop-shadow margins are accurately excluded!) so snowdrifts,
twinkling Christmas string lights, and ugly-cute bunnies sit millimeter-accurate on window tops.
"""
import ctypes
from ctypes import wintypes
from dataclasses import dataclass

user32 = ctypes.windll.user32
dwmapi = ctypes.windll.dwmapi

GWL_STYLE = -16
GWL_EXSTYLE = -20
WS_VISIBLE = 0x10000000
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000
DWMWA_EXTENDED_FRAME_BOUNDS = 9
DWMWA_CLOAKED = 14


class RECT(ctypes.Structure):
    _fields_ = [
        ("left", ctypes.c_long),
        ("top", ctypes.c_long),
        ("right", ctypes.c_long),
        ("bottom", ctypes.c_long),
    ]


@dataclass
class WindowLedge:
    hwnd: int
    title: str
    left: int
    top: int
    right: int
    bottom: int
    is_foreground: bool = False

    @property
    def width(self) -> int:
        return self.right - self.left

    @property
    def height(self) -> int:
        return self.bottom - self.top


_IGNORE_CLASSES = {
    "Progman",
    "WorkerW",
    "Shell_TrayWnd",
    "Shell_SecondaryTrayWnd",
    "Windows.UI.Core.CoreWindow",
    "ApplicationFrameWindow",  # skip only if cloaked; checked via DWMWA_CLOAKED
    "ForegroundStaging",
    "MultitaskingViewFrame",
    "TaskListThumbnailWnd",
    "NotifyIconOverflowWindow",
}


def get_visible_window_ledges(
    screen_w: int,
    screen_h: int,
    taskbar_y: int,
    exclude_hwnds: set[int] | None = None,
    max_ledges: int = 8,
) -> list[WindowLedge]:
    """Return top-most visible non-occluded open window top edges suitable for snow & bunnies."""
    exclude = exclude_hwnds or set()
    fg_hwnd = int(user32.GetForegroundWindow() or 0)
    raw: list[WindowLedge] = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def _enum_cb(hwnd, _lp):
        ih = int(hwnd)
        if ih in exclude:
            return True
        if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
            return True

        # Skip DWM cloaked UWP/virtual-desktop windows
        cloaked = wintypes.DWORD(0)
        try:
            hr = dwmapi.DwmGetWindowAttribute(hwnd, DWMWA_CLOAKED, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
            if hr == 0 and cloaked.value != 0:
                return True
        except Exception:
            pass

        ex_style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        if ex_style & WS_EX_TOOLWINDOW:
            return True

        cls_buf = ctypes.create_unicode_buffer(128)
        user32.GetClassNameW(hwnd, cls_buf, 128)
        cls_name = cls_buf.value
        if cls_name in ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Windows.UI.Core.CoreWindow"):
            return True

        title_buf = ctypes.create_unicode_buffer(128)
        user32.GetWindowTextW(hwnd, title_buf, 128)
        title = title_buf.value.strip()
        if not title:
            return True

        rect = RECT()
        hr = dwmapi.DwmGetWindowAttribute(hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(rect), ctypes.sizeof(rect))
        if hr != 0:
            user32.GetWindowRect(hwnd, ctypes.byref(rect))

        w = rect.right - rect.left
        h = rect.bottom - rect.top
        # Skip tiny popups or maximized fullscreen windows whose top edge is off-screen (y <= 14)
        if w < 220 or h < 140:
            return True
        if rect.top < 24 or rect.top > taskbar_y - 70:
            return True
        if rect.right < 80 or rect.left > screen_w - 80:
            return True

        # Clamp horizontally to primary screen
        l = max(0, int(rect.left))
        r = min(screen_w, int(rect.right))
        if r - l < 180:
            return True

        raw.append(
            WindowLedge(
                hwnd=ih,
                title=title,
                left=l,
                top=int(rect.top),
                right=r,
                bottom=int(rect.bottom),
                is_foreground=(ih == fg_hwnd),
            )
        )
        return True

    user32.EnumWindows(_enum_cb, 0)

    # Filter out ledges whose top edge is covered by a higher z-order window!
    # EnumWindows visits in front-to-back z-order.
    visible: list[WindowLedge] = []
    occluders: list[WindowLedge] = []
    for cand in raw:
        # Check whether the center-to-sides of cand's top edge is covered by an earlier window
        cx = 0.5 * (cand.left + cand.right)
        covered = False
        for occ in occluders:
            if occ.top <= cand.top + 8 and occ.bottom >= cand.top + 12:
                if occ.left <= cand.left + 30 and occ.right >= cand.right - 30:
                    covered = True
                    break
                if occ.left <= cx <= occ.right and (min(occ.right, cand.right) - max(occ.left, cand.left)) > cand.width * 0.65:
                    covered = True
                    break
        if not covered:
            visible.append(cand)
        occluders.append(cand)
        if len(visible) >= max_ledges:
            break

    return visible
