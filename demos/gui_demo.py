import os
import sys

sys.path.append(os.getcwd())
try:
    from led_interface_gui import start_gui
except ImportError as ie:
    print("import error")
    raise ie

if __name__ == "__main__":
    start_gui()
