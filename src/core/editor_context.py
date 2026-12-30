import threading
from typing import Dict, Any, Optional

_context_lock = threading.Lock()
_current_context: Optional[Dict[str, Any]] = None
_current_window_id: Optional[str] = None
_last_sequence_by_window: Dict[str, int] = {}
_last_global_sequence: Optional[int] = None


def _is_stale_sequence(window_id: Optional[str], sequence: Optional[int]) -> bool:
    if sequence is None:
        return False
    if window_id is not None:
        prev = _last_sequence_by_window.get(window_id)
        if prev is not None and sequence <= prev:
            return True
        return False
    if _last_global_sequence is not None and sequence <= _last_global_sequence:
        return True
    return False


def _record_sequence(window_id: Optional[str], sequence: Optional[int]) -> None:
    global _last_global_sequence
    if sequence is None:
        return
    if window_id is not None:
        _last_sequence_by_window[window_id] = sequence
    else:
        _last_global_sequence = sequence


def update_editor_context(
    context_data: Dict[str, Any],
    *,
    window_id: Optional[str] = None,
    sequence: Optional[int] = None,
) -> bool:
    """Actualiza el contexto actual del editor en VS Code de forma thread-safe."""
    global _current_context, _current_window_id
    with _context_lock:
        if _is_stale_sequence(window_id, sequence):
            return False
        _record_sequence(window_id, sequence)
        _current_context = context_data
        _current_window_id = window_id
        return True


def get_editor_context() -> Optional[Dict[str, Any]]:
    """Obtiene el contexto actual del editor de forma thread-safe."""
    with _context_lock:
        return _current_context


def clear_editor_context(
    *,
    window_id: Optional[str] = None,
    sequence: Optional[int] = None,
) -> bool:
    """Limpia el contexto actual del editor de forma thread-safe."""
    global _current_context, _current_window_id
    with _context_lock:
        if _is_stale_sequence(window_id, sequence):
            return False
        _record_sequence(window_id, sequence)
        if window_id is not None and _current_window_id is not None and _current_window_id != window_id:
            return False
        _current_context = None
        _current_window_id = None
        return True
