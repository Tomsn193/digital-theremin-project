"""
AD-HTC Fuel-Enhanced Gas Cycle — Entry Point
Run:  python main.py
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from ui.app import ADHTCApp

if __name__ == "__main__":
    app = ADHTCApp()
    app.mainloop()
