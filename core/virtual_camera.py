"""
virtual_camera.py
Expone los frames recibidos como una cámara virtual en Windows.
Usa pyvirtualcam con el backend OBS (que instala su driver virtual gratis).

REQUISITO: pip install pyvirtualcam
El backend de Windows requiere OBS Studio instalado (que trae obs-virtualcam).
Si el usuario no tiene OBS, se muestra una guía de instalación.
"""

import threading
import numpy as np
import cv2
from typing import Optional, Callable


VIRTUAL_CAM_WIDTH = 1280
VIRTUAL_CAM_HEIGHT = 720
VIRTUAL_CAM_FPS = 30


def _try_import_pyvirtualcam():
    try:
        import pyvirtualcam
        return pyvirtualcam
    except ImportError:
        return None


class VirtualCamera:
    """
    Wrapper sobre pyvirtualcam.
    Recibe frames BGR (numpy) y los publica como cámara virtual.
    """

    def __init__(self):
        self._pvc = _try_import_pyvirtualcam()
        self._cam = None
        self._active = False
        self._lock = threading.Lock()
        self._status_callback: Optional[Callable] = None

    def on_status(self, callback: Callable):
        self._status_callback = callback

    def _status(self, msg: str):
        if self._status_callback:
            self._status_callback(msg)

    @property
    def available(self) -> bool:
        return self._pvc is not None

    @property
    def active(self) -> bool:
        return self._active

    def start(self, width: int = VIRTUAL_CAM_WIDTH,
              height: int = VIRTUAL_CAM_HEIGHT,
              fps: int = VIRTUAL_CAM_FPS) -> bool:
        if not self.available:
            self._status(
                "❌ pyvirtualcam no instalado. Ejecuta:\n"
                "   pip install pyvirtualcam\n"
                "Y luego instala OBS Studio (gratis) para el driver virtual."
            )
            return False

        if self._active:
            return True

        try:
            self._cam = self._pvc.Camera(
                width=width,
                height=height,
                fps=fps,
                backend="obs"   # OBS Virtual Camera (gratis, viene con OBS)
            )
            self._active = True
            self._status(f"📹 Cámara virtual activa → \"{self._cam.device}\"")
            return True
        except Exception as e:
            self._status(
                f"❌ No se pudo activar cámara virtual: {e}\n"
                "Asegúrate de tener OBS Studio instalado y haber iniciado\n"
                "OBS Virtual Camera al menos una vez."
            )
            return False

    def send_frame(self, frame_bgr: np.ndarray):
        """
        Recibe un frame BGR (OpenCV) y lo publica en la cámara virtual.
        Hace resize automático si las dimensiones no coinciden.
        """
        if not self._active or self._cam is None:
            return

        with self._lock:
            try:
                h, w = frame_bgr.shape[:2]
                target_w = self._cam.width
                target_h = self._cam.height

                if w != target_w or h != target_h:
                    frame_bgr = cv2.resize(frame_bgr, (target_w, target_h))

                # pyvirtualcam espera RGB
                frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
                self._cam.send(frame_rgb)
                self._cam.sleep_until_next_frame()
            except Exception:
                pass

    def stop(self):
        if self._cam:
            try:
                self._cam.close()
            except Exception:
                pass
        self._cam = None
        self._active = False
        self._status("Cámara virtual desactivada.")

    def get_device_name(self) -> str:
        if self._cam:
            return str(self._cam.device)
        return "—"
