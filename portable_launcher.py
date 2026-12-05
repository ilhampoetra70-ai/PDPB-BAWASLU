"""Windowed entry point for the Windows portable distribution."""
from pathlib import Path
import os
import sys
import traceback

from app_paths import prepare_portable, portable_root, data_directory


def main():
    try:
        if sys.platform == 'win32':
            try:
                import ctypes
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Bawaslu.RekapPDPB.Desktop")
            except Exception:
                pass
        prepare_portable()
        if portable_root():
            stream = (data_directory()/'logs/aplikasi.log').open('a',encoding='utf-8',buffering=1)
            sys.stdout = sys.stderr = stream
        if len(sys.argv)==3 and sys.argv[1]=='--self-test':
            from portable_check import run
            return run(Path(sys.argv[2]))
        from Aplikasi_PDPB_PySide6 import main as launch
        launch()
        return 0
    except Exception:
        message = traceback.format_exc()
        if sys.stderr:
            sys.stderr.write(message+'\n')
        if '--self-test' not in sys.argv:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None,
                'Aplikasi belum dapat dibuka. Pastikan seluruh isi ZIP sudah diekstrak dan folder dapat ditulis.\n'
                'Rincian kesalahan tersimpan di data\\logs\\aplikasi.log.\n\n'+str(message.splitlines()[-1]),
                'Rekap PDPB',0x10)
        return 1


if __name__=='__main__':
    sys.exit(main())
