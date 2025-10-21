# -*- coding: utf-8 -*-
# LoCu v0.1.1.py
# Aplicación GUI para practicar ejercicios de respiración y locución.
# Autor: el_elfo_3d
# Fecha: 2024-08-18

import tkinter as tk
from tkinter import messagebox
import csv
import json
import os
import threading
import time
import logging
from typing import List, Dict, Optional

CSV_FILE = 'ejercicioprueba.csv'
PROGRESO_FILE = 'progreso.json'

# Configuración de logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('locu.log'),
        logging.StreamHandler()
    ]
)

# ----------------------------
# Constantes de UI
# ----------------------------
class UIConstants:
    WINDOW_WIDTH = 800
    WINDOW_HEIGHT = 600
    METRONOMO_SIZE = 100
    METRONOMO_X = 650
    METRONOMO_Y = 20
    BLINK_INTERVAL_MS = 300
    PROGRESS_BAR_HEIGHT = 15
    PROGRESS_BAR_Y = 585

# ----------------------------
# Paleta de colores centralizada
# ----------------------------
class Colores:
    VERDE_FLUOR  = '#39ff14'
    ORO          = '#FFD700'
    NEGRO        = '#111111'
    GRIS_OSCURO  = '#222222'
    GRIS_MEDIO   = '#444444'
    GRIS_CLARO   = '#1e1e1e'
    GRIS_TEXTO   = '#2b2b2b'
    ROJO         = '#cc0000'
    VERDE        = '#2e8b57'
    BLANCO       = '#ffffff'
    GRIS_TEXTO2  = '#cccccc'
    PLATA        = '#C0C0C0'

# ----------------------------
# Metrónomo visual (hexágono)
# ----------------------------
class MetronomoHex(tk.Canvas):
    def __init__(self, parent, bpm=60, size=100):
        super().__init__(parent, width=size, height=size, bg=Colores.NEGRO, highlightthickness=0)
        self.size = size
        self.bpm = bpm
        self.step = 0
        self.running = False
        self.hexagon = None
        self.colors = [Colores.NEGRO, Colores.VERDE, Colores.ROJO]
        self.draw_hexagon()
        self.thread = None
        self.inh_time = 0
        self.exh_time = 0
        self.repeticiones = 1
        self.ciclos_hechos = 0
        self.modo_resp = False

    def draw_hexagon(self):
        self.delete("all")
        s = self.size // 2
        coords = [s, 10, s + 40, 30, s + 40, 70, s, 90, s - 40, 70, s - 40, 30]
        self.hexagon = self.create_polygon(coords, fill=self.colors[0], outline=Colores.BLANCO)

    def start(self, bpm, inh=0, exh=0, reps=1):
        self.bpm = bpm
        self.inh_time = inh
        self.exh_time = exh
        self.repeticiones = reps
        self.ciclos_hechos = 0
        self.modo_resp = (inh > 0 or exh > 0)
        self.running = True
        self.thread = threading.Thread(
            target=self.loop_resp if self.modo_resp else self.loop_normal,
            daemon=True
        )
        self.thread.start()

    def stop(self):
        self.running = False

    def loop_normal(self):
        interval = 60 / self.bpm
        while self.running:
            self.step = (self.step + 1) % len(self.colors)
            # Thread-safe: actualizar UI desde el thread principal
            color = self.colors[self.step]
            self.after(0, lambda c=color: self.itemconfig(self.hexagon, fill=c))
            time.sleep(interval)

    def loop_resp(self):
        while self.running and self.ciclos_hechos < self.repeticiones:
            # Thread-safe: actualizar UI desde el thread principal
            self.after(0, lambda: self.itemconfig(self.hexagon, fill=self.colors[1]))
            time.sleep(self.inh_time)
            self.after(0, lambda: self.itemconfig(self.hexagon, fill=self.colors[2]))
            time.sleep(self.exh_time)
            self.ciclos_hechos += 1
        self.after(0, lambda: self.itemconfig(self.hexagon, fill=self.colors[2]))
        self.running = False

