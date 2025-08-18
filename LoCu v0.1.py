# -*- coding: utf-8 -*-
# LoCu v0.1.py
# Aplicación GUI para practicar ejercicios de respiración y locución.
# Autor: EL_ELFO_3D
# Fecha: 2025-08-18

# ---------- IMPORTACIÓN DE MÓDULOS ----------
import tkinter as tk                 # GUI
from tkinter import messagebox       # Diálogos modales
import csv                           # Lectura de tabla de ejercicios
import json                          # Guardar/cargar progreso
import os                            # Comprobar existencia de archivos
import threading                     # Ejecutar metrónomo en paralelo
import time                          # Pausas en el hilo

# ---------- CONSTANTES ----------
CSV_FILE = 'ejercicioprueba.csv'          # Tabla con todos los ejercicios
PROGRESO_FILE = 'progreso.json'          # Guarda el índice del último ejercicio
VERDE_FLUOR = '#39ff14'                  # Color usado para parpadeo visual

# ---------- CLASE METRÓNOMO ----------
class MetronomoHex(tk.Canvas):
    """
    Canvas que muestra un hexágono que cambia de color:
        - Modo normal: secuencia gris → verde → rojo.
        - Modo respiratorio (inh/exh): sólo verde (inhalar) y rojo (exhalar).
    """
    def __init__(self, parent, bpm=60, size=100):
        super().__init__(parent, width=size, height=size,
                         bg='#111111', highlightthickness=0)
        self.size = size
        self.bpm = bpm
        self.step = 0
        self.running = False          # Control de hilo
        self.hexagon = None
        self.colors = ['#111111', '#2e8b57', '#cc0000']  # Colores de estados
        self.draw_hexagon()           # Dibuja el polígono
        self.thread = None            # Referencia al Thread
        # Parámetros que vendrán del ejercicio:
        self.inh_time = 0
        self.exh_time = 0
        self.repeticiones = 1
        self.ciclos_hechos = 0
        self.modo_resp = False        # True si se usa respiración guiada

    # ---------------------------
    def draw_hexagon(self):
        """Dibuja el polígono hexagonal centrado."""
        self.delete("all")
        s = self.size // 2
        coords = [
            s, 10, s + 40, 30, s + 40, 70, s, 90, s - 40, 70, s - 40, 30
        ]
        self.hexagon = self.create_polygon(
            coords, fill=self.colors[0], outline='#ffffff'
        )

    # ---------------------------
    def start(self, bpm, inh=0, exh=0, reps=1):
        """
        Arranca el metrónomo.
        - Si inh>0 o exh>0 se activa el modo respiratorio.
        - Si no, modo normal por BPM.
        """
        self.bpm = bpm
        self.inh_time = inh
        self.exh_time = exh
        self.repeticiones = reps
        self.ciclos_hechos = 0
        self.modo_resp = (inh > 0 or exh > 0)
        self.running = True
        # Selecciona el bucle adecuado:
        target = self.loop_resp if self.modo_resp else self.loop_normal
        self.thread = threading.Thread(target=target, daemon=True)
        self.thread.start()

    # ---------------------------
    def stop(self):
        """Mata el hilo y deja el gráfico en reposo."""
        self.running = False

    # ---------------------------
    def loop_normal(self):
        """Bucle para modo clásico (pulsos por BPM)."""
        interval = 60 / self.bpm
        while self.running:
            self.step = (self.step + 1) % len(self.colors)
            color = self.colors[self.step]
            # Actualiza el gráfico en el hilo principal (tkinter no es thread-safe)
            self.itemconfig(self.hexagon, fill=color)
            time.sleep(interval)

    # ---------------------------
    def loop_resp(self):
        """Bucle para modo respiratorio: inhala verde, exhala rojo."""
        while self.running and self.ciclos_hechos < self.repeticiones:
            self.itemconfig(self.hexagon, fill=self.colors[1])  # verde
            time.sleep(self.inh_time)
            self.itemconfig(self.hexagon, fill=self.colors[2])  # rojo
            time.sleep(self.exh_time)
            self.ciclos_hechos += 1
        # Al finalizar, color rojo y detener
        self.itemconfig(self.hexagon, fill=self.colors[2])
        self.running = False


