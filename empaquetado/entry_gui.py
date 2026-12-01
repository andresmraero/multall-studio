"""Entry point of 'Multall Studio.exe' (PyInstaller)."""
import multiprocessing
import sys

if __name__ == "__main__":
    multiprocessing.freeze_support()          # child processes of parallel sweeps start here
    from multall_gui.__main__ import main
    sys.exit(main())
