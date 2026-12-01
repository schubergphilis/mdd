"""Tests for mdd.utils.cloud_files."""

from __future__ import annotations

import sys

import pytest

from mdd.utils import cloud_files


def test_noop_off_macos(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cloud_files.sys, "platform", "linux")
    assert cloud_files.allow_dataless_materialization() is False


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS-only I/O policy")
def test_enables_policy_on_macos() -> None:
    assert cloud_files.allow_dataless_materialization() is True
    # Idempotent: a second call sees the policy already on.
    assert cloud_files.allow_dataless_materialization() is True
