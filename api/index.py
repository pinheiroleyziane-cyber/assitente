import sys
import os

# Adiciona a pasta raiz ao path de importação
root_dir = os.path.dirname(os.path.dirname(__file__))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from app.main import app
