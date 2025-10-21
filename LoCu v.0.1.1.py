# -*- coding: utf-8 -*-
# LoCu v0.1.1.py
# Aplicación GUI para practicar ejercicios de respiración y locución.
# Autor: el_elfo_3d
# Fecha: 2024-08-18

import tkinter as tk
from tkinter import messagebox, filedialog, simpledialog
import csv
import json
import os
import threading
import time
import logging
import random
from typing import List, Dict, Optional
from datetime import datetime

CSV_FILE = 'ejercicioprueba.csv'
PROGRESO_FILE = 'progreso.json'
ESTADISTICAS_FILE = 'estadisticas.json'
CONFIGURACION_FILE = 'config_usuario.json'
FAVORITOS_FILE = 'favoritos.json'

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
        self.bpm_adjustment = 0  # Ajuste manual de BPM
        self.total_segundos = 0
        self.tiempo_inicio_ejercicio = None
        self.timer = None
        self.timer_visual = None
        self._parpadeo_activo = False
        self._parpadeo_color = Colores.VERDE_FLUOR
        self.inh_time = 0
        self.exh_time = 0
        self.reps = 1
        self.max_nivel = 1
        self.nivel_max_historico = 1
        self._ultimo_nivel = None

        # Nuevas funcionalidades
        self.favoritos = set()  # Conjunto de índices favoritos
        self.estadisticas = {}  # Estadísticas de uso
        self.configuracion = {}  # Configuración de usuario
        self.modo_aleatorio = False  # Modo de práctica aleatoria
        self.filtro_nivel_activo = None  # Filtro por nivel

        self.load_csv()
        self.calcular_max_nivel()
        self.load_progreso()
        self.load_estadisticas()
        self.load_favoritos()
        self.load_configuracion()

        # Incrementar contador de sesiones
        self.estadisticas['sesiones'] = self.estadisticas.get('sesiones', 0) + 1
        self.estadisticas['fecha_ultima_sesion'] = datetime.now().isoformat()
        self.save_estadisticas()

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

    def load_estadisticas(self):
        """Carga las estadísticas de uso desde archivo JSON."""
        if os.path.exists(ESTADISTICAS_FILE):
            try:
                with open(ESTADISTICAS_FILE) as f:
                    self.estadisticas = json.load(f)
                logging.info("Estadísticas cargadas correctamente")
            except (json.JSONDecodeError, IOError) as e:
                logging.warning(f"No se pudieron cargar las estadísticas: {e}")
                self.estadisticas = self._init_estadisticas()
        else:
            self.estadisticas = self._init_estadisticas()

    def _init_estadisticas(self):
        """Inicializa estructura de estadísticas vacía."""
        return {
            'tiempo_total_segundos': 0,
            'ejercicios_completados': 0,
            'sesiones': 0,
            'fecha_primera_sesion': datetime.now().isoformat(),
            'fecha_ultima_sesion': datetime.now().isoformat(),
            'ejercicios_por_nivel': {}
        }

    def save_estadisticas(self):
        """Guarda las estadísticas en archivo JSON."""
        try:
            with open(ESTADISTICAS_FILE, 'w') as f:
                json.dump(self.estadisticas, f, indent=2)
            logging.info("Estadísticas guardadas correctamente")
        except IOError as e:
            logging.error(f"Error al guardar estadísticas: {e}")

    def load_favoritos(self):
        """Carga la lista de ejercicios favoritos."""
        if os.path.exists(FAVORITOS_FILE):
            try:
                with open(FAVORITOS_FILE) as f:
                    self.favoritos = set(json.load(f))
                logging.info(f"Cargados {len(self.favoritos)} ejercicios favoritos")
            except (json.JSONDecodeError, IOError) as e:
                logging.warning(f"No se pudieron cargar favoritos: {e}")
                self.favoritos = set()
        else:
            self.favoritos = set()

    def save_favoritos(self):
        """Guarda la lista de favoritos en archivo JSON."""
        try:
            with open(FAVORITOS_FILE, 'w') as f:
                json.dump(list(self.favoritos), f, indent=2)
            logging.info("Favoritos guardados correctamente")
        except IOError as e:
            logging.error(f"Error al guardar favoritos: {e}")

    def load_configuracion(self):
        """Carga la configuración de usuario."""
        if os.path.exists(CONFIGURACION_FILE):
            try:
                with open(CONFIGURACION_FILE) as f:
                    self.configuracion = json.load(f)
                logging.info("Configuración de usuario cargada")
            except (json.JSONDecodeError, IOError) as e:
                logging.warning(f"No se pudo cargar configuración: {e}")
                self.configuracion = self._init_configuracion()
        else:
            self.configuracion = self._init_configuracion()

    def _init_configuracion(self):
        """Inicializa configuración por defecto."""
        return {
            'auto_continuar': True,
            'mostrar_timer': True,
            'modo_aleatorio': False
        }

    def save_configuracion(self):
        """Guarda la configuración de usuario."""
        try:
            with open(CONFIGURACION_FILE, 'w') as f:
                json.dump(self.configuracion, f, indent=2)
            logging.info("Configuración guardada correctamente")
        except IOError as e:
            logging.error(f"Error al guardar configuración: {e}")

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
        # Barra superior con botones de utilidad
        self.toolbar = tk.Frame(self, bg=Colores.NEGRO)
        self.toolbar.place(x=0, y=0, width=UIConstants.WINDOW_WIDTH, height=50)

        # Menú desplegable
        self.menu_btn = tk.Menubutton(self.toolbar, text="≡", font=("Arial", 20),
                                      relief=tk.RAISED,
                                      bg=Colores.GRIS_OSCURO, fg=Colores.BLANCO)
        self.menu_btn.pack(side=tk.LEFT, padx=5, pady=5)
        self.menu = tk.Menu(self.menu_btn, tearoff=0,
                            bg=Colores.GRIS_OSCURO, fg=Colores.BLANCO)
        self.menu_btn.config(menu=self.menu)
        self.actualizar_menu()

        # Botón de búsqueda
        self.btn_buscar = tk.Button(self.toolbar, text="🔍", font=("Arial", 16),
                                    command=self.buscar_ejercicio,
                                    bg=Colores.GRIS_OSCURO, fg=Colores.BLANCO)
        self.btn_buscar.pack(side=tk.LEFT, padx=5, pady=5)

        # Botón de filtro por nivel
        self.btn_filtro = tk.Button(self.toolbar, text="🎯", font=("Arial", 16),
                                    command=self.filtrar_por_nivel,
                                    bg=Colores.GRIS_OSCURO, fg=Colores.BLANCO)
        self.btn_filtro.pack(side=tk.LEFT, padx=5, pady=5)

        # Botón de modo aleatorio
        self.btn_aleatorio = tk.Button(self.toolbar, text="🎲", font=("Arial", 16),
                                       command=self.toggle_modo_aleatorio,
                                       bg=Colores.GRIS_OSCURO, fg=Colores.BLANCO)
        self.btn_aleatorio.pack(side=tk.LEFT, padx=5, pady=5)

        # Botón de estadísticas
        self.btn_stats = tk.Button(self.toolbar, text="📊", font=("Arial", 16),
                                   command=self.mostrar_estadisticas,
                                   bg=Colores.GRIS_OSCURO, fg=Colores.BLANCO)
        self.btn_stats.pack(side=tk.LEFT, padx=5, pady=5)

        # Botones de exportar/importar
        self.btn_exportar = tk.Button(self.toolbar, text="💾", font=("Arial", 16),
                                      command=self.exportar_progreso,
                                      bg=Colores.GRIS_OSCURO, fg=Colores.BLANCO)
        self.btn_exportar.pack(side=tk.LEFT, padx=5, pady=5)

        self.btn_importar = tk.Button(self.toolbar, text="📁", font=("Arial", 16),
                                      command=self.importar_progreso,
                                      bg=Colores.GRIS_OSCURO, fg=Colores.BLANCO)
        self.btn_importar.pack(side=tk.LEFT, padx=5, pady=5)

        # Metrónomo y controles BPM
        metro_frame = tk.Frame(self, bg=Colores.NEGRO)
        metro_frame.place(x=UIConstants.METRONOMO_X, y=UIConstants.METRONOMO_Y)

        self.metronomo = MetronomoHex(metro_frame, size=UIConstants.METRONOMO_SIZE)
        self.metronomo.pack()

        # Controles de BPM
        bpm_controls = tk.Frame(metro_frame, bg=Colores.NEGRO)
        bpm_controls.pack(pady=5)

        self.btn_bpm_minus = tk.Button(bpm_controls, text="−", font=("Arial", 14),
                                       command=self.disminuir_bpm,
                                       bg=Colores.GRIS_OSCURO, fg=Colores.BLANCO,
                                       width=3)
        self.btn_bpm_minus.pack(side=tk.LEFT, padx=2)

        self.label_bpm = tk.Label(bpm_controls, text="60 BPM", font=("Arial", 10),
                                 bg=Colores.NEGRO, fg=Colores.BLANCO)
        self.label_bpm.pack(side=tk.LEFT, padx=5)

        self.btn_bpm_plus = tk.Button(bpm_controls, text="+", font=("Arial", 14),
                                      command=self.aumentar_bpm,
                                      bg=Colores.GRIS_OSCURO, fg=Colores.BLANCO,
                                      width=3)
        self.btn_bpm_plus.pack(side=tk.LEFT, padx=2)

        # Indicador de tiempo restante
        self.label_timer = tk.Label(self, text="00:00", font=("Arial", 16, "bold"),
                                   bg=Colores.NEGRO, fg=Colores.ORO)
        self.label_timer.place(x=UIConstants.METRONOMO_X, y=UIConstants.METRONOMO_Y + 165)

        # Caja de texto con título del ejercicio
        header_frame = tk.Frame(self, bg=Colores.NEGRO)
        header_frame.place(x=50, y=60, width=700, height=30)

        self.label_titulo = tk.Label(header_frame, text="", font=("Arial", 14, "bold"),
                                     bg=Colores.NEGRO, fg=Colores.ORO)
        self.label_titulo.pack(side=tk.LEFT)

        self.btn_favorito = tk.Button(header_frame, text="☆", font=("Arial", 16),
                                      command=self.toggle_favorito,
                                      bg=Colores.NEGRO, fg=Colores.BLANCO,
                                      bd=0, highlightthickness=0)
        self.btn_favorito.pack(side=tk.RIGHT)

        # Caja de texto
        box_ej = tk.Frame(self, bg=Colores.GRIS_CLARO, bd=2, relief=tk.FLAT)
        box_ej.place(x=50, y=100, width=700, height=90)
        self.texto_label = tk.Label(box_ej, text="", font=("Arial", 18),
                                    wraplength=680, justify="center",
                                    bg=Colores.GRIS_CLARO, fg=Colores.BLANCO)
        self.texto_label.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Descripción
        box_desc = tk.Frame(self, bg=Colores.GRIS_TEXTO, bd=2, relief=tk.FLAT)
        box_desc.place(x=50, y=210, width=700, height=90)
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

    def actualizar_menu(self):
        """Actualiza el menú desplegable con ejercicios."""
        self.menu.delete(0, tk.END)

        # Opción de mostrar todos
        self.menu.add_command(label="📋 Todos los ejercicios", command=self.mostrar_todos)
        self.menu.add_command(label="⭐ Favoritos", command=self.mostrar_favoritos)
        self.menu.add_separator()

        # Si hay filtro activo, solo mostrar esos ejercicios
        ejercicios_mostrar = self.ejercicios
        if self.filtro_nivel_activo:
            ejercicios_mostrar = [e for e in self.ejercicios
                                 if int(e.get('Nivel', 1)) == self.filtro_nivel_activo]

        for i, ej in enumerate(self.ejercicios):
            if self.filtro_nivel_activo and int(ej.get('Nivel', 1)) != self.filtro_nivel_activo:
                continue

            idx = self.ejercicios.index(ej)
            fav_icon = "⭐" if idx in self.favoritos else ""
            self.menu.add_command(
                label=f"{fav_icon} {idx+1}. {ej['Nombre']} (N{ej['Nivel']})",
                command=lambda idx=idx: self.ir_a(idx)
            )

    def setup_keyboard_shortcuts(self):
        """Configura los atajos de teclado para navegación rápida."""
        self.bind('<Left>', lambda e: self.anterior())
        self.bind('<Right>', lambda e: self.siguiente())
        self.bind('<space>', lambda e: self.toggle_play())
        self.bind('<r>', lambda e: self.retry())
        self.bind('<R>', lambda e: self.retry())
        self.bind('<f>', lambda e: self.toggle_favorito())
        self.bind('<F>', lambda e: self.toggle_favorito())
        self.bind('<s>', lambda e: self.mostrar_estadisticas())
        self.bind('<S>', lambda e: self.mostrar_estadisticas())
        logging.info("Atajos de teclado configurados")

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
    # Nuevas funcionalidades
    # ----------------------------
    def exportar_progreso(self):
        """Exporta el progreso, estadísticas y favoritos a un archivo JSON."""
        try:
            archivo = filedialog.asksaveasfilename(
                defaultextension=".json",
                filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
                title="Exportar progreso"
            )
            if archivo:
                datos_exportar = {
                    'progreso': {
                        'index': self.index,
                        'nivel_max_historico': self.nivel_max_historico
                    },
                    'estadisticas': self.estadisticas,
                    'favoritos': list(self.favoritos),
                    'configuracion': self.configuracion,
                    'fecha_exportacion': datetime.now().isoformat()
                }
                with open(archivo, 'w') as f:
                    json.dump(datos_exportar, f, indent=2)
                messagebox.showinfo("Éxito", f"Progreso exportado correctamente a:\n{archivo}")
                logging.info(f"Progreso exportado a {archivo}")
        except Exception as e:
            logging.error(f"Error al exportar progreso: {e}")
            messagebox.showerror("Error", f"No se pudo exportar:\n{e}")

    def importar_progreso(self):
        """Importa progreso, estadísticas y favoritos desde un archivo JSON."""
        try:
            archivo = filedialog.askopenfilename(
                filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
                title="Importar progreso"
            )
            if archivo:
                with open(archivo) as f:
                    datos = json.load(f)

                # Importar progreso
                if 'progreso' in datos:
                    self.index = datos['progreso'].get('index', 0)
                    self.nivel_max_historico = datos['progreso'].get('nivel_max_historico', 1)

                # Importar estadísticas
                if 'estadisticas' in datos:
                    self.estadisticas = datos['estadisticas']

                # Importar favoritos
                if 'favoritos' in datos:
                    self.favoritos = set(datos['favoritos'])

                # Importar configuración
                if 'configuracion' in datos:
                    self.configuracion = datos['configuracion']

                # Guardar todo
                self.save_progreso()
                self.save_estadisticas()
                self.save_favoritos()
                self.save_configuracion()

                # Actualizar UI
                self.actualizar_menu()
                self.mostrar_ejercicio()

                messagebox.showinfo("Éxito", "Progreso importado correctamente")
                logging.info(f"Progreso importado desde {archivo}")
        except Exception as e:
            logging.error(f"Error al importar progreso: {e}")
            messagebox.showerror("Error", f"No se pudo importar:\n{e}")

    def mostrar_estadisticas(self):
        """Muestra una ventana con las estadísticas de uso."""
        total_seg = self.estadisticas.get('tiempo_total_segundos', 0)
        horas = total_seg // 3600
        minutos = (total_seg % 3600) // 60
        completados = self.estadisticas.get('ejercicios_completados', 0)
        sesiones = self.estadisticas.get('sesiones', 0)

        mensaje = f"""
📊 ESTADÍSTICAS DE USO

⏱️  Tiempo total practicado: {horas}h {minutos}m
✅ Ejercicios completados: {completados}
📅 Sesiones de práctica: {sesiones}
🏆 Nivel máximo alcanzado: {self.nivel_max_historico}
⭐ Ejercicios favoritos: {len(self.favoritos)}

Total de ejercicios disponibles: {len(self.ejercicios)}
Progreso actual: Ejercicio {self.index + 1}/{len(self.ejercicios)}
"""
        messagebox.showinfo("Estadísticas", mensaje)

    def buscar_ejercicio(self):
        """Permite buscar ejercicios por nombre o contenido."""
        termino = simpledialog.askstring("Buscar ejercicio",
                                        "Ingresa el nombre o texto del ejercicio:")
        if termino:
            termino = termino.lower()
            resultados = []
            for i, ej in enumerate(self.ejercicios):
                if (termino in ej['Nombre'].lower() or
                    termino in ej['Texto'].lower() or
                    termino in ej['Descripción'].lower()):
                    resultados.append((i, ej))

            if resultados:
                if len(resultados) == 1:
                    self.ir_a(resultados[0][0])
                else:
                    # Mostrar lista de resultados
                    opciones = "\n".join([f"{i+1}. {ej['Nombre']}" for i, ej in resultados])
                    messagebox.showinfo("Resultados", f"Se encontraron {len(resultados)} ejercicios:\n\n{opciones}")
                    # Ir al primero
                    self.ir_a(resultados[0][0])
            else:
                messagebox.showinfo("Sin resultados", f"No se encontraron ejercicios con '{termino}'")

    def filtrar_por_nivel(self):
        """Filtra ejercicios por nivel."""
        nivel_str = simpledialog.askstring("Filtrar por nivel",
                                          f"Ingresa el nivel (1-{self.max_nivel}) o '0' para quitar filtro:")
        if nivel_str:
            try:
                nivel = int(nivel_str)
                if nivel == 0:
                    self.filtro_nivel_activo = None
                    messagebox.showinfo("Filtro", "Filtro eliminado, mostrando todos los ejercicios")
                elif 1 <= nivel <= self.max_nivel:
                    self.filtro_nivel_activo = nivel
                    messagebox.showinfo("Filtro", f"Mostrando solo ejercicios de nivel {nivel}")
                else:
                    messagebox.showerror("Error", f"Nivel inválido. Debe estar entre 1 y {self.max_nivel}")
                    return

                self.actualizar_menu()
                # Ir al primer ejercicio del nivel filtrado
                if self.filtro_nivel_activo:
                    for i, ej in enumerate(self.ejercicios):
                        if int(ej.get('Nivel', 1)) == self.filtro_nivel_activo:
                            self.ir_a(i)
                            break
            except ValueError:
                messagebox.showerror("Error", "Debes ingresar un número válido")

    def mostrar_todos(self):
        """Quita el filtro y muestra todos los ejercicios."""
        self.filtro_nivel_activo = None
        self.actualizar_menu()
        messagebox.showinfo("Filtro", "Mostrando todos los ejercicios")

    def mostrar_favoritos(self):
        """Muestra solo los ejercicios favoritos."""
        if not self.favoritos:
            messagebox.showinfo("Favoritos", "No tienes ejercicios favoritos aún.\nUsa F o el botón ☆ para marcarlos.")
        else:
            # Ir al primer favorito
            primer_fav = min(self.favoritos)
            self.ir_a(primer_fav)
            fav_nombres = [self.ejercicios[i]['Nombre'] for i in sorted(self.favoritos) if i < len(self.ejercicios)]
            messagebox.showinfo("Favoritos", f"Tienes {len(self.favoritos)} ejercicios favoritos:\n\n" +
                              "\n".join([f"• {nombre}" for nombre in fav_nombres]))

    def toggle_favorito(self):
        """Marca o desmarca el ejercicio actual como favorito."""
        if self.index in self.favoritos:
            self.favoritos.remove(self.index)
            self.btn_favorito.config(text="☆")
            logging.info(f"Ejercicio {self.index} eliminado de favoritos")
        else:
            self.favoritos.add(self.index)
            self.btn_favorito.config(text="⭐")
            logging.info(f"Ejercicio {self.index} agregado a favoritos")

        self.save_favoritos()
        self.actualizar_menu()

    def toggle_modo_aleatorio(self):
        """Activa o desactiva el modo de práctica aleatoria."""
        self.modo_aleatorio = not self.modo_aleatorio
        if self.modo_aleatorio:
            self.btn_aleatorio.config(bg=Colores.VERDE)
            messagebox.showinfo("Modo aleatorio", "Modo aleatorio activado.\nLos ejercicios se seleccionarán aleatoriamente.")
        else:
            self.btn_aleatorio.config(bg=Colores.GRIS_OSCURO)
            messagebox.showinfo("Modo aleatorio", "Modo aleatorio desactivado.")
        self.configuracion['modo_aleatorio'] = self.modo_aleatorio
        self.save_configuracion()

    def aumentar_bpm(self):
        """Aumenta el BPM en 5 unidades."""
        self.bpm_adjustment = min(self.bpm_adjustment + 5, 50)  # Máximo +50
        self.actualizar_bpm_display()
        if self.metronomo.running:
            self.metronomo.bpm = self.current_bpm + self.bpm_adjustment

    def disminuir_bpm(self):
        """Disminuye el BPM en 5 unidades."""
        self.bpm_adjustment = max(self.bpm_adjustment - 5, -50)  # Mínimo -50
        self.actualizar_bpm_display()
        if self.metronomo.running:
            self.metronomo.bpm = self.current_bpm + self.bpm_adjustment

    def actualizar_bpm_display(self):
        """Actualiza la visualización del BPM."""
        bpm_total = self.current_bpm + self.bpm_adjustment
        ajuste_texto = f" ({self.bpm_adjustment:+d})" if self.bpm_adjustment != 0 else ""
        self.label_bpm.config(text=f"{bpm_total} BPM{ajuste_texto}")

    def actualizar_timer_visual(self):
        """Actualiza el contador de tiempo visual."""
        if self.metronomo.running and self.tiempo_inicio_ejercicio:
            tiempo_transcurrido = time.time() - self.tiempo_inicio_ejercicio
            tiempo_restante = max(0, self.total_segundos - tiempo_transcurrido)

            minutos = int(tiempo_restante // 60)
            segundos = int(tiempo_restante % 60)

            self.label_timer.config(text=f"{minutos:02d}:{segundos:02d}")

            if tiempo_restante > 0:
                self.timer_visual = self.after(100, self.actualizar_timer_visual)
            else:
                self.label_timer.config(text="00:00")
        else:
            # Mostrar tiempo total cuando no está corriendo
            minutos = int(self.total_segundos // 60)
            segundos = int(self.total_segundos % 60)
            self.label_timer.config(text=f"{minutos:02d}:{segundos:02d}")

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

        # Actualizar título con número de ejercicio
        self.label_titulo.config(text=f"Ejercicio {self.index + 1}/{len(self.ejercicios)}: {ej['Nombre']}")

        # Actualizar icono de favorito
        self.btn_favorito.config(text="⭐" if self.index in self.favoritos else "☆")

        self.texto_label.config(text=texto)
        self.desc_label.config(text=f"{desc} | Total: {total_segundos:.0f}s")
        self.metronomo.stop()
        self.btn_play.config(text="START")
        self.current_bpm = bpm
        self.bpm_adjustment = 0  # Reset al ajuste manual al cambiar de ejercicio
        self.total_segundos = total_segundos
        self.inh_time = inh
        self.exh_time = exh
        self.reps = repeticiones

        # Actualizar displays
        self.actualizar_bpm_display()
        self.actualizar_timer_visual()

        logging.info(f"Mostrando ejercicio {self.index + 1}: {ej['Nombre']}")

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
            # Pausar
            self.metronomo.stop()
            self.btn_play.config(text="START")
            if self.timer:
                self.after_cancel(self.timer)
                self.timer = None
            if self.timer_visual:
                self.after_cancel(self.timer_visual)
                self.timer_visual = None
        else:
            # Iniciar
            bpm_total = self.current_bpm + self.bpm_adjustment
            self.metronomo.start(bpm_total, self.inh_time, self.exh_time, self.reps)
            self.btn_play.config(text="PAUSE")
            self.tiempo_inicio_ejercicio = time.time()
            self.timer = self.after(int(self.total_segundos * 1000), self.auto_stop)
            self.actualizar_timer_visual()

    def auto_stop(self):
        self.metronomo.stop()
        self.btn_play.config(text="START")
        self.timer = None

        # Actualizar estadísticas
        self.estadisticas['ejercicios_completados'] = self.estadisticas.get('ejercicios_completados', 0) + 1
        self.estadisticas['tiempo_total_segundos'] = self.estadisticas.get('tiempo_total_segundos', 0) + int(self.total_segundos)
        self.estadisticas['fecha_ultima_sesion'] = datetime.now().isoformat()

        # Estadísticas por nivel
        nivel = int(self.ejercicios[self.index].get('Nivel', 1))
        if 'ejercicios_por_nivel' not in self.estadisticas:
            self.estadisticas['ejercicios_por_nivel'] = {}
        self.estadisticas['ejercicios_por_nivel'][str(nivel)] = self.estadisticas['ejercicios_por_nivel'].get(str(nivel), 0) + 1

        self.save_estadisticas()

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
        if self.modo_aleatorio:
            # Seleccionar ejercicio aleatorio (diferente al actual)
            indices_posibles = [i for i in range(len(self.ejercicios)) if i != self.index]
            if self.filtro_nivel_activo:
                indices_posibles = [i for i in indices_posibles
                                   if int(self.ejercicios[i].get('Nivel', 1)) == self.filtro_nivel_activo]
            if indices_posibles:
                self.index = random.choice(indices_posibles)
        else:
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
        if self.timer_visual:
            self.after_cancel(self.timer_visual)

        # Guardar todos los datos
        self.save_progreso()
        self.save_estadisticas()
        self.save_favoritos()
        self.save_configuracion()

        logging.info("Aplicación cerrada correctamente")
        self.destroy()

# ----------------------------
# Punto de entrada
# ----------------------------
if __name__ == "__main__":
    app = App()
    app.mainloop()