# ---------- CLASE PRINCIPAL ----------
class App(tk.Tk):
    """
    Ventana principal:
        - Carga ejercicios desde CSV.
        - Guarda/carga el índice de progreso en JSON.
        - Muestra texto, descripción y controla el metrónomo.
    """
    def __init__(self):
        super().__init__()
        self.title("Ejercicios de Locución")
        self.geometry("800x600")
        self.resizable(False, False)
        self.configure(bg='#111111')
        # Al cerrar la ventana se ejecuta on_close()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

        # Estado interno
        self.ejercicios = []          # Lista de dict
        self.index = 0                # Índice actual
        self.current_bpm = 60         # BPM calculado
        self.total_segundos = 0       # Duración total del ejercicio
        self.timer = None             # after_id para auto-stop
        self._parpadeo_activo = False # Control de parpadeo del botón next
        self._parpadeo_color = VERDE_FLUOR
        self._parpadeo_original = '#222222'

        # Parámetros respiratorios
        self.inh_time = 0
        self.exh_time = 0
        self.reps = 1

        # Carga de datos
        self.load_csv()
        self.load_progreso()

        # Construcción de widgets
        self.create_widgets()

        # Preguntar continuar o reiniciar
        self.after(0, self.iniciar_o_continuar)

    # ---------------------------
    def load_csv(self):
        """Lee ejercicioprueba.csv (delimitado por ;)"""
        with open(CSV_FILE, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f, delimiter=';')
            self.ejercicios = list(reader)

    # ---------------------------
    def load_progreso(self):
        """Carga el índice guardado en progreso.json si existe."""
        if os.path.exists(PROGRESO_FILE):
            with open(PROGRESO_FILE) as f:
                data = json.load(f)
                self.index = data.get('index', 0)
        else:
            self.index = 0

    # ---------------------------
    def save_progreso(self):
        """Guarda el índice actual para continuar después."""
        with open(PROGRESO_FILE, 'w') as f:
            json.dump({'index': self.index}, f)

    # ---------------------------
    def iniciar_o_continuar(self):
        """Diálogo inicial: ¿continuar o empezar desde 0?"""
        respuesta = messagebox.askyesno(
            "Continuar",
            "¿Deseas continuar desde donde lo dejaste?"
        )
        if not respuesta:
            self.index = 0
            self.save_progreso()
        self.mostrar_ejercicio()

    # ---------------------------
    def create_widgets(self):
        """Crea todos los elementos visuales."""
        # Menú desplegable (≡) con lista de ejercicios
        self.menu_btn = tk.Menubutton(
            self, text="≡", font=("Arial", 20), relief=tk.RAISED,
            bg='#222222', fg='#ffffff'
        )
        self.menu_btn.place(x=10, y=10)
        self.menu = tk.Menu(
            self.menu_btn, tearoff=0, bg='#222222', fg='#ffffff'
        )
        self.menu_btn.config(menu=self.menu)
        for i, ej in enumerate(self.ejercicios):
            self.menu.add_command(
                label=f"{i+1}. {ej['Nombre']}",
                command=lambda idx=i: self.ir_a(idx)
            )

        # Metrónomo (esquina superior derecha)
        self.metronomo = MetronomoHex(self, size=100)
        self.metronomo.place(x=650, y=20)

        # Caja del texto principal
        box_ej = tk.Frame(self, bg='#1e1e1e', bd=2, relief=tk.FLAT)
        box_ej.place(x=50, y=140, width=700, height=90)
        self.texto_label = tk.Label(
            box_ej, text="", font=("Arial", 18),
            wraplength=680, justify="center",
            bg='#1e1e1e', fg='#ffffff'
        )
        self.texto_label.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Caja de descripción
        box_desc = tk.Frame(self, bg='#2b2b2b', bd=2, relief=tk.FLAT)
        box_desc.place(x=50, y=250, width=700, height=90)
        self.desc_label = tk.Label(
            box_desc, text="", font=("Arial", 12),
            wraplength=680, bg='#2b2b2b', fg='#cccccc'
        )
        self.desc_label.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Botones de control
        self.btn_frame = tk.Frame(self, bg='#111111')
        self.btn_frame.place(x=300, y=400)

        self.btn_prev = tk.Button(
            self.btn_frame, text="⏮️", font=("Arial", 20),
            command=self.anterior, bg='#222222', fg='#ffffff'
        )
        self.btn_prev.grid(row=0, column=0, padx=10)

        self.btn_play = tk.Button(
            self.btn_frame, text="START", font=("Arial", 14),
            command=self.toggle_play, bg='#222222', fg='#ffffff',
            width=8, height=1
        )
        self.btn_play.grid(row=0, column=1, padx=10)

        self.btn_next = tk.Button(
            self.btn_frame, text="⏭️", font=("Arial", 20),
            command=self.siguiente, bg='#222222', fg='#ffffff'
        )
        self.btn_next.grid(row=0, column=2, padx=10)

        self.btn_retry = tk.Button(
            self.btn_frame, text="🔄", font=("Arial", 20),
            command=self.retry, bg='#222222', fg='#ffffff'
        )
        self.btn_retry.grid(row=0, column=3, padx=10)

    # ---------------------------
    def calcular_bpm(self, ej):
        """
        Calcula BPM cuando no se usan tiempos inh/exh:
        Devuelve BPM directo o 60 / (inh+exh) si están definidos.
        """
        inh = float(ej['Inhalación (s)'])
        exh = float(ej['Exhalación (s)'])
        if inh == 0 and exh == 0:
            return int(ej['BPM'])
        ciclo = inh + exh
        return max(1, round(60 / ciclo))

    # ---------------------------
    def mostrar_ejercicio(self):
        """Refresca la interfaz con el ejercicio actual."""
        ej = self.ejercicios[self.index]

        # Valores del CSV
        bpm = self.calcular_bpm(ej)
        texto = ej['Texto']
        desc = ej['Descripción']
        tiempo_base = float(ej['Tiempo total (s)'])
        repeticiones = int(ej.get('Repeticiones', 1))
        total_segundos = tiempo_base * repeticiones

        inh = float(ej['Inhalación (s)'])
        exh = float(ej['Exhalación (s)'])

        # Añadir info extra a la descripción
        if inh > 0 or exh > 0:
            desc += f" | Inhala: {inh}s · Exhala: {exh}s"
        if repeticiones > 1:
            desc += f" | Repeticiones: {repeticiones}"

        # Actualizar widgets
        self.texto_label.config(text=texto)
        self.desc_label.config(text=f"{desc} | Total: {total_segundos:.0f}s")

        # Resetear metrónomo y botones
        self.metronomo.stop()
        self.btn_play.config(text="START")

        # Guardar valores locales
        self.current_bpm = bpm
        self.total_segundos = total_segundos
        self.inh_time = inh
        self.exh_time = exh
        self.reps = repeticiones

    # ---------------------------
    # Animación visual de botón "siguiente"
    def parpadear_siguiente(self):
        if self._parpadeo_activo:
            return
        self._parpadeo_activo = True
        self._parpadeo_original = self.btn_next['bg']
        self._parpadeo_on()

    def _parpadeo_on(self):
        if not self._parpadeo_activo:
            return
        self.btn_next.config(bg=VERDE_FLUOR)
        self.after(300, self._parpadeo_off)

    def _parpadeo_off(self):
        if not self._parpadeo_activo:
            return
        self.btn_next.config(bg=self._parpadeo_original)
        self.after(300, self._parpadeo_on)

    def detener_parpadeo(self):
        if not self._parpadeo_activo:
            return
        self._parpadeo_activo = False
        self.btn_next.config(bg=self._parpadeo_original)

    # ---------------------------
    def toggle_play(self):
        """START / PAUSE del metrónomo."""
        if self.metronomo.running:
            # Pausar
            self.metronomo.stop()
            self.btn_play.config(text="START")
            if self.timer:
                self.after_cancel(self.timer)
                self.timer = None
        else:
            # Iniciar
            self.metronomo.start(
                self.current_bpm, self.inh_time, self.exh_time, self.reps
            )
            self.btn_play.config(text="PAUSE")
            # Programar auto-stop al terminar
            self.timer = self.after(int(self.total_segundos * 1000), self.auto_stop)

    def auto_stop(self):
        """Cuando se acaba el tiempo se para y parpadea el botón next."""
        self.metronomo.stop()
        self.btn_play.config(text="START")
        self.timer = None
        self.parpadear_siguiente()

    # ---------------------------
    # Navegación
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
        """Repite el mismo ejercicio (resetea)."""
        self.detener_parpadeo()
        self.metronomo.stop()
        self.btn_play.config(text="START")

    def ir_a(self, idx):
        """Salta a cualquier ejercicio vía menú."""
        self.detener_parpadeo()
        self.index = idx
        self.save_progreso()
        self.mostrar_ejercicio()

    # ---------------------------
    def on_close(self):
        """Al cerrar la ventana: guardar progreso y limpiar."""
        self.detener_parpadeo()
        self.metronomo.stop()
        if self.timer:
            self.after_cancel(self.timer)
        self.save_progreso()
        self.destroy()

# ---------- PUNTO DE ENTRADA ----------
if __name__ == "__main__":
    app = App()

    app.mainloop()
