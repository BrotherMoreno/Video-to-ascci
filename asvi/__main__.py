import os
import sys

from .app import main

code = main() or 0
try:
    sys.stdout.flush()
    sys.stderr.flush()
except Exception:
    pass
os._exit(code)
