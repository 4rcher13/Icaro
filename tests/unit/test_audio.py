import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from src.services.audio_service import AUDIO_INIT_OK, AUDIO_READ_STOPPED, AudioService


class TestAudio(unittest.TestCase):
    @patch("src.services.audio_service.sr.Recognizer")
    def setUp(self, mock_recognizer):
        self.mock_mic = MagicMock()
        self.audio = AudioService(microphone=self.mock_mic)

    def test_tts_queue_initialized(self):
        """El worker TTS debe arrancar con una cola activa."""
        self.assertIsNotNone(self.audio._tts_queue)
        self.assertTrue(self.audio._tts_worker_thread.is_alive())

    @patch("src.services.audio_service.pyttsx3.init")
    def test_find_voice_id(self, mock_pyttsx3_init):
        mock_engine = MagicMock()
        mock_engine.getProperty.return_value = [MagicMock(id="v1", name="Spanish")]
        mock_pyttsx3_init.return_value = mock_engine
        voice_id = self.audio._find_voice_id()
        self.assertEqual(voice_id, "v1")

    def test_hablar_sin_texto(self):
        self.audio.hablar("")  # No debe lanzar excepción

    @patch("src.services.audio_service.SD_AVAILABLE", False)
    def test_escuchar_legacy_unknown_value(self):
        import speech_recognition as sr

        self.audio.recognizer.recognize_google.side_effect = sr.UnknownValueError()
        res = self.audio.escuchar(timeout_silencio=0.1, limite_segundos=1)
        self.assertEqual(res, "")

    @patch("src.services.audio_service.SD_AVAILABLE", False)
    def test_escuchar_legacy_request_error(self):
        import speech_recognition as sr

        self.audio.recognizer.recognize_google.side_effect = sr.RequestError("API no disponible")
        res = self.audio.escuchar(timeout_silencio=0.1, limite_segundos=1)
        self.assertEqual(res, "")

    @patch("src.services.audio_service.SD_AVAILABLE", False)
    def test_escuchar_legacy_oserror_permisos(self):
        """Simula fallo de hardware; debe degradarse sin excepción al caller."""
        self.audio.microphone.__enter__ = MagicMock(side_effect=OSError("Dispositivo no encontrado"))
        res = self.audio.escuchar(timeout_silencio=0.1, limite_segundos=1)
        self.assertIsInstance(res, str)

    @patch("src.services.audio_service.SD_AVAILABLE", False)
    def test_escuchar_compat_limite_segundo(self):
        """Alias legado limite_segundo sigue funcionando."""
        self.audio.recognizer.listen = MagicMock(side_effect=Exception("stop"))
        res = self.audio.escuchar(timeout_silencio=0.1, limite_segundo=1)
        self.assertEqual(res, "")

    @patch("src.services.audio_service.DLL_AVAILABLE", True)
    @patch("src.services.audio_service._dll")
    def test_escuchar_wasapi_stops_once_on_normal_exit(self, mock_dll):
        """Al terminar normalmente, WASAPI debe detenerse exactamente una vez."""
        mock_dll.IcaroAudio_Start.return_value = AUDIO_INIT_OK
        mock_dll.IcaroAudio_Read.return_value = AUDIO_READ_STOPPED
        mock_dll.IcaroAudio_GetDeviceName.return_value = "mock-mic"
        self.audio.silero_vad = MagicMock()

        res = self.audio.escuchar_wasapi(timeout_silencio=0.1, limite_segundos=1)

        self.assertEqual(res, "")
        mock_dll.IcaroAudio_Stop.assert_called_once()

    @unittest.skipUnless(sys.platform == "win32", "run.bat solo se ejecuta en Windows")
    def test_run_bat_continues_and_removes_stale_dll_on_compile_failure(self):
        """Si falla compile_audio.bat, run.bat borra la DLL obsoleta y continúa."""
        repo_root = Path(__file__).resolve().parent.parent.parent
        run_bat = (repo_root / "run.bat").read_text(encoding="utf-8")
        # Ejecutar solo el bloque inicial de compilación y fallback antes de lanzar UI/app.
        marker = ":: ── Lanzar widget UI"
        self.assertIn(marker, run_bat)
        compile_block = run_bat.split(marker, 1)[0]

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_root = Path(tmpdir)
            audio_dir = tmp_root / "src" / "audio"
            audio_dir.mkdir(parents=True)

            stale_dll = audio_dir / "icaro_audio.dll"
            stale_dll.write_bytes(b"stale")

            fake_compile = audio_dir / "compile_audio.bat"
            fake_compile.write_text("@echo off\nexit /b 1\n", encoding="utf-8")

            harness = tmp_root / "test_run.bat"
            harness.write_text(compile_block + "\necho CONTINUED\nexit /b 0\n", encoding="utf-8")

            result = subprocess.run(
                ["cmd.exe", "/c", str(harness)],
                cwd=str(tmp_root),
                capture_output=True,
                text=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, msg=result.stderr + result.stdout)
            self.assertFalse(stale_dll.exists(), "La DLL obsoleta debe eliminarse si falla la compilación.")
            self.assertIn("Continuando con el backend de audio en Python", result.stdout)
            self.assertIn("CONTINUED", result.stdout)

    @unittest.skipUnless(sys.platform == "win32", "run.bat solo se ejecuta en Windows")
    def test_run_bat_exits_when_stale_dll_cannot_be_removed(self):
        """Si falla compile_audio.bat y la DLL obsoleta sigue en uso, run.bat debe abortar."""
        repo_root = Path(__file__).resolve().parent.parent.parent
        run_bat = (repo_root / "run.bat").read_text(encoding="utf-8")
        marker = ":: ── Lanzar widget UI"
        self.assertIn(marker, run_bat)
        compile_block = run_bat.split(marker, 1)[0]

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_root = Path(tmpdir)
            audio_dir = tmp_root / "src" / "audio"
            audio_dir.mkdir(parents=True)

            stale_dll = audio_dir / "icaro_audio.dll"
            stale_dll.write_bytes(b"stale")

            fake_compile = audio_dir / "compile_audio.bat"
            fake_compile.write_text("@echo off\nexit /b 1\n", encoding="utf-8")

            harness = tmp_root / "test_run.bat"
            harness.write_text(compile_block + "\necho CONTINUED\nexit /b 0\n", encoding="utf-8")

            # Mantener la DLL abierta bloquea su eliminación en Windows (sin FILE_SHARE_DELETE).
            with open(stale_dll, "rb"):
                result = subprocess.run(
                    ["cmd.exe", "/c", "call", str(harness)],
                    cwd=str(tmp_root),
                    capture_output=True,
                    text=True,
                    check=False,
                )

            self.assertNotEqual(result.returncode, 0, msg=result.stderr + result.stdout)
            self.assertTrue(stale_dll.exists())
            self.assertIn("No se pudo eliminar icaro_audio.dll obsoleta", result.stdout)
            self.assertNotIn("CONTINUED", result.stdout)


if __name__ == "__main__":
    unittest.main()
