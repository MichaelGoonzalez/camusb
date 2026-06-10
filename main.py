"""
main.py — AndroidCam
Punto de entrada. Ejecutar con: python main.py
"""

import sys
import os

# Verificar Python 3.10+
if sys.version_info < (3, 10):
    print("AndroidCam requiere Python 3.10 o superior.")
    sys.exit(1)

# Verificar dependencias antes de abrir UI
def check_deps():
    missing = []
    try:
        import cv2
    except ImportError:
        missing.append("opencv-python")
    try:
        from PIL import Image
    except ImportError:
        missing.append("Pillow")
    try:
        import numpy
    except ImportError:
        missing.append("numpy")

    if missing:
        print("Faltan dependencias. Instala con:")
        print(f"  pip install {' '.join(missing)}")
        print("\n(pyvirtualcam es opcional, solo para cámara virtual)")
        sys.exit(1)

check_deps()

from ui.app import main
main()
