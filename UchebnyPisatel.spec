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
             "codetools", "office", "askills", "studykit", "consistency", "qcheck", "labkit", "fileprops", "preflight", "srcverify", "srcreport", "logsafe", "secretstore", "qreport", "grammar", "procguard", "skillmat",  "textru", "plagiat", "quality", "sources_db", "gost_frame", "hub", "diagrams", "pptx_export",
             "docx_export", "docx_tools", "backup", "history", "runner", "usage", "storage", "llm",
             "difflib", "hashlib", "base64", "ctypes", "shutil", "pypdf", "PIL", "win32api", "win32con", "win32gui"])
datas = [("static", "static"), ("srv", "srv"), ("academic_skills", "academic_skills"), ("docs/oss_candidates.json", "docs"), ("VERSION", "."), ("README.md", "."), ("icon.ico", "."),
         ("THIRD_PARTY_NOTICES.md", "."), ("docs/USER_GUIDE.md", "docs")]
# 2.3.4: в .exe попадают и тексты лицензий библиотек (папки *.dist-info с LICENSE): MIT, BSD и Apache требуют их сохранять
from PyInstaller.utils.hooks import copy_metadata
for pkg in ("fastapi", "starlette", "uvicorn", "python-multipart", "anthropic", "httpx", "httpcore", "anyio", "pydantic", "pydantic-core",
            "python-docx", "lxml", "pypdf", "python-pptx", "pillow", "matplotlib", "numpy", "pygments", "openpyxl", "certifi",
            "idna", "sniffio", "h11", "jiter", "distro", "typing-extensions", "et-xmlfile", "XlsxWriter", "pywebview", "contourpy",
            "cycler", "fonttools", "kiwisolver", "packaging", "pyparsing", "python-dateutil", "six", "annotated-types", "click"):
    try:
        datas += copy_metadata(pkg)
    except Exception:
        pass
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
