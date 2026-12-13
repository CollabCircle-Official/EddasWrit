# PyInstaller specification for the local Python API sidecar.
from PyInstaller.utils.hooks import collect_submodules


hiddenimports = collect_submodules("eddas_writ")

a = Analysis(
    ["backend_entry.py"],
    pathex=[".."],
    hiddenimports=hiddenimports,
    datas=[],
    excludes=["eddas_writ.web_static"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, name="eddas-writ-backend", console=False)
