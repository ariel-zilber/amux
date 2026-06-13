import curses
import os
import sys

# Make sibling modules importable when running as `python3 /path/to/tui`
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import App

if __name__ == "__main__":
    curses.wrapper(App().run)
