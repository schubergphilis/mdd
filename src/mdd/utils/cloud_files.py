"""Let this process download cloud-only (dataless) files on macOS.

OneDrive's File Provider leaves most synced files as *dataless*
placeholders until something reads them. Whether a read triggers the
download is a per-process I/O policy that child processes inherit; when
a parent (a terminal, an agent harness) has switched it off, every read
of a placeholder fails with ``EDEADLK`` ("Resource deadlock avoided").
"""

from __future__ import annotations

import ctypes
import ctypes.util
import sys

from mdd.utils.logging import get_logger

log = get_logger(__name__)

# <sys/resource.h>
_IOPOL_TYPE_VFS_MATERIALIZE_DATALESS_FILES = 3
_IOPOL_SCOPE_PROCESS = 0
_IOPOL_MATERIALIZE_DATALESS_FILES_ON = 2


def allow_dataless_materialization() -> bool:
    """Switch dataless-file materialization on for this process.

    Returns True when the policy is on afterwards. A no-op returning
    False on platforms other than macOS.
    """
    if sys.platform != "darwin":
        return False
    libc_path = ctypes.util.find_library("c")
    if libc_path is None:
        log.warning("Could not locate libc; cloud-only OneDrive files may fail to read.")
        return False
    libc = ctypes.CDLL(libc_path, use_errno=True)
    before: int = libc.getiopolicy_np(
        _IOPOL_TYPE_VFS_MATERIALIZE_DATALESS_FILES, _IOPOL_SCOPE_PROCESS
    )
    if before == _IOPOL_MATERIALIZE_DATALESS_FILES_ON:
        return True
    rc: int = libc.setiopolicy_np(
        _IOPOL_TYPE_VFS_MATERIALIZE_DATALESS_FILES,
        _IOPOL_SCOPE_PROCESS,
        _IOPOL_MATERIALIZE_DATALESS_FILES_ON,
    )
    if rc != 0:
        log.warning(
            "Could not enable download of cloud-only files (errno %d); "
            "reads of OneDrive placeholders may fail with EDEADLK.",
            ctypes.get_errno(),
        )
        return False
    log.info("Enabled on-demand download of cloud-only files (policy was %d).", before)
    return True
