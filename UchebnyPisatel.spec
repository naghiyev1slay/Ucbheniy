# Сборка «Учебного писателя» в .exe. Запускается из BUILD_EXE.bat.
from PyInstaller.utils.hooks import collect_data_files, collect_submodules


def safe_sub(name):
    try:
        return collect_submodules(name)
    except Exception:
        return []


hidden = (safe_sub("uvicorn") + safe_sub("webview") + safe_sub("anthropic") + safe_sub("pygments") + safe_sub("openpyxl")
          + ["clr", "win32com", "win32com.client", "pythoncom", "pywintypes", "multipart", "python_multipart",
             "pillow_heif", "matplotlib.backends.backend_agg",
             "codetools", "office", "textru", "plagiat", "quality", "sources_db", "gost_frame", "hub", "diagrams", "pptx_export",
             "docx_export", "docx_tools", "backup", "history", "runner", "usage", "storage", "llm",
             "difflib", "hashlib", "base64", "ctypes", "shutil", "pypdf", "PIL", "win32api", "win32con", "win32gui"])
datas = [("static", "static"), ("srv", "srv"), ("VERSION", "."), ("README.md", "."), ("icon.ico", ".")]
for pkg in ("docx", "pptx", "webview", "certifi", "openpyxl"):
    try:
        datas += collect_data_files(pkg)
    except Exception:
        pass

a = Analysis(["main.py"], pathex=["."], datas=datas, hiddenimports=hidden,
             # docx и pptx ищут шаблоны по путям относительно своих модулей, поэтому кладём их файлами
             module_collection_mode={"docx": "py", "pptx": "py"},
             excludes=["tkinter", "PyQt5", "PyQt6", "PySide2", "PySide6", "IPython", "pytest", "notebook", "pandas", "pyarrow", "scipy", "torch", "tensorflow", "cv2"])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="Учебный писатель", icon="icon.ico",
          console=False, upx=False)
coll = COLLECT(exe, a.binaries, a.datas, name="UchebnyPisatel", upx=False)
