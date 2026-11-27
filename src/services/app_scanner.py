"""
Servicio para escaneo, indexación y resolución difusa de programas instalados en el sistema.
Evita la necesidad de registrar manualmente cada aplicación y sus rutas.
"""

import os
import json
import logging
import platform
import subprocess
from pathlib import Path
from typing import Dict, Optional, Tuple, List, Any

try:
    from rapidfuzz import process, fuzz
except ImportError:
    process = None
    fuzz = None

logger = logging.getLogger(__name__)

# Palabras/archivos a ignorar durante el escaneo para evitar lanzar desinstaladores o ayudas
SCAN_BLACKLIST_KEYWORDS = [
    "uninstall", "desinstalar", "desinstalador", "unins000",
    "help", "ayuda", "readme", "read me", "leeme", "léeme",
    "license", "licencia", "documentation", "documentación",
    "release notes", "notas de la versión", "acerca de"
]

# Sinónimos y apodos comunes en español para acelerar y enriquecer la búsqueda
DEFAULT_ALIASES = {
    "calculadora": ["calc", "calculator", "calculadora de windows"],
    "bloc de notas": ["notepad", "editor de texto", "notas"],
    "vscode": ["visual studio code", "code", "código", "editor de código"],
    "visual": ["visual studio code", "visual studio"],
    "chrome": ["google chrome", "navegador", "browser"],
    "edge": ["microsoft edge", "navegador edge"],
    "word": ["microsoft word", "winword"],
    "excel": ["microsoft excel"],
    "powerpoint": ["microsoft powerpoint"],
    "administrador de tareas": ["task manager", "taskmgr"],
    "consola": ["terminal", "cmd", "powershell", "símbolo del sistema"],
    "explorador": ["explorador de archivos", "carpetas", "mis archivos"],
}


