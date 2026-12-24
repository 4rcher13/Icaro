"""Tests unitarios para el parseo de telemetría UDP en ui/widget.py."""

import pytest

from ui.widget import _UDP_BUFFER_SIZE, _parse_telemetry_payload


@pytest.mark.unit
def test_widget_udp_buffer_handles_large_payloads():
    assert _UDP_BUFFER_SIZE == 65535
    long_response = "A" * 3500
    raw = f"speaking|hola icaro|{long_response}".encode("utf-8")
    state, transcript, response = _parse_telemetry_payload(raw)

    assert state == "speaking"
    assert transcript == "hola icaro"
    assert response == long_response


@pytest.mark.unit
def test_widget_udp_decode_replaces_invalid_utf8():
    raw = b"listening|texto \xff\xfe invalido|respuesta ok"
    state, transcript, response = _parse_telemetry_payload(raw)

    assert state == "listening"
    assert "texto" in transcript
    assert response == "respuesta ok"
