# -*- coding: utf-8 -*-
# config.py
# Configuración centralizada para LoCu
# Autor: el_elfo_3d

import os
from pathlib import Path

# Directorio base de la aplicación
BASE_DIR = Path(__file__).parent

# Archivos de datos - pueden ser configurados mediante variables de entorno
CSV_FILE = os.getenv('LOCU_CSV_FILE', str(BASE_DIR / 'ejercicioprueba.csv'))
PROGRESO_FILE = os.getenv('LOCU_PROGRESO_FILE', str(BASE_DIR / 'progreso.json'))
LOG_FILE = os.getenv('LOCU_LOG_FILE', str(BASE_DIR / 'locu.log'))

# Configuración de logging
LOG_LEVEL = os.getenv('LOCU_LOG_LEVEL', 'INFO')

# Constantes de validación
MIN_BPM = 1
MAX_BPM = 300
MIN_NIVEL = 1

# Configuración de UI (para futuras extensiones)
DEFAULT_WINDOW_WIDTH = 800
DEFAULT_WINDOW_HEIGHT = 600
MIN_WINDOW_WIDTH = 600
MIN_WINDOW_HEIGHT = 450
