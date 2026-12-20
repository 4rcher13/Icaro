import functools
import logging
import re
from typing import Any, Dict, Optional, Tuple

from ...utils.text_utils import normalize_text

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Respuestas locales (sin IA) para comandos frecuentes
# ---------------------------------------------------------------------------

_LOCAL_PATTERNS: list[Tuple[list[str], Tuple[Optional[str], Optional[str], str]]] = [
    # Hora y fecha
    (["hora", "time", "qué hora"], ("dar_hora_fecha", "hora", "La hora es.")),
    (["fecha", "día", "date", "qué día"], ("dar_hora_fecha", "fecha", "La fecha es.")),
    # Volumen
    (["sube el volumen", "más volumen", "subir volumen"], ("control_volumen", "subir", "Subiendo el volumen.")),
    (["baja el volumen", "menos volumen", "bajar volumen", "baja volumen"], ("control_volumen", "bajar", "Bajando el volumen.")),
    (["silencio", "mute", "silencia", "silenciar", "callate"], ("control_volumen", "silenciar", "Silenciando el audio.")),
    # Calculadora / notepad / VSCode
    (["calculadora", "calcula"], ("abrir_aplicacion", "calculadora", "Abriendo calculadora.")),
    (["notepad", "bloc de notas"], ("abrir_aplicacion", "notepad", "Abriendo Bloc de Notas.")),
    (["código", "vscode", "visual studio"], ("abrir_aplicacion", "vscode", "Abriendo Visual Studio Code.")),
    # Suspender
    (["suspende", "suspender", "dormir equipo", "apaga la pantalla"], ("suspender_equipo", None, "Suspendiendo el equipo.")),
    # Actualizar programas instalados
    (
        ["actualiza programas", "actualizar programas", "actualiza aplicaciones", "actualizar aplicaciones", "escanear programas", "escanear pc"],
        ("actualizar_programas", None, "Actualizando catálogo de programas instalados."),
    ),
    # Click
    (["haz click", "click", "clic"], ("hacer_click", None, "Click.")),
    # Saludos
    (["hola", "hey", "buenas", "que onda"], (None, None, "Hola, ¿en qué te ayudo?")),
]


def _compile_word_boundary_regex(keywords: list[str]) -> re.Pattern[str]:
    """Compila un regex con límites de palabra (\\b) ordenando de más largo a más corto."""
    normed = sorted({normalize_text(kw) for kw in keywords if kw.strip()}, key=len, reverse=True)
    return re.compile(r"\b(?:" + "|".join(re.escape(kw) for kw in normed) + r")\b")


_COMPILED_PATTERNS: list[Tuple[re.Pattern[str], Tuple[Optional[str], Optional[str], str]]] = [
    (_compile_word_boundary_regex(keywords), data)
    for keywords, data in _LOCAL_PATTERNS
]

_YT_TRIGGER_RE = re.compile(r"\b(?:youtube|pon\s+musica|reproduce|musica)\b|^pon\s+")
_YT_STRIP_RE = _compile_word_boundary_regex(["abre", "pon", "reproduce", "musica", "youtube", "en"])

_GOOGLE_TRIGGER_RE = _compile_word_boundary_regex(["busca", "buscame", "google"])
_GOOGLE_STRIP_RE = _compile_word_boundary_regex(["busca", "buscame", "en google", "google"])

_OPEN_VERBS = ["abre", "abrir", "open", "inicia", "iniciar", "ejecuta", "ejecutar", "lanza", "lanzar"]
_OPEN_APP_RE = _compile_word_boundary_regex(_OPEN_VERBS)


def _clean_query(text: str, strip_re: re.Pattern[str]) -> str:
    return re.sub(r"\s+", " ", strip_re.sub(" ", text)).strip()


@functools.lru_cache(maxsize=128)
def _local_fallback_cached(text: str) -> Optional[Tuple[Optional[str], Optional[str], str]]:
    """
    Resuelve el comando con reglas locales y retorna una tupla inmutable
    (intent, target, respuesta) para mantener segura la caché LRU.
    """
    t = normalize_text(text)
    if not t:
        return None

    # 1. Búsqueda directa en patrones pre-compilados con límites de palabra
    for pattern, data in _COMPILED_PATTERNS:
        if pattern.search(t):
            return data

    # 2. Extracciones dinámicas (YouTube, Google, Abrir app)
    if _YT_TRIGGER_RE.search(t):
        query = _clean_query(t, _YT_STRIP_RE)
        return ("reproducir_youtube", query, f"Buscando en YouTube: {query}.")

    if _GOOGLE_TRIGGER_RE.search(t):
        query = _clean_query(t, _GOOGLE_STRIP_RE)
        return ("buscar_google", query, f"Buscando {query}.")

    if _OPEN_APP_RE.search(t):
        app = _clean_query(t, _OPEN_APP_RE)
        if app:
            return ("abrir_aplicacion", app, f"Intentando abrir {app}.")

    return None


def local_fallback(text: str) -> Optional[Dict[str, Any]]:
    """
    Intenta resolver el comando con reglas locales sin necesidad de IA.
    Devuelve una copia nueva del intent dict o None si no puede resolverlo localmente.
    """
    res = _local_fallback_cached(text)
    if res is None:
        return None
    intent, target, respuesta = res
    return {"intent": intent, "target": target, "respuesta": respuesta}
