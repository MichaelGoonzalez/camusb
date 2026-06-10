# AndroidCam

Usa la cámara de tu Android como cámara externa en Windows — sin pagar.

---

## Requisitos previos

### En el celular
1. Instala **IP Webcam** desde Play Store (gratis)
2. Abre la app → baja hasta **"Start server"** → tócalo

### En Windows
- Python 3.10+
- Android Platform Tools (para conexión USB)

---

## Instalación

```bash
# 1. Instalar dependencias Python
pip install -r requirements.txt

# 2. Ejecutar
python main.py
```

---

## Conexión USB

1. Conecta el celular por USB
2. Activa **USB Debugging**:
   - Ajustes → Acerca del teléfono → toca 7 veces "Número de compilación"
   - Ajustes → Opciones de desarrollador → USB Debugging ✓
3. En la app: clic **"Conectar por USB"**
4. Asegúrate de que IP Webcam esté corriendo en el celular

### Instalar ADB (Android Platform Tools)
Si ADB no está instalado:
- Descarga desde: https://developer.android.com/tools/releases/platform-tools
- Extrae la carpeta y agrega la ruta al PATH de Windows

---

## Conexión WiFi

1. El PC y el celular deben estar en la misma red WiFi
2. En IP Webcam verás la IP mostrada (ej: `192.168.1.105:8080`)
3. Escribe esa IP en el campo y conecta

---

## Cámara virtual (para Meet, Zoom, Teams...)

Para usar el video del celular como cámara en videollamadas:

1. Instala **OBS Studio** (gratis): https://obsproject.com
2. Instala pyvirtualcam:
   ```bash
   pip install pyvirtualcam
   ```
3. En AndroidCam: activa **"Activar cámara virtual"**
4. En Meet/Zoom: selecciona **"OBS Virtual Camera"**

---

## Estructura del proyecto

```
androidcam/
├── main.py              ← Punto de entrada
├── requirements.txt
├── core/
│   ├── connection.py    ← Stream MJPEG via ADB o WiFi
│   └── virtual_camera.py ← Cámara virtual (pyvirtualcam)
└── ui/
    └── app.py           ← Interfaz gráfica (tkinter)
```
