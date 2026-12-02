"""Limits for the local runner on Windows: a Job Object (good_and_bads #18, 2026-11-22).

The local runner sets its memory, CPU and file limits with `preexec_fn`, which
runs only on POSIX. On Windows — this platform's laptops, where Docker is not
used — the only limit left was the 8 s wall clock: a submitted program could
allocate until the machine swapped, or start other programs.

A Job Object puts the same ceilings on the student's process, from the kernel:

* committed memory (the address-space cap the POSIX path sets),
* CPU time (the wall clock in CPU seconds, as RLIMIT_CPU),
* ONE process — the program cannot start another (no fork bombs, no shells),
* killed with the job, so nothing outlives the run.

What a Job Object cannot do is take away the server user's file and network
access. The local runner stays a development runner: anything students other
than the developer use runs on `docker` or `judge0` (config.SANDBOX), and
`runner_name()` says which is in use.

No dependency: ctypes and kernel32 only. Every call is checked; if the limits
cannot be put in place the run is refused rather than run without them.
"""

from __future__ import annotations

import ctypes
import os
from ctypes import wintypes

JOB_OBJECT_LIMIT_PROCESS_TIME = 0x00000002
JOB_OBJECT_LIMIT_ACTIVE_PROCESS = 0x00000008
JOB_OBJECT_LIMIT_PROCESS_MEMORY = 0x00000100
JOB_OBJECT_LIMIT_DIE_ON_UNHANDLED_EXCEPTION = 0x00000400
JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000
JOB_OBJECT_EXTENDED_LIMIT_INFORMATION = 9
PROCESS_SET_QUOTA = 0x0100
PROCESS_TERMINATE = 0x0001


class LimitsUnavailable(RuntimeError):
    """The kernel refused a limit: the program must not run."""


class _BasicLimits(ctypes.Structure):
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


class _IoCounters(ctypes.Structure):
    _fields_ = [(name, ctypes.c_uint64) for name in (
        "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
        "ReadTransferCount", "WriteTransferCount", "OtherTransferCount",
    )]


class _ExtendedLimits(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", _BasicLimits),
        ("IoInfo", _IoCounters),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


def available() -> bool:
    return os.name == "nt"


class Job:
    """One student's process inside a job. Close it (or let it go out of
    scope in a `with`) and the process dies with it."""

    def __init__(self, pid: int, *, memory_bytes: int, cpu_seconds: int) -> None:
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateJobObjectW.restype = wintypes.HANDLE
        k32.OpenProcess.restype = wintypes.HANDLE
        self._k32 = k32
        self._job = k32.CreateJobObjectW(None, None)
        if not self._job:
            raise LimitsUnavailable(f"CreateJobObject failed ({ctypes.get_last_error()})")
        info = _ExtendedLimits()
        basic = info.BasicLimitInformation
        basic.LimitFlags = (
            JOB_OBJECT_LIMIT_PROCESS_TIME
            | JOB_OBJECT_LIMIT_ACTIVE_PROCESS
            | JOB_OBJECT_LIMIT_PROCESS_MEMORY
            | JOB_OBJECT_LIMIT_DIE_ON_UNHANDLED_EXCEPTION
            | JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        )
        basic.PerProcessUserTimeLimit = cpu_seconds * 10_000_000  # 100 ns units
        basic.ActiveProcessLimit = 1
        info.ProcessMemoryLimit = memory_bytes
        if not k32.SetInformationJobObject(
            self._job, JOB_OBJECT_EXTENDED_LIMIT_INFORMATION, ctypes.byref(info), ctypes.sizeof(info)
        ):
            err = ctypes.get_last_error()
            self.close()
            raise LimitsUnavailable(f"SetInformationJobObject failed ({err})")
        process = k32.OpenProcess(PROCESS_SET_QUOTA | PROCESS_TERMINATE, False, pid)
        if not process:
            err = ctypes.get_last_error()
            self.close()
            raise LimitsUnavailable(f"OpenProcess failed ({err})")
        try:
            if not k32.AssignProcessToJobObject(self._job, process):
                err = ctypes.get_last_error()
                self.close()
                raise LimitsUnavailable(f"AssignProcessToJobObject failed ({err})")
        finally:
            k32.CloseHandle(process)

    def close(self) -> None:
        if self._job:
            self._k32.CloseHandle(self._job)
            self._job = None

    def __enter__(self) -> Job:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()
