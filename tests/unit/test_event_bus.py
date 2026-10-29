"""
Tests unitarios para src/core/event_bus.py
"""

import pytest
from unittest.mock import MagicMock
from src.core.event_bus import EventBus, EventType, bus


def _make_named_mock(name="mock_func"):
    m = MagicMock()
    m.__name__ = name
    return m


@pytest.mark.unit
def test_event_bus_singleton():
    bus1 = EventBus()
    bus2 = EventBus()
    assert bus1 is bus2
    assert bus is bus1


@pytest.mark.unit
def test_event_bus_subscribe_and_publish():
    event_bus = EventBus()
    mock_listener = _make_named_mock("listener1")

    event_bus.subscribe(EventType.THINKING_STARTED, mock_listener)
    event_bus.publish(EventType.THINKING_STARTED, {"prompt": "hola"})

    mock_listener.assert_called_once_with({"prompt": "hola"})


@pytest.mark.unit
def test_event_bus_listener_exception_handling():
    event_bus = EventBus()
    bad_listener = _make_named_mock("bad_listener")
    bad_listener.side_effect = RuntimeError("Fallo interno")
    good_listener = _make_named_mock("good_listener")

    event_bus.subscribe(EventType.ERROR_OCCURRED, bad_listener)
    event_bus.subscribe(EventType.ERROR_OCCURRED, good_listener)

    # No debe lanzar excepción hacia arriba al publicar
    event_bus.publish(EventType.ERROR_OCCURRED, "error_data")

    bad_listener.assert_called_once()
    good_listener.assert_called_once_with("error_data")
