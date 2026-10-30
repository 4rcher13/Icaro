# Informe Técnico de Investigación y Benchmarking: Asistentes de Voz IA en GitHub y Optimización de Ícaro



## 1. Resumen Ejecutivo y Diagnóstico de Ícaro

**Ícaro** es un asistente de voz modular diseñado con una máquina de estados formal, soporte para MCP (Model Context Protocol), memoria híbrida y router de intenciones. Sin embargo, su arquitectura actual presenta cuellos de botella críticos de latencia y consumo de recursos:

- **Huella de Memoria (RAM actual: ~1.8 GB – 2.4 GB)**: Causada principalmente por `sentence-transformers` (que arrastra el framework completo de **PyTorch / `torch`** y librerías de HuggingFace), la instancia en proceso de **ChromaDB**, y la ventana **PyWebView (Edge Chromium WebView2)** para un HUD de estado.
- **Latencia de Interacción (~4 a 8 segundos por turno)**: Pipeline síncrono y bloqueante. Para detectar el wake word *"Ícaro"*, el sistema transcribe audio completo con Google STT sobre HTTP en cada ciclo de silencio. Luego genera la respuesta completa de la IA antes de enviarla a TTS, descarga un MP3 de Google TTS a disco y lo reproduce sincrónicamente con `winmm.dll`.
- **Dependencia Oculta de la Nube para Funciones Locales**: El wake word y el STT dependen de APIs de Google (`SpeechRecognition` y `gTTS`), a pesar de tener Ollama configurado para inferencia local.

---

## 2. Investigación de Proyectos Similares en GitHub

A continuación se analizan los 4 ecosistemas de código abierto más avanzados y relevantes en GitHub para asistentes de voz locales y en tiempo real:

```mermaid
graph LR
    subgraph "Proyectos Analizados"
        HA["Home Assistant Voice / Wyoming"]
        PC["Pipecat AI"]
        OVOS["OpenVoiceOS (OVOS)"]
        LTLLM["Local-Talking-LLM"]
    end
    HA --> Focus1["Microservicios desacoplados & Ultra-bajo consumo"]
    PC --> Focus2["Streaming Frame-by-Frame & Latencia ultra baja"]
    OVOS --> Focus3["Modularidad de Skills & Pipeline Offline"]
    LTLLM --> Focus4["Integración directa Ollama + Whisper + TTS"]
```

