from pathlib import Path
import sys

RES = Path(__file__).resolve().parent
DATA = Path(sys.executable).resolve().parent if getattr(sys, 'frozen', False) else RES
