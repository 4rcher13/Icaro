import logging
import functools
import re
from typing import Optional, Dict, Any, Tuple
from ...utils.text_utils import normalize_text

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Respuestas locales (sin IA) para comandos frecuentes
# ---------------------------------------------------------------------------

_LOCAL_PATTERNS: list[Tuple[list[str], Dict[str, Any]]] = [
    # Hora y fecha
    (["hora", "time", "qué hora"],
     {"intent": "dar_hora_fecha", "target": "hora", "respuesta": "La hora es."}),
    (["fecha", "día", "date", "qué día"],
     {"intent": "dar_hora_fecha", "target": "fecha", "respuesta": "La fecha es."}),
    # Volumen
    (["sube el volumen", "más volumen", "subir volumen"],
     {"intent": "control_volumen", "target": "subir", "respuesta": "Subiendo el volumen."}),
    (["baja el volumen", "menos volumen", "bajar volumen", "baja volumen"],
     {"intent": "control_volumen", "target": "bajar", "respuesta": "Bajando el volumen."}),
    (["silencio", "mute", "silencia", "silenciar", "callate"],
     {"intent": "control_volumen", "target": "silenciar", "respuesta": "Silenciando el audio."}),
    # Calculadora / notepad / VSCode
    (["calculadora", "calcula"],
     {"intent": "abrir_aplicacion", "target": "calculadora", "respuesta": "Abriendo calculadora."}),
    (["notepad", "bloc de notas"],
     {"intent": "abrir_aplicacion", "target": "notepad", "respuesta": "Abriendo Bloc de Notas."}),
    (["código", "vscode", "visual studio"],
     {"intent": "abrir_aplicacion", "target": "vscode", "respuesta": "Abriendo Visual Studio Code."}),
    # Suspender
    (["suspende", "suspender", "dormir equipo", "apaga la pantalla"],
     {"intent": "suspender_equipo", "target": None, "respuesta": "Suspendiendo el equipo."}),
    # Actualizar programas instalados
    (["actualiza programas", "actualizar programas", "actualiza aplicaciones", "actualizar aplicaciones", "escanear programas", "escanear pc"],
     {"intent": "actualizar_programas", "target": None, "respuesta": "Actualizando catálogo de programas instalados."}),
    # Click
    (["haz click", "click", "clic"],
     {"intent": "hacer_click", "target": None, "respuesta": "Click."}),
    # Saludos
    (["hola", "hey", "buenas", "que onda"],
     {"intent": None, "target": None, "respuesta": "Hola, ¿en qué te ayudo?"}),
]

# Pre-normalizar los keywords y compilar regex con límites de palabra (una sola vez)
_NORMALIZED_PATTERNS: list[Tuple[list[re.Pattern[str]], Dict[str, Any]]] = [
    ([re.compile(rf"\b{re.escape(normalize_text(kw))}\b") for kw in keywords], data)
    for keywords, data in _LOCAL_PATTERNS
]

# Verbos para abrir aplicaciones (ordenados de más largo a más corto, con límites de palabra)
_VERBOS_ABRIR_RE = re.compile(r"\b(?:lanzar|lanza|ejecutar|ejecuta|iniciar|inicia|abrir|abre|open)\b")


@functools.lru_cache(maxsize=128)
def local_fallback(text: str) -> Optional[Dict[str, Any]]:
    """
    Intenta resolver el comando con reglas locales sin necesidad de IA.
    Devuelve un intent dict o None si no puede resolverlo localmente.
    
    Usa caché LRU — comandos repetidos se resuelven en ~0ms.
    Retorna tuplas internamente para ser hashable; se convierte a dict al retornar.
    """
    t = normalize_text(text)

    # 1. Búsqueda directa en patrones pre-normalizados (con límites de palabra)
    for norm_patterns, data in _NORMALIZED_PATTERNS:
        if any(pattern.search(t) for pattern in norm_patterns):
            return data

    # 2. Extracciones dinámicas (YouTube, Google, Abrir app)
    
    # YouTube — "pon X" es el comando más natural en español para reproducir música
    if "youtube" in t or any(w in t for w in ["pon musica", "reproduce", "musica"]) or t.startswith("pon "):
        query = t.replace("abre", "").replace("pon", "").replace("reproduce", "")
        query = query.replace("musica", "").replace("youtube", "").replace("en ", "").strip()
        return {"intent": "reproducir_youtube", "target": query, "respuesta": f"Buscando en YouTube: {query}."}

    # Google
    if any(w in t for w in ["busca", "buscame", "google"]):
        query = (
            t.replace("busca", "").replace("buscame", "")
            .replace("en google", "").replace("google", "").strip()
        )
        return {"intent": "buscar_google", "target": query, "respuesta": f"Buscando {query}."}

    # Abrir app genérica (soporta "abre ...", "inicia ...", "ejecuta ...", "lanza ...")
    if _VERBOS_ABRIR_RE.search(t):
        app = _VERBOS_ABRIR_RE.sub("", t).strip()
        if app:
            return {"intent": "abrir_aplicacion", "target": app, "respuesta": f"Intentando abrir {app}."}

    return None
