"""Accept files dropped onto this app's window (Windows only)."""
import ctypes
import os
from ctypes import wintypes

dropped = []  # filled by the window procedure, emptied by the main loop
_keep = []    # keeps the callback alive


def enable():
    user32 = ctypes.WinDLL("user32")
    shell32 = ctypes.WinDLL("shell32")
    LRESULT = ctypes.c_ssize_t
    WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
    EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    user32.EnumWindows.argtypes = [EnumProc, wintypes.LPARAM]
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
    user32.SetWindowLongPtrW.restype = ctypes.c_void_p
    user32.CallWindowProcW.argtypes = [ctypes.c_void_p, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.CallWindowProcW.restype = LRESULT
    shell32.DragAcceptFiles.argtypes = [wintypes.HWND, wintypes.BOOL]
    shell32.DragQueryFileW.argtypes = [wintypes.WPARAM, wintypes.UINT, wintypes.LPWSTR, wintypes.UINT]
    shell32.DragFinish.argtypes = [wintypes.WPARAM]

    found = []

    def match(hwnd, _):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        title = ctypes.create_unicode_buffer(64)
        user32.GetWindowTextW(hwnd, title, 64)
        if pid.value == os.getpid() and title.value == "KRPManager":
            found.append(hwnd)
        return True

    user32.EnumWindows(EnumProc(match), 0)
    if not found:
        return False

    old = [None]

    def proc(hwnd, message, wparam, lparam):
        if message == 0x0233:  # WM_DROPFILES
            for i in range(shell32.DragQueryFileW(wparam, 0xFFFFFFFF, None, 0)):
                length = shell32.DragQueryFileW(wparam, i, None, 0) + 1
                buffer = ctypes.create_unicode_buffer(length)
                shell32.DragQueryFileW(wparam, i, buffer, length)
                dropped.append(buffer.value)
            shell32.DragFinish(wparam)
            return 0
        return user32.CallWindowProcW(old[0], hwnd, message, wparam, lparam)

    callback = WNDPROC(proc)
    _keep.append(callback)
    old[0] = user32.SetWindowLongPtrW(found[0], -4, ctypes.cast(callback, ctypes.c_void_p))
    shell32.DragAcceptFiles(found[0], True)
    return True
