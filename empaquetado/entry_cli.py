"""Entry point of 'multall_tool.exe', the command line (PyInstaller)."""
import multiprocessing
import sys

if __name__ == "__main__":
    multiprocessing.freeze_support()
    from multall_tool.__main__ import main
    sys.exit(main())
