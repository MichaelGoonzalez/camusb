"""
app.py
Interfaz gráfica principal de AndroidCam.
Diseño oscuro inspirado en interfaces de cámara profesional.
"""

import tkinter as tk
from tkinter import ttk, messagebox
import threading
import cv2
import numpy as np
from PIL import Image, ImageTk
import time
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from core.connection import CameraConnection
from core.virtual_camera import VirtualCamera


# ── Paleta ────────────────────────────────────────────────────────────────────
BG_DARK    = "#0F0F0F"
BG_PANEL   = "#1A1A1A"
BG_CARD    = "#242424"
BG_INPUT   = "#2C2C2C"
ACCENT     = "#00E5A0"       # verde teal vibrante
ACCENT_DIM = "#007A55"
RED        = "#FF4B4B"
YELLOW     = "#FFD166"
TEXT_PRI   = "#F0F0F0"
TEXT_SEC   = "#888888"
TEXT_DIM   = "#555555"
BORDER     = "#333333"

FONT_MONO  = ("Consolas", 10)
FONT_UI    = ("Segoe UI", 10)
FONT_TITLE = ("Segoe UI", 12, "bold")
FONT_SMALL = ("Segoe UI", 9)
FONT_LARGE = ("Segoe UI", 22, "bold")


class AndroidCamApp(tk.Tk):

    def __init__(self):
        super().__init__()

        self.title("AndroidCam")
        self.configure(bg=BG_DARK)
        self.geometry("1100x680")
        self.minsize(900, 600)
        self.resizable(True, True)

        self.connection = CameraConnection()
        self.vcam = VirtualCamera()

        self._current_frame: np.ndarray | None = None
        self._frame_lock = threading.Lock()
        self._last_frame_time: float = 0
        self._display_fps: float = 0.0
        self._rotation: int = 0        # 0, 90, 180, 270
        self._mirror: bool = False
        self._vcam_enabled = tk.BooleanVar(value=False)

        self._build_ui()
        self._bind_callbacks()
        self._poll_frame()  # loop de actualización de UI

        # Verificar ADB al iniciar
        self.after(500, self._check_usb_status)

    # ── Construcción UI ────────────────────────────────────────────────────────

    def _build_ui(self):
        # Header
        hdr = tk.Frame(self, bg=BG_PANEL, height=52)
        hdr.pack(fill=tk.X, side=tk.TOP)
        hdr.pack_propagate(False)

        tk.Label(hdr, text="AndroidCam", font=FONT_TITLE,
                 bg=BG_PANEL, fg=ACCENT).pack(side=tk.LEFT, padx=20, pady=12)

        self._lbl_status_dot = tk.Label(hdr, text="●", font=("Segoe UI", 16),
                                        bg=BG_PANEL, fg=TEXT_DIM)
        self._lbl_status_dot.pack(side=tk.LEFT, padx=(0, 6))

        self._lbl_status = tk.Label(hdr, text="Sin conexión",
                                    font=FONT_UI, bg=BG_PANEL, fg=TEXT_SEC)
        self._lbl_status.pack(side=tk.LEFT)

        self._lbl_fps = tk.Label(hdr, text="", font=FONT_MONO,
                                 bg=BG_PANEL, fg=ACCENT_DIM)
        self._lbl_fps.pack(side=tk.RIGHT, padx=20)

        # Body: panel izquierdo + visor
        body = tk.Frame(self, bg=BG_DARK)
        body.pack(fill=tk.BOTH, expand=True)

        self._build_sidebar(body)
        self._build_viewer(body)

    def _build_sidebar(self, parent):
        sb = tk.Frame(parent, bg=BG_PANEL, width=280)
        sb.pack(side=tk.LEFT, fill=tk.Y)
        sb.pack_propagate(False)

        # Scroll interior
        canvas = tk.Canvas(sb, bg=BG_PANEL, highlightthickness=0)
        scrollbar = ttk.Scrollbar(sb, orient="vertical", command=canvas.yview)
        self._sb_inner = tk.Frame(canvas, bg=BG_PANEL)

        self._sb_inner.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        canvas.create_window((0, 0), window=self._sb_inner, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self._build_usb_section()
        self._build_wifi_section()
        self._build_controls_section()
        self._build_vcam_section()
        self._build_log_section()

    def _section(self, title: str) -> tk.Frame:
        """Crea una sección con título y devuelve el frame de contenido."""
        outer = tk.Frame(self._sb_inner, bg=BG_PANEL)
        outer.pack(fill=tk.X, padx=12, pady=(14, 0))

        tk.Label(outer, text=title.upper(), font=("Segoe UI", 8, "bold"),
                 bg=BG_PANEL, fg=TEXT_DIM).pack(anchor=tk.W)
        tk.Frame(outer, bg=BORDER, height=1).pack(fill=tk.X, pady=(4, 8))

        card = tk.Frame(outer, bg=BG_CARD, padx=12, pady=12)
        card.pack(fill=tk.X)
        return card

    def _build_usb_section(self):
        card = self._section("Conexión USB")

        self._lbl_usb_status = tk.Label(card, text="Verificando...",
                                         font=FONT_SMALL, bg=BG_CARD, fg=TEXT_SEC,
                                         wraplength=220, justify=tk.LEFT)
        self._lbl_usb_status.pack(anchor=tk.W)

        self._btn_connect_usb = self._button(
            card, "Conectar por USB", self._connect_usb, primary=True
        )
        self._btn_connect_usb.pack(fill=tk.X, pady=(10, 4))

        self._button(card, "Actualizar estado", self._check_usb_status).pack(fill=tk.X)

    def _build_wifi_section(self):
        card = self._section("Conexión WiFi")

        tk.Label(card, text="IP del celular (ver en IP Webcam app):",
                 font=FONT_SMALL, bg=BG_CARD, fg=TEXT_SEC).pack(anchor=tk.W)

        ip_row = tk.Frame(card, bg=BG_CARD)
        ip_row.pack(fill=tk.X, pady=(4, 0))

        self._entry_ip = tk.Entry(ip_row, font=FONT_MONO, bg=BG_INPUT,
                                   fg=TEXT_PRI, insertbackground=ACCENT,
                                   relief=tk.FLAT, bd=0)
        self._entry_ip.insert(0, "192.168.1.")
        self._entry_ip.pack(side=tk.LEFT, fill=tk.X, expand=True,
                             ipady=6, padx=(0, 6))

        self._button(ip_row, "Test", self._test_wifi, small=True).pack(side=tk.LEFT)

        self._lbl_wifi_test = tk.Label(card, text="", font=FONT_SMALL,
                                        bg=BG_CARD, fg=TEXT_SEC)
        self._lbl_wifi_test.pack(anchor=tk.W, pady=(4, 0))

        self._btn_connect_wifi = self._button(
            card, "Conectar por WiFi", self._connect_wifi, primary=True
        )
        self._btn_connect_wifi.pack(fill=tk.X, pady=(10, 0))

    def _build_controls_section(self):
        card = self._section("Ajustes de imagen")

        # Rotación
        tk.Label(card, text="Rotación:", font=FONT_SMALL,
                 bg=BG_CARD, fg=TEXT_SEC).pack(anchor=tk.W)

        rot_row = tk.Frame(card, bg=BG_CARD)
        rot_row.pack(fill=tk.X, pady=(4, 10))

        for deg in [0, 90, 180, 270]:
            b = tk.Button(rot_row, text=f"{deg}°", font=FONT_SMALL,
                          bg=BG_INPUT, fg=TEXT_PRI, activebackground=ACCENT,
                          activeforeground=BG_DARK, relief=tk.FLAT, bd=0,
                          padx=8, pady=4, cursor="hand2",
                          command=lambda d=deg: self._set_rotation(d))
            b.pack(side=tk.LEFT, padx=(0, 4))

        # Espejo
        self._mirror_var = tk.BooleanVar(value=False)
        tk.Checkbutton(card, text="Espejo horizontal", variable=self._mirror_var,
                       font=FONT_SMALL, bg=BG_CARD, fg=TEXT_PRI,
                       selectcolor=BG_INPUT, activebackground=BG_CARD,
                       command=self._toggle_mirror).pack(anchor=tk.W)

    def _build_vcam_section(self):
        card = self._section("Cámara virtual")

        if not self.vcam.available:
            tk.Label(
                card,
                text="Instala pyvirtualcam:\npip install pyvirtualcam\n\nY OBS Studio (gratis)\npara el driver virtual.",
                font=FONT_SMALL, bg=BG_CARD, fg=YELLOW,
                justify=tk.LEFT
            ).pack(anchor=tk.W)
            return

        tk.Checkbutton(
            card,
            text="Activar cámara virtual",
            variable=self._vcam_enabled,
            font=FONT_SMALL, bg=BG_CARD, fg=TEXT_PRI,
            selectcolor=BG_INPUT, activebackground=BG_CARD,
            command=self._toggle_vcam
        ).pack(anchor=tk.W)

        self._lbl_vcam_device = tk.Label(card, text="Device: —",
                                          font=FONT_MONO, bg=BG_CARD, fg=TEXT_SEC)
        self._lbl_vcam_device.pack(anchor=tk.W, pady=(6, 0))

        tk.Label(
            card,
            text="Una vez activa, selecciona\n\"OBS Virtual Camera\" en\nMeet, Zoom, Teams u OBS.",
            font=FONT_SMALL, bg=BG_CARD, fg=TEXT_DIM,
            justify=tk.LEFT
        ).pack(anchor=tk.W, pady=(8, 0))

    def _build_log_section(self):
        card = self._section("Log")

        self._log_text = tk.Text(
            card, height=8, font=FONT_MONO,
            bg=BG_INPUT, fg=TEXT_SEC,
            relief=tk.FLAT, bd=0,
            state=tk.DISABLED, wrap=tk.WORD,
            insertbackground=ACCENT
        )
        self._log_text.pack(fill=tk.X)

        # Botón desconectar al fondo
        outer = tk.Frame(self._sb_inner, bg=BG_PANEL)
        outer.pack(fill=tk.X, padx=12, pady=14)
        self._btn_disconnect = self._button(
            outer, "⏹  Desconectar", self._disconnect, danger=True
        )
        self._btn_disconnect.pack(fill=tk.X)

    def _build_viewer(self, parent):
        viewer_bg = tk.Frame(parent, bg=BG_DARK)
        viewer_bg.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Canvas de video
        self._canvas = tk.Canvas(viewer_bg, bg="#050505",
                                  highlightthickness=0, cursor="crosshair")
        self._canvas.pack(fill=tk.BOTH, expand=True, padx=12, pady=(12, 6))

        # Placeholder inicial
        self._canvas.bind("<Configure>", self._on_canvas_resize)
        self._placeholder_drawn = False

        # Barra inferior de estado
        bar = tk.Frame(viewer_bg, bg=BG_PANEL, height=34)
        bar.pack(fill=tk.X, padx=12, pady=(0, 12))
        bar.pack_propagate(False)

        self._lbl_res = tk.Label(bar, text="—", font=FONT_MONO,
                                  bg=BG_PANEL, fg=TEXT_DIM)
        self._lbl_res.pack(side=tk.LEFT, padx=12)

        self._lbl_mode = tk.Label(bar, text="", font=FONT_SMALL,
                                   bg=BG_PANEL, fg=TEXT_SEC)
        self._lbl_mode.pack(side=tk.LEFT)

        self._lbl_vcam_bar = tk.Label(bar, text="", font=FONT_SMALL,
                                       bg=BG_PANEL, fg=ACCENT)
        self._lbl_vcam_bar.pack(side=tk.RIGHT, padx=12)

    # ── Widgets helpers ────────────────────────────────────────────────────────

    def _button(self, parent, text, command, primary=False,
                danger=False, small=False) -> tk.Button:
        if primary:
            bg, fg, abg, afg = ACCENT, BG_DARK, ACCENT_DIM, BG_DARK
        elif danger:
            bg, fg, abg, afg = RED, "#fff", "#cc0000", "#fff"
        else:
            bg, fg, abg, afg = BG_INPUT, TEXT_PRI, BORDER, TEXT_PRI

        font = FONT_SMALL if small else FONT_UI
        return tk.Button(
            parent, text=text, command=command,
            bg=bg, fg=fg, activebackground=abg, activeforeground=afg,
            relief=tk.FLAT, bd=0, font=font,
            padx=8, pady=5 if small else 7, cursor="hand2"
        )

    # ── Callbacks de conexión ──────────────────────────────────────────────────

    def _bind_callbacks(self):
        self.connection.on_frame(self._on_frame_received)
        self.connection.on_status(self._on_status_update)
        self.vcam.on_status(self._on_status_update)

    def _on_frame_received(self, frame: np.ndarray):
        """Llamado desde hilo de red; solo guarda el frame."""
        processed = self._process_frame(frame)
        with self._frame_lock:
            self._current_frame = processed
        if self.vcam.active:
            self.vcam.send_frame(processed)

    def _process_frame(self, frame: np.ndarray) -> np.ndarray:
        if self._mirror:
            frame = cv2.flip(frame, 1)
        if self._rotation == 90:
            frame = cv2.rotate(frame, cv2.ROTATE_90_CLOCKWISE)
        elif self._rotation == 180:
            frame = cv2.rotate(frame, cv2.ROTATE_180)
        elif self._rotation == 270:
            frame = cv2.rotate(frame, cv2.ROTATE_90_COUNTERCLOCKWISE)
        return frame

    def _on_status_update(self, msg: str):
        """Llamado desde cualquier hilo; actualiza log de forma segura."""
        self.after(0, lambda: self._append_log(msg))
        if "✅" in msg:
            self.after(0, lambda: self._set_connected_ui(True))
        elif "❌" in msg or "Desconectado" in msg or "perdida" in msg.lower():
            self.after(0, lambda: self._set_connected_ui(False))

    def _check_usb_status(self):
        det = self.connection.detect_usb()
        if not det["adb_found"]:
            text = "ADB no encontrado.\nInstala Android Platform Tools\ny agrega al PATH."
            color = RED
        elif not det["available"]:
            text = "Conecta el celular por USB\ny activa el USB Debug."
            color = YELLOW
        else:
            devs = ", ".join(det["devices"])
            text = f"✓ Detectado: {devs}"
            color = ACCENT
        self._lbl_usb_status.config(text=text, fg=color)

    def _connect_usb(self):
        self._append_log("→ Iniciando conexión USB...")
        self._lbl_mode.config(text="Modo: USB")
        threading.Thread(
            target=lambda: self.connection.connect("usb"),
            daemon=True
        ).start()

    def _connect_wifi(self):
        ip = self._entry_ip.get().strip()
        self._append_log(f"→ Conectando a {ip} (WiFi)...")
        self._lbl_mode.config(text=f"Modo: WiFi ({ip})")
        threading.Thread(
            target=lambda: self.connection.connect("wifi", ip),
            daemon=True
        ).start()

    def _test_wifi(self):
        ip = self._entry_ip.get().strip()
        self._lbl_wifi_test.config(text="Probando...", fg=TEXT_SEC)
        def do_test():
            ok = self.connection.detect_wifi(ip)
            color = ACCENT if ok else RED
            txt = f"✓ Responde en {ip}" if ok else f"✗ Sin respuesta en {ip}"
            self.after(0, lambda: self._lbl_wifi_test.config(text=txt, fg=color))
        threading.Thread(target=do_test, daemon=True).start()

    def _disconnect(self):
        self.vcam.stop()
        self.connection.disconnect()
        self._set_connected_ui(False)
        self._vcam_enabled.set(False)
        with self._frame_lock:
            self._current_frame = None
        self._draw_placeholder()

    def _toggle_vcam(self):
        if self._vcam_enabled.get():
            if not self.connection.connected:
                messagebox.showwarning(
                    "Sin conexión",
                    "Primero conecta el celular antes de activar la cámara virtual."
                )
                self._vcam_enabled.set(False)
                return
            ok = self.vcam.start()
            if ok:
                self._lbl_vcam_device.config(
                    text=f"Device: {self.vcam.get_device_name()}", fg=ACCENT
                )
                self._lbl_vcam_bar.config(text="● Virtual cam activa")
            else:
                self._vcam_enabled.set(False)
        else:
            self.vcam.stop()
            self._lbl_vcam_device.config(text="Device: —", fg=TEXT_SEC)
            self._lbl_vcam_bar.config(text="")

    def _set_rotation(self, deg: int):
        self._rotation = deg

    def _toggle_mirror(self):
        self._mirror = self._mirror_var.get()

    # ── Loop de display ────────────────────────────────────────────────────────

    def _poll_frame(self):
        """Corre en el hilo principal; actualiza el canvas cada ~33ms (30fps UI)."""
        with self._frame_lock:
            frame = self._current_frame.copy() if self._current_frame is not None else None

        if frame is not None:
            self._display_frame(frame)
            now = time.time()
            if self._last_frame_time:
                self._display_fps = 0.9 * self._display_fps + 0.1 * (1 / max(now - self._last_frame_time, 0.001))
            self._last_frame_time = now
            self._lbl_fps.config(
                text=f"Stream {self.connection.fps_real:.1f} fps  |  UI {self._display_fps:.1f} fps"
            )
        elif not self._placeholder_drawn:
            self._draw_placeholder()

        self.after(33, self._poll_frame)

    def _display_frame(self, frame_bgr: np.ndarray):
        cw = self._canvas.winfo_width()
        ch = self._canvas.winfo_height()
        if cw < 2 or ch < 2:
            return

        fh, fw = frame_bgr.shape[:2]
        scale = min(cw / fw, ch / fh)
        nw, nh = int(fw * scale), int(fh * scale)

        resized = cv2.resize(frame_bgr, (nw, nh), interpolation=cv2.INTER_LINEAR)
        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        img = Image.fromarray(rgb)
        photo = ImageTk.PhotoImage(image=img)

        self._canvas.delete("all")
        x = (cw - nw) // 2
        y = (ch - nh) // 2
        self._canvas.create_image(x, y, anchor=tk.NW, image=photo)
        self._canvas._photo = photo  # evitar GC

        self._lbl_res.config(text=f"{fw} × {fh}")
        self._placeholder_drawn = False

    def _draw_placeholder(self):
        self._placeholder_drawn = True
        self._canvas.delete("all")
        cw = self._canvas.winfo_width()
        ch = self._canvas.winfo_height()
        if cw < 2 or ch < 2:
            return

        cx, cy = cw // 2, ch // 2

        # Icono cámara simplificado
        self._canvas.create_rectangle(cx-60, cy-36, cx+60, cy+36,
                                       outline=TEXT_DIM, width=2)
        self._canvas.create_oval(cx-22, cy-22, cx+22, cy+22,
                                  outline=TEXT_DIM, width=2)
        self._canvas.create_rectangle(cx+45, cy-46, cx+70, cy-36,
                                       fill=TEXT_DIM, outline="")
        self._canvas.create_text(cx, cy + 60,
                                  text="Conecta tu celular para ver el video",
                                  font=FONT_UI, fill=TEXT_DIM)

    def _on_canvas_resize(self, event):
        if self._current_frame is None:
            self._draw_placeholder()

    # ── Estado UI ──────────────────────────────────────────────────────────────

    def _set_connected_ui(self, connected: bool):
        if connected:
            self._lbl_status_dot.config(fg=ACCENT)
            self._lbl_status.config(text="Conectado", fg=ACCENT)
        else:
            self._lbl_status_dot.config(fg=TEXT_DIM)
            self._lbl_status.config(text="Sin conexión", fg=TEXT_SEC)
            self._lbl_fps.config(text="")
            self._lbl_res.config(text="—")
            self._lbl_mode.config(text="")
            self._lbl_vcam_bar.config(text="")

    def _append_log(self, msg: str):
        self._log_text.config(state=tk.NORMAL)
        self._log_text.insert(tk.END, msg + "\n")
        self._log_text.see(tk.END)
        self._log_text.config(state=tk.DISABLED)

    # ── Cierre ─────────────────────────────────────────────────────────────────

    def on_close(self):
        self.connection.disconnect()
        self.vcam.stop()
        self.destroy()


def main():
    app = AndroidCamApp()
    app.protocol("WM_DELETE_WINDOW", app.on_close)
    app.mainloop()


if __name__ == "__main__":
    main()
