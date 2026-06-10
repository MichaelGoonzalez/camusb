"""
connection.py
Maneja la conexión con el celular via ADB (USB) o WiFi directa.
Produce frames en formato numpy array (BGR) listos para mostrar/enviar.
"""

import threading
import subprocess
import urllib.request
import numpy as np
import cv2
import time
import socket
from typing import Callable, Optional


DEFAULT_PORT = 8080
ADB_FORWARD_PORT = 8080


def _is_adb_available() -> bool:
    try:
        result = subprocess.run(
            ["adb", "version"],
            capture_output=True, timeout=3
        )
        return result.returncode == 0
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


def _get_adb_devices() -> list[str]:
    try:
        result = subprocess.run(
            ["adb", "devices"],
            capture_output=True, text=True, timeout=5
        )
        lines = result.stdout.strip().split("\n")[1:]
        return [
            line.split("\t")[0]
            for line in lines
            if "\tdevice" in line
        ]
    except Exception:
        return []


def _setup_adb_forward(port: int = ADB_FORWARD_PORT) -> bool:
    try:
        result = subprocess.run(
            ["adb", "forward", f"tcp:{port}", f"tcp:{port}"],
            capture_output=True, timeout=5
        )
        return result.returncode == 0
    except Exception:
        return False


def _remove_adb_forward(port: int = ADB_FORWARD_PORT):
    try:
        subprocess.run(
            ["adb", "forward", "--remove", f"tcp:{port}"],
            capture_output=True, timeout=3
        )
    except Exception:
        pass


def _test_url(url: str, timeout: float = 3.0) -> bool:
    try:
        req = urllib.request.urlopen(url, timeout=timeout)
        req.close()
        return True
    except Exception:
        return False


def _parse_mjpeg_stream(stream, on_frame: Callable, stop_event: threading.Event):
    """
    Lee un stream MJPEG boundary-by-boundary y llama on_frame(frame_bgr)
    por cada frame decodificado.
    """
    buffer = b""
    while not stop_event.is_set():
        try:
            chunk = stream.read(8192)
            if not chunk:
                break
            buffer += chunk
            while True:
                start = buffer.find(b'\xff\xd8')
                end = buffer.find(b'\xff\xd9')
                if start == -1 or end == -1 or end < start:
                    break
                jpg_data = buffer[start:end + 2]
                buffer = buffer[end + 2:]
                arr = np.frombuffer(jpg_data, dtype=np.uint8)
                frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
                if frame is not None:
                    on_frame(frame)
        except Exception:
            break


class CameraConnection:
    """
    Gestiona la conexión con IP Webcam (Android).
    Modo USB: usa ADB forward para tunelizar localhost → celular.
    Modo WiFi: conecta directo a la IP del celular en la red local.
    """

    def __init__(self):
        self.mode: str = "usb"           # "usb" | "wifi"
        self.wifi_ip: str = ""
        self.port: int = DEFAULT_PORT
        self.stream_url: str = ""

        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._frame_callback: Optional[Callable] = None
        self._status_callback: Optional[Callable] = None

        self.connected: bool = False
        self.fps_real: float = 0.0
        self._frame_count: int = 0
        self._fps_time: float = 0.0

    # ── Callbacks ─────────────────────────────────────────────────────────────

    def on_frame(self, callback: Callable):
        """Registra función que recibe cada frame (numpy BGR)."""
        self._frame_callback = callback

    def on_status(self, callback: Callable):
        """Registra función que recibe mensajes de estado (str)."""
        self._status_callback = callback

    def _status(self, msg: str):
        if self._status_callback:
            self._status_callback(msg)

    # ── Detección ──────────────────────────────────────────────────────────────

    def detect_usb(self) -> dict:
        """
        Detecta si hay un celular conectado por USB con ADB.
        Retorna {"available": bool, "devices": list[str], "adb_found": bool}
        """
        adb_ok = _is_adb_available()
        devices = _get_adb_devices() if adb_ok else []
        return {
            "available": adb_ok and len(devices) > 0,
            "devices": devices,
            "adb_found": adb_ok,
        }

    def detect_wifi(self, ip: str) -> bool:
        """Verifica si la IP responde con IP Webcam."""
        url = f"http://{ip}:{self.port}/video"
        return _test_url(url, timeout=2.0)

    # ── Conexión ───────────────────────────────────────────────────────────────

    def connect(self, mode: str, wifi_ip: str = "") -> bool:
        if self.connected:
            self.disconnect()

        self.mode = mode
        self.wifi_ip = wifi_ip
        self._stop_event.clear()

        if mode == "usb":
            return self._connect_usb()
        elif mode == "wifi":
            return self._connect_wifi()
        return False

    def _connect_usb(self) -> bool:
        self._status("Verificando ADB...")

        det = self.detect_usb()
        if not det["adb_found"]:
            self._status("❌ ADB no encontrado. Instala Android Platform Tools.")
            return False
        if not det["available"]:
            self._status("❌ Sin celular detectado. Conecta el USB y activa USB Debug.")
            return False

        self._status(f"📱 Celular detectado: {det['devices'][0]}")
        self._status("Configurando ADB port-forward...")

        if not _setup_adb_forward(self.port):
            self._status("❌ No se pudo configurar ADB forward.")
            return False

        self.stream_url = f"http://localhost:{self.port}/video"
        self._status("Esperando IP Webcam en el celular...")

        # Esperar máximo 8 segundos a que la app responda
        for _ in range(16):
            if _test_url(self.stream_url, 0.5):
                break
            time.sleep(0.5)
        else:
            self._status("❌ IP Webcam no responde. Abre la app y presiona 'Start server'.")
            return False

        return self._start_stream()

    def _connect_wifi(self) -> bool:
        if not self.wifi_ip:
            self._status("❌ Ingresa la IP del celular.")
            return False

        self.stream_url = f"http://{self.wifi_ip}:{self.port}/video"
        self._status(f"Conectando a {self.wifi_ip}:{self.port}...")

        if not _test_url(self.stream_url, 3.0):
            self._status("❌ No se pudo conectar. Verifica IP y que IP Webcam esté activo.")
            return False

        return self._start_stream()

    def _start_stream(self) -> bool:
        try:
            stream = urllib.request.urlopen(self.stream_url, timeout=5)
        except Exception as e:
            self._status(f"❌ Error abriendo stream: {e}")
            return False

        self.connected = True
        self._fps_time = time.time()
        self._frame_count = 0
        self._status("✅ Conectado. Recibiendo video...")

        def run():
            def handle_frame(frame):
                # Calcular FPS real
                self._frame_count += 1
                now = time.time()
                elapsed = now - self._fps_time
                if elapsed >= 1.0:
                    self.fps_real = self._frame_count / elapsed
                    self._frame_count = 0
                    self._fps_time = now

                if self._frame_callback:
                    self._frame_callback(frame)

            _parse_mjpeg_stream(stream, handle_frame, self._stop_event)

            # Stream terminó
            self.connected = False
            if self.mode == "usb":
                _remove_adb_forward(self.port)
            if not self._stop_event.is_set():
                self._status("⚠️ Conexión perdida.")

        self._thread = threading.Thread(target=run, daemon=True)
        self._thread.start()
        return True

    def disconnect(self):
        self._stop_event.set()
        self.connected = False
        if self.mode == "usb":
            _remove_adb_forward(self.port)
        if self._thread:
            self._thread.join(timeout=2)
        self._status("Desconectado.")
