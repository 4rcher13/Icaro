"""Tests unitarios para src/core/editor_context.py y contrato de icaro-bridge."""

import json
from pathlib import Path
from unittest.mock import MagicMock
import pytest

from src.core.editor_context import (
    clear_editor_context,
    get_editor_context,
    update_editor_context,
)
from src.server import _LOCAL_ORIGINS, _dump_model


@pytest.mark.unit
def test_editor_context_update_and_clear():
    clear_editor_context()
    assert get_editor_context() is None

    sample = {"fileName": "main.py", "language": "python", "code": "print(1)"}
    assert update_editor_context(sample) is True
    assert get_editor_context() == sample

    assert clear_editor_context() is True
    assert get_editor_context() is None


@pytest.mark.unit
def test_editor_context_ignores_stale_sequence_and_isolates_windows():
    clear_editor_context()

    # Window A posts sequence 2, then a stale sequence 1 arrives
    assert update_editor_context({"fileName": "new.py"}, window_id="win-a", sequence=2) is True
    assert update_editor_context({"fileName": "old.py"}, window_id="win-a", sequence=1) is False
    assert get_editor_context() == {"fileName": "new.py"}

    # Window B clearing should not erase Window A's context
    assert clear_editor_context(window_id="win-b", sequence=1) is False
    assert get_editor_context() == {"fileName": "new.py"}

    # Window A clearing with newer sequence succeeds
    assert clear_editor_context(window_id="win-a", sequence=3) is True
    assert get_editor_context() is None

    # Late POST from Window A sequence 2 cannot restore cleared context
    assert update_editor_context({"fileName": "late.py"}, window_id="win-a", sequence=2) is False
    assert get_editor_context() is None


@pytest.mark.unit
def test_server_cors_excludes_null_origin():
    assert "null" not in _LOCAL_ORIGINS


@pytest.mark.unit
def test_server_dump_model_supports_pydantic_v1_and_v2():
    v2_mock = MagicMock()
    v2_mock.model_dump.return_value = {"fileName": "a.py"}
    assert _dump_model(v2_mock) == {"fileName": "a.py"}

    class _V1Only:
        def dict(self):
            return {"fileName": "b.py"}

    assert _dump_model(_V1Only()) == {"fileName": "b.py"}


@pytest.mark.unit
def test_vscode_bridge_package_json_contributes_configuration():
    pkg_path = Path(__file__).resolve().parents[2] / "icaro-bridge" / "package.json"
    data = json.loads(pkg_path.read_text(encoding="utf-8"))

    assert "configuration" not in data
    config = data["contributes"]["configuration"]
    props = config["properties"]
    assert "icaroBridge.endpoint" in props
    assert props["icaroBridge.endpoint"]["scope"] == "application"
    assert "icaroBridge.timeoutMs" in props
    assert "icaroBridge.maxCodeLength" in props
    assert "icaroBridge.ignoredFilePatterns" in props

    ignored = props["icaroBridge.ignoredFilePatterns"]["default"]
    assert "id_ed25519*" in ignored
    assert ".npmrc" in ignored
