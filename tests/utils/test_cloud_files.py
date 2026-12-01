"""Tests for mdd.utils.cloud_files.

Every test substitutes a fake libc, so none of them touches the real
process I/O policy and all of them run off macOS too.
"""

from __future__ import annotations

import logging

import pytest

from mdd.utils import cloud_files

_ON = 2
_OFF = 1
_ORIG = 4


class _FakeLibc:
    """Scripted ``getiopolicy_np`` / ``setiopolicy_np`` that records set calls."""

    def __init__(self, *, get_rc: int, set_rc: int = 0) -> None:
        self.get_rc: int = get_rc
        self.set_rc: int = set_rc
        self.set_calls: list[tuple[int, int, int]] = []

    def getiopolicy_np(self, iotype: int, scope: int) -> int:
        del iotype, scope
        return self.get_rc

    def setiopolicy_np(self, iotype: int, scope: int, policy: int) -> int:
        self.set_calls.append((iotype, scope, policy))
        return self.set_rc


def _install(monkeypatch: pytest.MonkeyPatch, libc: _FakeLibc, *, errno: int = 0) -> None:
    monkeypatch.setattr(cloud_files.sys, "platform", "darwin")
    monkeypatch.setattr(cloud_files, "_load_libc", lambda: libc)
    monkeypatch.setattr(cloud_files.ctypes, "get_errno", lambda: errno)


def test_noop_off_macos(monkeypatch: pytest.MonkeyPatch) -> None:
    libc = _FakeLibc(get_rc=_OFF)
    monkeypatch.setattr(cloud_files.sys, "platform", "linux")
    monkeypatch.setattr(cloud_files, "_load_libc", lambda: libc)

    assert cloud_files.allow_dataless_materialization() is False
    assert libc.set_calls == []


@pytest.mark.parametrize("policy", [_ON, _ON | _ORIG], ids=["on", "on-orig"])
def test_already_on_is_left_alone(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, policy: int
) -> None:
    libc = _FakeLibc(get_rc=policy)
    _install(monkeypatch, libc)

    with caplog.at_level(logging.DEBUG, logger="mdd"):
        assert cloud_files.allow_dataless_materialization() is True

    assert libc.set_calls == []
    assert caplog.records == []


def test_set_succeeds(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    libc = _FakeLibc(get_rc=_OFF)
    _install(monkeypatch, libc)

    with caplog.at_level(logging.DEBUG, logger="mdd"):
        assert cloud_files.allow_dataless_materialization() is True

    assert libc.set_calls == [(3, 0, _ON)]
    assert [r.levelno for r in caplog.records] == [logging.INFO]
    assert "Enabled on-demand download" in caplog.records[0].getMessage()


def test_set_fails(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    libc = _FakeLibc(get_rc=_OFF, set_rc=-1)
    _install(monkeypatch, libc, errno=1)

    with caplog.at_level(logging.DEBUG, logger="mdd"):
        assert cloud_files.allow_dataless_materialization() is False

    assert libc.set_calls == [(3, 0, _ON)]
    assert [r.levelno for r in caplog.records] == [logging.WARNING]
    message = caplog.records[0].getMessage()
    assert "Could not enable" in message
    assert "errno 1" in message


def test_get_fails_still_sets(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    libc = _FakeLibc(get_rc=-1)
    _install(monkeypatch, libc, errno=22)

    with caplog.at_level(logging.DEBUG, logger="mdd"):
        assert cloud_files.allow_dataless_materialization() is True

    assert libc.set_calls == [(3, 0, _ON)]
    assert [r.levelno for r in caplog.records] == [logging.WARNING, logging.INFO]
    message = caplog.records[0].getMessage()
    assert "Could not read" in message
    assert "errno 22" in message
    assert "-1" not in message