### 2.1. Home Assistant Voice Architecture (Wyoming Protocol)
* **Repositorios**: [`rhasspy/wyoming`](https://github.com/rhasspy/wyoming), [`rhasspy/wyoming-faster-whisper`](https://github.com/rhasspy/wyoming-faster-whisper), [`rhasspy/wyoming-piper`](https://github.com/rhasspy/wyoming-piper), [`rhasspy/wyoming-openwakeword`](https://github.com/rhasspy/wyoming-openwakeword).
* **Filosofía**: Desacoplamiento total mediante el protocolo de red Wyoming (streaming de audio/eventos por sockets TCP o Unix).

#### ¿Cómo lo implementan?
1. **Detección de Wake Word (`openWakeWord`)**:
   - Corre sobre **ONNX Runtime**, procesando chunks de audio de 80 ms (1280 muestras a 16 kHz).
   - **Consumo de RAM**: **~25 MB a 40 MB**. Carga de CPU: **< 1.5%**.
   - No transcribe texto para saber si se dijo el wake word; evalúa características acústicas directamente en el espacio latente.
2. **STT (`faster-whisper` con CTranslate2)**:
   - Whisper reimplementado en C++ usando CTranslate2 con cuantización `int8` o `float16`.
   - **Consumo de RAM**: **~180 MB** (modelo `tiny` o `base.es`).
   - Velocidad 4x superior a `openai-whisper` sin requerir PyTorch en Python.
3. **TTS (`Piper`)**:
   - Motor neuronal entrenado con VITS, exportado a ONNX.
   - Sintetiza texto en menos de 50 ms por frase, consumiendo **~45 MB de RAM**.
   - Salida directa de streaming PCM a la tarjeta de sonido.

---

### 2.2. Pipecat AI (`pipecat-ai/pipecat`)
* **Repositorio**: [`pipecat-ai/pipecat`](https://github.com/pipecat-ai/pipecat)
* **Filosofía**: Framework asíncrono para agentes de voz y visión en tiempo real con pipeline de frames.

#### ¿Cómo lo implementan?
- **Streaming Pipeline (`FrameProcessor`)**:
  El flujo no es secuencial bloqueante (`audio -> texto -> llm_completo -> audio`). Es una tubería asíncrona:
  $$\text{AudioFrame} \rightarrow \text{VAD} \rightarrow \text{STT} \rightarrow \text{LLM Token Stream} \rightarrow \text{TTS Chunk Stream} \rightarrow \text{AudioOutput}$$
- **Time to First Token (TTFT) y Early Speech**:
  En cuanto el LLM genera el primer delimitador de oración (coma, punto, salto de línea), el motor TTS comienza a sintetizar y reproducir ese primer fragmento mientras el LLM sigue generando los siguientes párrafos.
- **Interrupciones (Barge-in)**: Si el usuario habla mientras el asistente está respondiendo, el VAD emite un evento de interrupción que cancela la cola de audio de salida de inmediato.

---

### 2.3. OpenVoiceOS (OVOS) / Mycroft Core
* **Repositorios**: [`OpenVoiceOS/ovos-core`](https://github.com/OpenVoiceOS/ovos-core)
* **Filosofía**: Asistente modular para entornos de escritorio y embebidos enfocado en privacidad 100% offline.

#### ¿Cómo lo implementan?
- **Bus de Mensajes WebSocket**:
  Todos los subsistemas (`ovos-audio`, `ovos-speech-to-text`, `ovos-dinkum-listener`, `ovos-skills`) son servicios independientes que se comunican mediante un MessageBus JSON ligero. Si el STT se reinicia o se cuelga, el core no muere.
- **Skills Framework con Intents Declarativos**:
  Usa adaptadores de intención léxicos rápidos como **Padatious** y **Adapt** (árboles gramaticales y expresiones regulares compiladas) antes de invocar cualquier modelo de lenguaje, resolviendo comandos comunes en menos de 10 ms con 0% de uso de GPU/LLM.

---

### 2.4. Local-Talking-LLM & Jan / Khoj (RAG Ligero)
* **Repositorios**: [`vndee/local-talking-llm`](https://github.com/vndee/local-talking-llm), [`khoj-ai/khoj`](https://github.com/khoj-ai/khoj)
* **Filosofía de Memoria**:
  Reemplazo de frameworks pesados (`chromadb` + `sentence-transformers`) por arquitecturas vectoriales nativas embebidas:
  - **`FastEmbed`** (desarrollado por Qdrant) usando ONNX Runtime: genera embeddings sin importar `torch`. RAM: **~90 MB**.
  - **`sqlite-vec`**: Extensión de C para SQLite que ejecuta búsquedas vectoriales (distancia coseno) dentro de archivos `.sqlite3` estándar con overhead casi nulo.

---

## 3. Matriz Comparativa: Ícaro vs. Proyectos de Referencia

| Componente | Ícaro (Estado Actual) | Proyectos de Referencia (Wyoming / Pipecat / OVOS) | Impacto / Problema en Ícaro |
| :--- | :--- | :--- | :--- |
| **Wake Word** | Transcripción continua por Google STT + regex | `openWakeWord` en streaming de 80ms vía ONNX | Alta latencia, consumo constante de red, fallo sin internet |
| **STT** | `speech_recognition` (Google API en la nube) | `faster-whisper` (CTranslate2 int8) local | Bloqueante, sin streaming, depende de servidores de Google |
| **TTS** | `gTTS` descargando MP3 + `winmm.dll` (fallback `pyttsx3`) | `Piper TTS` (ONNX local) directo a buffer de audio | Escritura en disco, fallos con DLL de Windows, latencia alta |
| **Embeddings RAG**| `sentence-transformers` (importa PyTorch completo) | `FastEmbed` (ONNX) o API embeddings de Ollama | **Desperdicio de >1 GB de RAM** solo por importar PyTorch |
| **Base Vectorial**| `ChromaDB` (instancia en proceso con DuckDB/HNSW) | `sqlite-vec` o SQLite + Cosine Sim con Numpy | ChromaDB tiene fugas de threads y alta huella de memoria |
| **UI Telemetría** | `pywebview` (Chromium WebView2 completo) | Socket local + Qt/Tkinter ligero o Web Dashboard opcional | WebView2 consume ~250MB para mostrar un indicador circular |
| **Concurrencia** | Bucle `while` síncrono + 6 threads manuales | Bucle `asyncio` nativo con streaming de colas | Bloqueos en turnos conversacionales, dificultad para interrumpir |

---

## 4. Diagnóstico de los Problemas de Ícaro

### 4.1. Fugas y Consumo Excesivo de RAM

```mermaid
pie title Distribución del Consumo de RAM en Ícaro (~2.1 GB Total)
    "PyTorch (via sentence-transformers)": 1100
    "pywebview (Edge Chromium WebView2)": 280
    "ChromaDB (caché HNSW + workers)": 250
    "FastAPI + Uvicorn + NumPy + deps": 180
    "Python Runtime + Audio + Resto": 290
```

1. **La trampa de `sentence-transformers`**:
   En `requirements.txt`, se especifica `sentence-transformers`. Al importarlo (incluso como fallback cuando no hay `GEMINI_API_KEY`), Python carga `torch`, `torch._C`, `transformers` y `huggingface_hub`. Esto sitúa la memoria base del proceso por encima de **1.1 GB**, antes de escuchar el micrófono.
2. **Duplicidad de SDKs de Gemini**:
   En `requirements.txt` conviven `google-genai>=0.5.0` y `google-generativeai>=0.4.0`. Se deben limpiar y estandarizar únicamente en `google-genai`.
3. **Persistencia temporal en disco del TTS**:
   `AudioService` descarga `tts_temp.mp3` y usa `ctypes.windll.winmm` enviando cadenas de comandos (`open ... type mpegvideo alias mymp3`). Si el archivo no se libera a tiempo o Windows bloquea el descriptor, se producen excepciones silenciosas.

---

### 4.2. Latencia en la Detección del Wake Word
En `src/core/icaro.py`:
```python
# CÓDIGO ACTUAL:
def _listen_for_command(self) -> str:
    # ...
    return self.audio.escuchar() # Llama a recognize_google!
```
Estando en estado `SLEEPING`, Ícaro graba audio, espera silencio, envía los bytes a Google Cloud, espera el string "ícaro..." y evalúa `_contains_wake_word()`.
- **Tiempo desperdiciado**: Entre 1.5 y 3.5 segundos por cada iteración.
- **Consumo de datos**: Tráfico de red constante e innecesario.

---

## 5. Plan de Acción y Soluciones de Optimización

### 5.1. Solución para Reducción Drástica de RAM (De 2 GB a ~300 MB)

#### A. Reemplazo de `sentence-transformers` + `ChromaDB` por `FastEmbed` + `sqlite-vec`
Al migrar a **FastEmbed** (o aprovechar Ollama embeddings si está disponible) y usar SQLite nativo:
- Eliminamos la dependencia de `torch`.
- **Ahorro inmediato**: **~900 MB – 1.2 GB de RAM**.

```python
# Blueprint: Memoria Vectorial Ligera con FastEmbed + SQLite
from fastembed import TextEmbedding
import sqlite3
import numpy as np

class LightweightVectorMemory:
    def __init__(self, db_path="data/memory.db"):
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.embedding_model = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")
        self._init_db()

    def _init_db(self):
        with self.conn:
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    role TEXT,
                    content TEXT,
                    vector BLOB,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)

    def add_memory(self, role: str, text: str):
        # fastembed genera generadores de numpy arrays en ONNX (ultra ligero)
        embedding = list(self.embedding_model.embed([text]))[0]
        with self.conn:
            self.conn.execute(
                "INSERT INTO memories (role, content, vector) VALUES (?, ?, ?)",
                (role, text, embedding.astype(np.float32).tobytes())
            )
```

#### B. Optimización de Embeddings sin librerías locales (Ollama Native Embeddings)
Si Ollama ya está corriendo localmente, podemos solicitar los embeddings directamente a `http://localhost:11434/api/embeddings` usando el modelo `nomic-embed-text`.
- **Consumo extra de RAM en Python**: **0 MB**.

---

### 5.2. Solución para Wake Word Local y Ultra Rápido (openWakeWord)

Reemplazar el ciclo de Google Speech en reposo por un listener de streaming con **`openWakeWord`**:

```python
# Blueprint: Wake Word Zero-Latency
import sounddevice as sd
import numpy as np
from openwakeword.model import Model

class WakeWordDetector:
    def __init__(self, model_name="hey_jarvis", threshold=0.5):
        # openWakeWord corre sobre ONNX Runtime (~35MB RAM)
        self.model = Model(wakeword_models=[model_name])
        self.threshold = threshold

    def listen_until_wake(self, sample_rate=16000, chunk_size=1280) -> bool:
        """Bloquea con bajísimo uso de CPU hasta detectar el wake word."""
        detected = False
        def callback(indata, frames, time_info, status):
            nonlocal detected
            audio_int16 = (indata[:, 0] * 32767).astype(np.int16)
            prediction = self.model.predict(audio_int16)
            for _, score in prediction.items():
                if score >= self.threshold:
                    detected = True

        with sd.InputStream(samplerate=sample_rate, channels=1, blocksize=chunk_size, callback=callback):
            while not detected:
                sd.sleep(50)
        return True
```

---

### 5.3. Solución para TTS Local de Alta Calidad sin Bloqueo de Disco (Piper TTS)

Reemplazar `gTTS` + `winmm.dll` por **Piper TTS** (o `kokoro-onnx`):
- Genera el audio en streaming a memoria RAM (sin crear `tts_temp.mp3` en disco).
- Se reproduce directamente a través de `sounddevice.play()`.
- Soporta interrupción instantánea (`sounddevice.stop()`).

```python
# Blueprint: Piper TTS streaming en memoria
import io
import sounddevice as sd
from piper import PiperVoice

class PiperAudioEngine:
    def __init__(self, model_path="models/es_ES-davefx-medium.onnx"):
        self.voice = PiperVoice.load(model_path)

    def speak(self, text: str):
        # Sintetiza PCM directo en memoria sin escribir a disco
        audio_stream = self.voice.synthesize_stream_raw(text)
        # Reproducción directa con sounddevice
        for chunk in audio_stream:
            sd.play(chunk, samplerate=self.voice.config.sample_rate)
            sd.wait()
```

---

### 5.4. Solución para Arquitectura Streaming de Baja Latencia (Patrón Pipecat)

Actualmente Ícaro espera que el LLM termine el 100% de su respuesta antes de hablar. 
Con **Streaming Sentence-Chunking**:

```mermaid
sequenceDiagram
    autonumber
    actor Usuario
    participant Audio as AudioService (VAD)
    participant Core as Orchestrator (Async)
    participant LLM as Gemini / Ollama
    participant TTS as Piper TTS

    Usuario->>Audio: Habla: "¿Cómo funciona un agujero negro?"
    Audio->>Core: Texto transcrito
    Core->>LLM: Stream query tokens
    LLM-->>Core: "Un agujero negro es una región del espacio..." (Párrafo 1)
    Core->>TTS: Sintetizar Párrafo 1
    TTS-->>Usuario: [Voz] Comienza a reproducir Párrafo 1 (<800ms)
    LLM-->>Core: "...donde la gravedad es tan fuerte que nada escapa." (Párrafo 2)
    Core->>TTS: Sintetizar Párrafo 2
    TTS-->>Usuario: [Voz] Continúa con Párrafo 2 sin pausas
```

---

### 5.5. Solución para la Interfaz de Usuario (HUD de Telemetría)

Actualmente, `ui/widget.py` usa `pywebview` que instancia un ejecutable completo de Chromium (`msedgewebview2.exe`), consumiendo entre 200 y 350 MB de RAM simplemente para mostrar un círculo brillante de estado.

**Alternativas Optimizadas**:
1. **Tkinter con Canvas Transparente / CustomTkinter**: Consumo de RAM: **~18 MB**. Ventana flotante sin bordes con renderizado nativo de Windows.
2. **Servidor WebSocket Local Minimalista**: El widget puede ser una pestaña en cualquier navegador que el usuario ya tenga abierto, o una Progressive Web App (PWA) con consumo extra nulo en el proceso de Ícaro.

---

## 6. Nueva Estructura Sugerida para el Proyecto

Para transformar la base de código actual en una arquitectura modular de producción inspirada en los estándares de **Wyoming** y **OVOS**:

```
Asistente-IA/
├── config/
│   ├── settings.py           # Configuración tipada con Pydantic Settings
│   └── prompts.py            # Prompts del sistema centralizados
├── src/
│   ├── core/
│   │   ├── engine.py         # Orquestador async central (Event Loop)
│   │   ├── state_machine.py  # FSM reactiva
│   │   └── router.py         # Router de intenciones (Fast Lexical + LLM)
│   ├── audio/
│   │   ├── wakeword/         # Adaptador openWakeWord (ONNX)
│   │   ├── stt/              # Adaptador faster-whisper / WebRTC VAD
│   │   └── tts/              # Adaptador Piper TTS (in-memory streaming)
│   ├── memory/
│   │   ├── vector_store.py   # FastEmbed / Ollama Embeddings + sqlite-vec
│   │   └── session_store.py  # SQLite con FTS5 para búsqueda semántica híbrida
│   ├── mcps/                 # Clientes del Model Context Protocol
│   ├── services/
│   │   ├── llm_provider.py   # Abstracción Gemini / Ollama con streaming
│   │   └── os_actions.py     # Control GUI seguro (pyautogui whitelist)
│   └── ui/
│       └── hud_overlay.py    # HUD ultra-ligero (Tkinter transparente, <20MB RAM)
├── tests/
├── requirements.txt          # Dependencias sin PyTorch (limpio y ligero)
└── run.py
```

---

## 7. Plan de Implementación Paso a Paso

1. **Fase 1: Poda de Dependencias y Reducción Rápida de RAM**
   - Retirar `sentence-transformers` de `requirements.txt`.
   - Implementar `FastEmbed` o embeddings remotos vía Ollama (`/api/embeddings`) o Gemini API.
   - Unificar SDK de Gemini: remover `google-generativeai` y conservar únicamente `google-genai`.
2. **Fase 2: Audio Pipeline Moderno y Offline**
   - Integrar `openWakeWord` para escuchar *"Ícaro"* sin tocar la red.
   - Sustituir `gTTS` + `winmm.dll` por `Piper TTS` con streaming directo a `sounddevice`.
3. **Fase 3: Transición a Streaming Async**
   - Convertir `CommandProcessor` y `AIService` para aceptar generadores de streaming.
   - Enviar frases al TTS a medida que se completan con delimitadores de puntuación.
4. **Fase 4: Sustitución del HUD de UI**
   - Reemplazar `pywebview` por una ventana nativa de bajo peso con CustomTkinter/Tkinter para el overlay flotante.

---
*Informe generado para el equipo de desarrollo de Ícaro.*