class AppScannerService:
    """
    Gestiona el descubrimiento automático de programas instalados en el equipo,
    su almacenamiento en caché y la búsqueda aproximada (fuzzy matching).
    """

    def __init__(self, cache_file: Optional[Path] = None):
        self.cache_file = cache_file or Path("data/apps_cache.json")
        # Diccionario: nombre_legible -> ruta_o_shell_target
        self.apps: Dict[str, str] = {}
        self._cargar_o_escanear()

    def _cargar_o_escanear(self) -> None:
        """Carga el índice desde el archivo de caché o ejecuta un escaneo inicial."""
        if self.cache_file.exists():
            try:
                with open(self.cache_file, "r", encoding="utf-8") as f:
                    self.apps = json.load(f)
                logger.info("AppScannerService: Cargadas %d aplicaciones desde caché.", len(self.apps))
                return
            except Exception as e:
                logger.warning("Error leyendo caché de aplicaciones: %s. Re-escaneando...", e)

        # Si no existe el caché o falló la lectura, realizamos escaneo
        self.escanear_aplicaciones()

    def escanear_aplicaciones(self) -> Dict[str, str]:
        """
        Escanea el sistema operativo en busca de aplicaciones instaladas.
        En Windows:
          1. Accesos directos (.lnk) en Start Menu de usuario y de máquina.
          2. Aplicaciones UWP / Microsoft Store vía 'Get-StartApps' de PowerShell.
        """
        apps_detectadas: Dict[str, str] = {}

        if platform.system() == "Windows":
            # 1. Menú Inicio de Windows (.lnk)
            directorios_inicio = [
                os.path.join(os.environ.get("PROGRAMDATA", ""), r"Microsoft\Windows\Start Menu\Programs"),
                os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs"),
            ]

            for directorio in directorios_inicio:
                if not os.path.exists(directorio):
                    continue
                for root, _, files in os.walk(directorio):
                    for file in files:
                        if file.lower().endswith(".lnk"):
                            nombre = Path(file).stem.strip()
                            nombre_lower = nombre.lower()

                            # Filtrar desinstaladores, ayudas y licencias
                            if any(blacklisted in nombre_lower for blacklisted in SCAN_BLACKLIST_KEYWORDS):
                                continue

                            # Normalizar espacios duplicados
                            nombre_limpio = " ".join(nombre.split())
                            apps_detectadas[nombre_limpio] = os.path.join(root, file)

            # 2. Aplicaciones UWP / Modern Apps vía PowerShell
            try:
                ps_cmd = 'Get-StartApps | Select-Object Name, AppID | ConvertTo-Json -Compress'
                res = subprocess.run(
                    ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_cmd],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="ignore",
                    timeout=8
                )
                if res.stdout.strip():
                    data = json.loads(res.stdout)
                    if isinstance(data, dict):
                        data = [data]
                    for item in data:
                        name = item.get("Name", "").strip()
                        app_id = item.get("AppID", "").strip()
                        name_lower = name.lower()

                        if not name or not app_id:
                            continue
                        if any(blacklisted in name_lower for blacklisted in SCAN_BLACKLIST_KEYWORDS):
                            continue

                        # Si ya tenemos el acceso directo .lnk, lo preferimos; de lo contrario usamos shell:AppsFolder
                        if name not in apps_detectadas:
                            apps_detectadas[name] = f"shell:AppsFolder\\{app_id}"
            except Exception as e:
                logger.warning("No fue posible escanear apps UWP vía PowerShell: %s", e)

        else:
            # Soporte básico para Linux / macOS
            # En Linux /usr/share/applications/*.desktop
            desktop_dir = "/usr/share/applications"
            if os.path.exists(desktop_dir):
                for f in os.listdir(desktop_dir):
                    if f.endswith(".desktop"):
                        name = Path(f).stem
                        apps_detectadas[name] = name

        self.apps = apps_detectadas

        # Guardar en caché
        try:
            self.cache_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.cache_file, "w", encoding="utf-8") as f:
                json.dump(self.apps, f, ensure_ascii=False, indent=2)
            logger.info("AppScannerService: Guardadas %d aplicaciones en caché (%s).", len(self.apps), self.cache_file)
        except Exception as e:
            logger.error("No se pudo guardar el archivo de caché de aplicaciones: %s", e)

        return self.apps

    def buscar_programa(self, query: str, umbral_coincidencia: int = 60) -> Optional[Tuple[str, str]]:
        """
        Recibe una consulta en lenguaje natural (ej. 'abre la calculadora', 'visual', 'spotify')
        y localiza la mejor aplicación instalada por similitud fonética/difusa y alias.
        Retorna (nombre_app, target) o None si no encuentra una coincidencia suficiente.
        """
        if not self.apps:
            # Reintentar escaneo si el catálogo está vacío
            self.escanear_aplicaciones()
            if not self.apps:
                return None

        # 1. Limpiar stopwords comunes
        q = query.lower()
        for token in [
            "abre", "abrir", "inicia", "iniciar", "ejecuta", "ejecutar", "pon", "poner",
            "lanza", "lanzar", "el", "la", "los", "las", "un", "una", "programa", "aplicacion", "aplicación", "app"
        ]:
            # Reemplazar palabras completas
            q = (" " + q + " ").replace(" " + token + " ", " ").strip()

        q = q.strip()
        if not q:
            return None

        # 2. Comprobar si coincide exactamente (case-insensitive)
        for app_name, target in self.apps.items():
            if q == app_name.lower():
                return app_name, target

        # 3. Comprobar diccionario de ALIAS comunes
        alias_candidatos: List[str] = []
        for alias_key, alias_values in DEFAULT_ALIASES.items():
            if q == alias_key or q in alias_values or alias_key in q:
                alias_candidatos.append(alias_key)
                alias_candidatos.extend(alias_values)

        if alias_candidatos:
            # Si el alias apunta a nombres conocidos, buscamos coincidencias con esos nombres
            for cand in alias_candidatos:
                for app_name, target in self.apps.items():
                    if cand in app_name.lower():
                        return app_name, target

        # 4. Fuzzy Matching con RapidFuzz
        if process and fuzz:
            nombres = list(self.apps.keys())
            # Probar WRatio (Weighted Ratio) que funciona excelente con palabras desordenadas y subcadenas
            match = process.extractOne(q, nombres, scorer=fuzz.WRatio)
            if match:
                mejor_nombre, puntuacion, _ = match
                logger.debug("Fuzzy match: '%s' -> '%s' (score: %.1f)", q, mejor_nombre, puntuacion)
                if puntuacion >= umbral_coincidencia:
                    return mejor_nombre, self.apps[mejor_nombre]

        # 5. Fallback por contención de substring simple si rapidfuzz no está disponible o no superó umbral
        for app_name, target in self.apps.items():
            if q in app_name.lower():
                return app_name, target

        return None

    def ejecutar_programa(self, query: str) -> str:
        """
        Busca el programa solicitado y lo ejecuta en el sistema operativo.
        """
        coincidencia = self.buscar_programa(query)
        if not coincidencia:
            return f"No encontré ningún programa instalado que coincida con '{query}'."

        nombre_encontrado, target = coincidencia
        sistema = platform.system()

        try:
            if sistema == "Windows":
                # os.startfile maneja accesos directos (.lnk) y comandos shell:AppsFolder automáticamente
                os.startfile(target)
                return f"Abriendo {nombre_encontrado}."
            elif sistema == "Darwin":
                subprocess.run(["open", "-a", target], check=True)
                return f"Abriendo {nombre_encontrado}."
            else:
                subprocess.run([target], check=True, start_new_session=True)
                return f"Abriendo {nombre_encontrado}."
        except Exception as e:
            logger.error("Error al ejecutar '%s' (%s): %s", nombre_encontrado, target, e)
            return f"Error al intentar abrir {nombre_encontrado}: {str(e)}"
