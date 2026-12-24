"""Start helper programs (llama-server) without a console window, and never leave them running.

The app runs under pythonw, which has no console; without CREATE_NO_WINDOW every program it starts would get
a black window of its own (same rule as Subloc).

On Windows every program started here joins a job object that kills it when OCRSA's process ends, however it
ends (closed, crashed, killed). Otherwise a crash leaves llama-server holding many GB of GPU memory.
"""

from __future__ import annotations

import subprocess
import sys
from typing import Any

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)  # 0 off Windows: no effect
_job = None  # the job handle; kept open for the life of the process (closing it kills the children)


def popen(cmd: list[str], **kw: Any) -> subprocess.Popen[Any]:
    """subprocess.Popen, never showing a console window; the program ends when OCRSA ends."""
    p = subprocess.Popen(cmd, creationflags=NO_WINDOW, **kw)
    _kill_with_us(p)
    return p


def _kill_with_us(p: subprocess.Popen[Any]) -> None:
    global _job
    if sys.platform != "win32":
        return
    try:
        import ctypes
        from ctypes import wintypes

        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateJobObjectW.restype = wintypes.HANDLE
        k32.SetInformationJobObject.argtypes = [
            wintypes.HANDLE,
            ctypes.c_int,
            ctypes.c_void_p,
            wintypes.DWORD,
        ]
        k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        if _job is None:

            class IoCounters(ctypes.Structure):
                _fields_ = [(n, ctypes.c_ulonglong) for n in ("r", "w", "o", "rb", "wb", "ob")]

            class BasicLimits(ctypes.Structure):
                _fields_ = [
                    ("PerProcessUserTimeLimit", ctypes.c_int64),
                    ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wintypes.DWORD),
                    ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t),
                    ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t),
                    ("PriorityClass", wintypes.DWORD),
                    ("SchedulingClass", wintypes.DWORD),
                ]

            class ExtendedLimits(ctypes.Structure):
                _fields_ = [
                    ("BasicLimitInformation", BasicLimits),
                    ("IoInfo", IoCounters),
                    ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t),
                    ("PeakJobMemoryUsed", ctypes.c_size_t),
                ]

            job = k32.CreateJobObjectW(None, None)
            if not job:
                return
            info = ExtendedLimits()
            info.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            if not k32.SetInformationJobObject(
                job, 9, ctypes.byref(info), ctypes.sizeof(info)
            ):  # 9 = extended
                k32.CloseHandle(job)
                return
            _job = job
        k32.AssignProcessToJobObject(_job, int(p._handle))  # type: ignore[attr-defined]
    except (OSError, AttributeError, ValueError):
        pass  # best effort: the normal stop() paths still end the program
