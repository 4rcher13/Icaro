"""Tests unitarios para src/core/editor_context.py y contrato de icaro-bridge."""

import json
from pathlib import Path
import pytest

from src.core.editor_context import (
    clear_editor_context,
    get_editor_context,
    update_editor_context,
)


@pytest.mark.unit
def test_editor_context_update_and_clear():
    clear_editor_context()
    assert get_editor_context() is None

    sample = {"fileName": "main.py", "language": "python", "code": "print(1)"}
    update_editor_context(sample)
    assert get_editor_context() == sample

    clear_editor_context()
    assert get_editor_context() is None


@pytest.mark.unit
def test_vscode_bridge_package_json_contributes_configuration():
    pkg_path = Path(__file__).resolve().parents[2] / "icaro-bridge" / "package.json"
    data = json.loads(pkg_path.read_text(encoding="utf-8"))

    assert "configuration" not in data
    config = data["contributes"]["configuration"]
    props = config["properties"]
    assert "icaroBridge.endpoint" in props
    assert "icaroBridge.timeoutMs" in props
    assert "icaroBridge.maxCodeLength" in props
    assert "icaroBridge.ignoredFilePatterns" in props
