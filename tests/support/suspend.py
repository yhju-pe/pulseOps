"""Freeze or thaw a process tree on Windows (test helper).

    python tests/support/suspend.py suspend <pid>

A suspended IOC keeps its TCP connections open but stops updating: exactly the
"connected but stale" failure. The venv launcher starts the real interpreter as a
child process, so the whole tree is affected.
"""

import ctypes
import sys
from ctypes import wintypes

_SNAPSHOT_PROCESSES = 0x2
_SUSPEND_RESUME = 0x0800


class _Entry(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", wintypes.LONG), ("dwFlags", wintypes.DWORD),
                ("szExeFile", wintypes.WCHAR * 260)]


def process_tree(pid: int) -> list[int]:
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_Entry)]
    kernel.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_Entry)]
    snapshot = kernel.CreateToolhelp32Snapshot(_SNAPSHOT_PROCESSES, 0)
    children: dict[int, list[int]] = {}
    entry = _Entry()
    entry.dwSize = ctypes.sizeof(entry)
    found = kernel.Process32FirstW(snapshot, ctypes.byref(entry))
    while found:
        children.setdefault(entry.th32ParentProcessID, []).append(entry.th32ProcessID)
        found = kernel.Process32NextW(snapshot, ctypes.byref(entry))
    kernel.CloseHandle(snapshot)
    tree = [pid]
    for parent in tree:  # grows while iterating: breadth first
        tree.extend(child for child in children.get(parent, []) if child not in tree)
    return tree


def set_suspended(pid: int, suspended: bool) -> None:
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    ntdll = ctypes.WinDLL("ntdll")
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    action = ntdll.NtSuspendProcess if suspended else ntdll.NtResumeProcess
    action.argtypes = [wintypes.HANDLE]
    for member in process_tree(pid):
        handle = kernel.OpenProcess(_SUSPEND_RESUME, False, member)
        if not handle:
            raise OSError(ctypes.get_last_error(), f"cannot open process {member}")
        try:
            status = action(handle)
            if status != 0:
                raise OSError(f"suspend/resume failed for {member}: {status:#x}")
        finally:
            kernel.CloseHandle(handle)


if __name__ == "__main__":
    command, target = sys.argv[1], int(sys.argv[2])
    if command not in ("suspend", "resume"):
        sys.exit("usage: suspend.py <suspend|resume> <pid>")
    set_suspended(target, command == "suspend")
