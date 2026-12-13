"""Packaged Windows entry point for Praktix."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import desktop
if __name__ == "__main__":
    raise SystemExit(desktop.main())
