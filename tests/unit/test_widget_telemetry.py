"""Tests unitarios para el parseo de telemetría UDP en ui/widget.py."""

from unittest.mock import MagicMock, patch

import pytest

from ui.widget import _UDP_BUFFER_SIZE, _parse_telemetry_payload, udp_listener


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
def test_udp_listener_delivers_large_datagram_to_window():
    long_response = "A" * 3500
    raw = f"speaking|hola icaro|{long_response}".encode("utf-8")
    assert len(raw) > 1024

    received_bufsizes = []

    def fake_recvfrom(bufsize: int):
        received_bufsizes.append(bufsize)
        if len(received_bufsizes) == 1:
            # Truncar si el búfer fuera menor al payload, imitando recvfrom UDP real.
            return raw[:bufsize], ("127.0.0.1", 50000)
        raise OSError("socket closed")

    fake_sock = MagicMock()
    fake_sock.recvfrom.side_effect = fake_recvfrom
    window = MagicMock()

    with patch("ui.widget.socket.socket", return_value=fake_sock):
        udp_listener(window)

    assert received_bufsizes[0] >= len(raw)
    window.evaluate_js.assert_called_once_with(
        f"changeState('speaking','hola icaro','{long_response}')"
    )
    fake_sock.close.assert_called_once()


@pytest.mark.unit
def test_widget_udp_decode_replaces_invalid_utf8():
    raw = b"listening|texto \xff\xfe invalido|respuesta ok"
    state, transcript, response = _parse_telemetry_payload(raw)

    assert state == "listening"
    assert "texto" in transcript
    assert response == "respuesta ok"