# ----------------------------
# Ventana principal
# ----------------------------
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Ejercicios de Locución")
        self.geometry(f"{UIConstants.WINDOW_WIDTH}x{UIConstants.WINDOW_HEIGHT}")
        self.resizable(True, True)
        self.minsize(600, 450)
        self.configure(bg=Colores.NEGRO)
        self.protocol("WM_DELETE_WINDOW", self.on_close)

        self.ejercicios = []
        self.index = 0
        self.current_bpm = 60
        self.total_segundos = 0
        self.timer = None
        self._parpadeo_activo = False
        self._parpadeo_color = Colores.VERDE_FLUOR
        self.inh_time = 0
        self.exh_time = 0
        self.reps = 1
        self.max_nivel = 1
        self.nivel_max_historico = 1
        self._ultimo_nivel = None

        self.load_csv()
        self.calcular_max_nivel()
        self.load_progreso()
        self.create_widgets()
        self.setup_keyboard_shortcuts()
        self.after(0, self.iniciar_o_continuar)

    # ----------------------------
    # Carga de datos
    # ----------------------------
    def calcular_max_nivel(self):
        niveles = [int(ej.get('Nivel', 1)) for ej in self.ejercicios]
        self.max_nivel = max(niveles) if niveles else 1

    def load_csv(self):
        """Carga los ejercicios desde el archivo CSV."""
        try:
            with open(CSV_FILE, newline='', encoding='utf-8') as f:
                reader = csv.DictReader(f, delimiter=';')
                self.ejercicios = list(reader)
            self._validar_ejercicios()
            logging.info(f"Cargados {len(self.ejercicios)} ejercicios correctamente")
        except FileNotFoundError:
            logging.error(f"No se encuentra el archivo {CSV_FILE}")
            messagebox.showerror("Error", f"No se encuentra {CSV_FILE}")
            self.destroy()
            return
        except ValueError as e:
            logging.error(f"Error de validación en CSV: {e}")
            messagebox.showerror("Error de validación", str(e))
            self.destroy()
            return
        except Exception as e:
            logging.error(f"Error al leer CSV: {e}")
            messagebox.showerror("Error", f"Error al leer CSV:\n{e}")
            self.destroy()
            return

    def _validar_ejercicios(self):
        """Valida que cada ejercicio tenga los campos necesarios y valores válidos."""
        campos_requeridos = ['Nivel', 'Nombre', 'Texto', 'Inhalación (s)',
                           'Exhalación (s)', 'BPM', 'Tiempo total (s)',
                           'Repeticiones', 'Descripción']

        for i, ej in enumerate(self.ejercicios):
            # Verificar que existan todos los campos
            for campo in campos_requeridos:
                if campo not in ej or ej[campo] == '':
                    raise ValueError(f"Ejercicio {i+1} ({ej.get('Nombre', 'Sin nombre')}): "
                                   f"falta el campo '{campo}'")

            # Validar tipos numéricos
            try:
                nivel = int(ej['Nivel'])
                if nivel < 1:
                    raise ValueError(f"Ejercicio {i+1}: el nivel debe ser >= 1")

                inh = float(ej['Inhalación (s)'])
                exh = float(ej['Exhalación (s)'])
                if inh < 0 or exh < 0:
                    raise ValueError(f"Ejercicio {i+1}: los tiempos no pueden ser negativos")

                bpm = int(ej['BPM'])
                if bpm < 1 or bpm > 300:
                    raise ValueError(f"Ejercicio {i+1}: BPM debe estar entre 1 y 300")

                tiempo = float(ej['Tiempo total (s)'])
                if tiempo <= 0:
                    raise ValueError(f"Ejercicio {i+1}: el tiempo total debe ser > 0")

                reps = int(ej['Repeticiones'])
                if reps < 1:
                    raise ValueError(f"Ejercicio {i+1}: las repeticiones deben ser >= 1")

            except ValueError as e:
                if "invalid literal" in str(e):
                    raise ValueError(f"Ejercicio {i+1} ({ej.get('Nombre', 'Sin nombre')}): "
                                   f"valor numérico inválido en campos")
                else:
                    raise

    def load_progreso(self):
        """Carga el progreso guardado desde el archivo JSON."""
        if os.path.exists(PROGRESO_FILE):
            try:
                with open(PROGRESO_FILE) as f:
                    data = json.load(f)
                    self.index = data.get('index', 0)
                    self.nivel_max_historico = data.get('nivel_max_historico', 1)
                logging.info(f"Progreso cargado: índice {self.index}, nivel máximo {self.nivel_max_historico}")
            except (json.JSONDecodeError, IOError) as e:
                logging.warning(f"No se pudo cargar el progreso: {e}. Iniciando desde cero.")
                self.index = 0
                self.nivel_max_historico = 1
        else:
            self.index = 0
            self.nivel_max_historico = 1
            logging.info("No se encontró archivo de progreso. Iniciando desde cero.")

    def save_progreso(self):
        """Guarda el progreso actual en un archivo JSON."""
        try:
            with open(PROGRESO_FILE, 'w') as f:
                json.dump({
                    'index': self.index,
                    'nivel_max_historico': self.nivel_max_historico
                }, f, indent=2)
            logging.info(f"Progreso guardado: índice {self.index}, nivel máximo {self.nivel_max_historico}")
        except IOError as e:
            logging.error(f"Error al guardar progreso: {e}")
            messagebox.showerror("Error", f"No se pudo guardar el progreso:\n{e}")

    # ----------------------------
    # Inicio / Continuar
    # ----------------------------
    def iniciar_o_continuar(self):
        if not self.ejercicios:
            messagebox.showerror("Error", "No hay ejercicios en el CSV")
            self.destroy()
            return
        self.update_idletasks()
        respuesta = messagebox.askyesno("Continuar", "¿Deseas continuar desde donde lo dejaste?")
        if not respuesta:
            self.index = 0
            self.save_progreso()
        self.mostrar_ejercicio()

    # ----------------------------
    # Construcción de widgets
    # ----------------------------
    def create_widgets(self):
        # Menú desplegable
        self.menu_btn = tk.Menubutton(self, text="≡", font=("Arial", 20),
                                      relief=tk.RAISED,
                                      bg=Colores.GRIS_OSCURO, fg=Colores.BLANCO)
        self.menu_btn.place(x=10, y=10)
        self.menu = tk.Menu(self.menu_btn, tearoff=0,
                            bg=Colores.GRIS_OSCURO, fg=Colores.BLANCO)
        self.menu_btn.config(menu=self.menu)
        for i, ej in enumerate(self.ejercicios):
            self.menu.add_command(
                label=f"{i+1}. {ej['Nombre']}",
                command=lambda idx=i: self.ir_a(idx)
            )

        # Metrónomo
        self.metronomo = MetronomoHex(self, size=UIConstants.METRONOMO_SIZE)
        self.metronomo.place(x=UIConstants.METRONOMO_X, y=UIConstants.METRONOMO_Y)

        # Caja de texto
        box_ej = tk.Frame(self, bg=Colores.GRIS_CLARO, bd=2, relief=tk.FLAT)
        box_ej.place(x=50, y=140, width=700, height=90)
        self.texto_label = tk.Label(box_ej, text="", font=("Arial", 18),
                                    wraplength=680, justify="center",
                                    bg=Colores.GRIS_CLARO, fg=Colores.BLANCO)
        self.texto_label.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Descripción
        box_desc = tk.Frame(self, bg=Colores.GRIS_TEXTO, bd=2, relief=tk.FLAT)
        box_desc.place(x=50, y=250, width=700, height=90)
        self.desc_label = tk.Label(box_desc, text="", font=("Arial", 12),
                                   wraplength=680,
                                   bg=Colores.GRIS_TEXTO, fg=Colores.GRIS_TEXTO2)
        self.desc_label.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Botones de navegación
        self.btn_frame = tk.Frame(self, bg=Colores.NEGRO)
        self.btn_frame.place(x=300, y=400)

        self.btn_prev = tk.Button(self.btn_frame, text="⏮️", font=("Arial", 20),
                                  command=self.anterior,
                                  bg=Colores.GRIS_OSCURO, fg=Colores.BLANCO)
        self.btn_prev.grid(row=0, column=0, padx=10)

        self.btn_play = tk.Button(self.btn_frame, text="START", font=("Arial", 14),
                                  command=self.toggle_play,
                                  bg=Colores.GRIS_OSCURO, fg=Colores.BLANCO,
                                  width=8, height=1)
        self.btn_play.grid(row=0, column=1, padx=10)

        self.btn_next = tk.Button(self.btn_frame, text="⏭️", font=("Arial", 20),
                                  command=self.siguiente,
                                  bg=Colores.GRIS_OSCURO, fg=Colores.BLANCO)
        self.btn_next.grid(row=0, column=2, padx=10)

        self.btn_retry = tk.Button(self.btn_frame, text="🔄", font=("Arial", 20),
                                   command=self.retry,
                                   bg=Colores.GRIS_OSCURO, fg=Colores.BLANCO)
        self.btn_retry.grid(row=0, column=3, padx=10)

        # Barras de progreso
        self.barra_fondo = tk.Frame(self, bg=Colores.GRIS_MEDIO)
        self.barra_fondo.place(x=0, y=UIConstants.PROGRESS_BAR_Y,
                               width=UIConstants.WINDOW_WIDTH, height=UIConstants.PROGRESS_BAR_HEIGHT)

        self.barra_llena = tk.Frame(self, bg=Colores.ORO)
        self.barra_llena.place(x=0, y=UIConstants.PROGRESS_BAR_Y,
                               width=0, height=UIConstants.PROGRESS_BAR_HEIGHT)

        self.barra_plata_sub = tk.Frame(self, bg=Colores.GRIS_MEDIO)
        self.barra_plata_sub.place(x=0, y=UIConstants.PROGRESS_BAR_Y,
                                   width=UIConstants.WINDOW_WIDTH, height=UIConstants.PROGRESS_BAR_HEIGHT)
        self.porciones_plata = []

        # Etiqueta de nivel
        self.label_nivel = tk.Label(self, text="", font=("Arial", 10),
                                    bg='#333333', fg=Colores.BLANCO)
        self.label_nivel.place(x=0, y=UIConstants.PROGRESS_BAR_Y - 20, width=UIConstants.WINDOW_WIDTH)

    def setup_keyboard_shortcuts(self):
        """Configura los atajos de teclado para navegación rápida."""
        self.bind('<Left>', lambda e: self.anterior())
        self.bind('<Right>', lambda e: self.siguiente())
        self.bind('<space>', lambda e: self.toggle_play())
        self.bind('<r>', lambda e: self.retry())
        self.bind('<R>', lambda e: self.retry())
        logging.info("Atajos de teclado configurados: ←/→ (navegar), Espacio (play/pause), R (reiniciar)")

    # ----------------------------
    # Lógica de progreso visual
    # ----------------------------
    def calcular_bpm(self, ej: Dict[str, str]) -> int:
        """
        Calcula los BPM del ejercicio basado en tiempos de inhalación/exhalación.

        Args:
            ej: Diccionario con datos del ejercicio

        Returns:
            BPM calculados o valor del campo BPM si no hay respiración
        """
        inh = float(ej['Inhalación (s)'])
        exh = float(ej['Exhalación (s)'])
        if inh == 0 and exh == 0:
            return int(ej['BPM'])
        ciclo = inh + exh
        return max(1, round(60 / ciclo))

    def crear_subdivisiones_nivel(self, nivel_actual: int):
        """Crea las subdivisiones de la barra de progreso para el nivel actual."""
        for w in self.porciones_plata:
            w.destroy()
        self.porciones_plata.clear()

        ejercicios_nivel = [e for e in self.ejercicios
                            if int(e.get('Nivel', 1)) == nivel_actual]
        total = len(ejercicios_nivel)
        if total == 0:
            return

        ancho = UIConstants.WINDOW_WIDTH // total
        for i in range(total):
            lbl = tk.Label(self.barra_plata_sub, bg=Colores.ORO, bd=0,
                           highlightthickness=0)
            lbl.place(x=i * ancho, y=0, width=ancho, height=UIConstants.PROGRESS_BAR_HEIGHT)
            self.porciones_plata.append(lbl)

    def marcar_porcion_completada(self, nivel_actual: int):
        """Marca una porción de la barra de progreso como completada."""
        ejercicios_nivel = [e for e in self.ejercicios
                            if int(e.get('Nivel', 1)) == nivel_actual]
        try:
            idx = ejercicios_nivel.index(self.ejercicios[self.index])
            if 0 <= idx < len(self.porciones_plata):
                self.porciones_plata[idx].config(bg=Colores.PLATA)
        except (ValueError, IndexError) as e:
            logging.warning(f"No se pudo marcar porción: {e}")

    def actualizar_barra(self, nivel_actual: int):
        """Actualiza la barra de progreso según el nivel y ejercicio actual."""
        ancho_total = UIConstants.WINDOW_WIDTH

        if nivel_actual > self.nivel_max_historico:
            self.nivel_max_historico = nivel_actual

        if not hasattr(self, '_ultimo_nivel') or self._ultimo_nivel != nivel_actual:
            self._ultimo_nivel = nivel_actual
            self.crear_subdivisiones_nivel(nivel_actual)

        self.marcar_porcion_completada(nivel_actual)

        ejercicios_nivel = [e for e in self.ejercicios
                            if int(e.get('Nivel', 1)) == nivel_actual]
        idx = ejercicios_nivel.index(self.ejercicios[self.index])
        total = len(ejercicios_nivel)
        proporcion = (idx + 1) / max(total, 1)
        ancho_dorado = int(ancho_total * proporcion)

        if idx == total - 1:
            self.barra_llena.place_forget()
            for lbl in self.porciones_plata:
                lbl.config(bg=Colores.PLATA)
        else:
            self.barra_llena.place(x=0, y=UIConstants.PROGRESS_BAR_Y,
                                   width=ancho_dorado, height=UIConstants.PROGRESS_BAR_HEIGHT)

        self.label_nivel.config(text=f"Nivel {nivel_actual}")

    # ----------------------------
    # Mostrar ejercicio
    # ----------------------------
    def mostrar_ejercicio(self):
        ej = self.ejercicios[self.index]
        bpm = self.calcular_bpm(ej)
        texto = ej['Texto']
        desc = ej['Descripción']
        tiempo_base = float(ej['Tiempo total (s)'])
        repeticiones = int(ej.get('Repeticiones', 1))
        total_segundos = tiempo_base * repeticiones

        nivel_actual = int(ej.get('Nivel', 1))
        self.actualizar_barra(nivel_actual)

        inh = float(ej['Inhalación (s)'])
        exh = float(ej['Exhalación (s)'])
        if inh > 0 or exh > 0:
            desc += f" | Inhala: {inh}s · Exhala: {exh}s"
        if repeticiones > 1:
            desc += f" | Repeticiones: {repeticiones}"

        self.texto_label.config(text=texto)
        self.desc_label.config(text=f"{desc} | Total: {total_segundos:.0f}s")
        self.metronomo.stop()
        self.btn_play.config(text="START")
        self.current_bpm = bpm
        self.total_segundos = total_segundos
        self.inh_time = inh
        self.exh_time = exh
        self.reps = repeticiones

    # ----------------------------
    # Animaciones y navegación
    # ----------------------------
    def parpadear_siguiente(self):
        if self._parpadeo_activo:
            return
        self._parpadeo_activo = True
        self._parpadeo_original = self.btn_next['bg']
        self._parpadeo_on()

    def _parpadeo_on(self):
        if not self._parpadeo_activo:
            return
        self.btn_next.config(bg=self._parpadeo_color)
        self.after(UIConstants.BLINK_INTERVAL_MS, self._parpadeo_off)

    def _parpadeo_off(self):
        if not self._parpadeo_activo:
            return
        self.btn_next.config(bg=self._parpadeo_original)
        self.after(UIConstants.BLINK_INTERVAL_MS, self._parpadeo_on)

    def detener_parpadeo(self):
        if not self._parpadeo_activo:
            return
        self._parpadeo_activo = False
        self.btn_next.config(bg=self._parpadeo_original)

    # ----------------------------
    # Controles de reproducción
    # ----------------------------
    def toggle_play(self):
        if self.metronomo.running:
            self.metronomo.stop()
            self.btn_play.config(text="START")
            if self.timer:
                self.after_cancel(self.timer)
                self.timer = None
        else:
            self.metronomo.start(self.current_bpm, self.inh_time, self.exh_time, self.reps)
            self.btn_play.config(text="PAUSE")
            self.timer = self.after(int(self.total_segundos * 1000), self.auto_stop)

    def auto_stop(self):
        self.metronomo.stop()
        self.btn_play.config(text="START")
        self.timer = None
        self.parpadear_siguiente()

    # ----------------------------
    # Navegación manual
    # ----------------------------
    def anterior(self):
        self.detener_parpadeo()
        self.index = max(0, self.index - 1)
        self.save_progreso()
        self.mostrar_ejercicio()

    def siguiente(self):
        self.detener_parpadeo()
        self.index = min(len(self.ejercicios) - 1, self.index + 1)
        self.save_progreso()
        self.mostrar_ejercicio()

    def retry(self):
        self.detener_parpadeo()
        self.metronomo.stop()
        self.btn_play.config(text="START")

    def ir_a(self, idx):
        self.detener_parpadeo()
        self.index = idx
        self.save_progreso()
        self.mostrar_ejercicio()

    # ----------------------------
    # Cierre limpio
    # ----------------------------
    def on_close(self):
        self.detener_parpadeo()
        self.metronomo.stop()
        if self.timer:
            self.after_cancel(self.timer)
        self.save_progreso()
        self.destroy()

# ----------------------------
# Punto de entrada
# ----------------------------
if __name__ == "__main__":
    app = App()
    app.mainloop()
