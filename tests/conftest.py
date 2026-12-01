"""Top-level pytest conftest for the mdd test suite.

Ensures the ``mdd`` logger propagates so pytest's ``caplog`` fixture can
capture log records. By default :func:`mdd.utils.logging.configure` sets
``propagate = False`` on the ``mdd`` root so library output doesn't leak
to the stdlib root logger in production, but in tests we want caplog to
work without each test attaching a handler manually.

Also wires the default mirror backend the way the CLI entry point does,
so tests can call the sync engines directly, and keeps those engines from
changing the test process's real macOS I/O policy.
"""

from __future__ import annotations

import logging

import pytest

from mdd.mirror.registry import set_default_backend
from mdd.utils import cloud_files


@pytest.fixture(autouse=True)
def _mdd_logger_propagate() -> None:  # pyright: ignore[reportUnusedFunction]
    """Ensure the ``mdd`` logger propagates so caplog captures its records."""
    logging.getLogger("mdd").propagate = True


@pytest.fixture(autouse=True)
def _mdd_default_backend() -> None:  # pyright: ignore[reportUnusedFunction]
    """Wire the default mirror backend, as :func:`mdd.cli.main` does.

    The sync engines resolve their backend through
    :func:`mdd.mirror.registry.default_backend`, which raises unless an
    entry point has wired one (a stray resolution must be a loud error,
    never a silent fall-through to an unguarded backend).
    Tests call the engines as a library, so they wire it here with the
    same value this project's ``main()`` uses.
    """
    set_default_backend("git")


class _PolicyAlreadyOnLibc:
    """Stand-in libc whose dataless-materialization policy is already on."""

    def getiopolicy_np(self, iotype: int, scope: int) -> int:
        del iotype, scope
        return 2

    def setiopolicy_np(self, iotype: int, scope: int, policy: int) -> int:
        del iotype, scope, policy
        raise AssertionError("tests must not change the process I/O policy")


@pytest.fixture(autouse=True)
def _no_real_iopolicy(monkeypatch: pytest.MonkeyPatch) -> None:  # pyright: ignore[reportUnusedFunction]
    """Keep the SharePoint engines away from the real process I/O policy.

    They switch on dataless-file materialization for the whole process,
    which would otherwise leak into every later test on macOS.
    """
    monkeypatch.setattr(cloud_files, "_load_libc", _PolicyAlreadyOnLibc)
