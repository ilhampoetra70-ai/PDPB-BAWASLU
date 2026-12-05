"""Writable application data stays beside the executable in portable mode."""
import os
from pathlib import Path
import sys


def portable_root():
    root = Path(sys.executable).resolve().parent
    return root if getattr(sys, 'frozen', False) and (root/'portable.mode').is_file() else None


def data_directory():
    root = portable_root()
    return root/'data' if root else Path(os.getenv('LOCALAPPDATA') or Path.home()/'AppData/Local')/'PDPB_Bawaslu_PySide6'


def prepare_portable():
    if portable_root() is None:
        return
    data = data_directory()
    for directory in (data, data/'logs', data/'cache/matplotlib', data/'cache/temp'):
        directory.mkdir(parents=True, exist_ok=True)
    os.environ['MPLCONFIGDIR'] = str(data/'cache/matplotlib')
    os.environ['TEMP'] = os.environ['TMP'] = str(data/'cache/temp')


def map_library_paths(value, base, *, encode=False):
    """Only source references are relative; original_path remains historical provenance."""
    if isinstance(value, list):
        return [map_library_paths(item, base, encode=encode) for item in value]
    if not isinstance(value, dict):
        return value
    result = {}
    for key,item in value.items():
        if key in ('path','file') and isinstance(item,str) and item:
            path = Path(item)
            if encode:
                try:
                    item = path.resolve().relative_to(base.resolve()).as_posix()
                except ValueError:
                    pass
            elif not path.is_absolute():
                item = str((base/path).resolve())
            result[key] = item
        else:
            result[key] = map_library_paths(item, base, encode=encode)
    return result
