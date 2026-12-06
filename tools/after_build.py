"""После сборки: переносит твои данные в папку с .exe и создаёт ярлык на рабочем столе."""
import shutil
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
dist = root / "dist" / "UchebnyPisatel"
if not dist.exists():
    sys.exit("Нет папки dist\\UchebnyPisatel, сборка не удалась")
for name in ("data", "Готовые работы"):
    src = root / name
    if src.exists():
        shutil.copytree(src, dist / name, dirs_exist_ok=True)
if (root / "prompts.json").exists():
    shutil.copy2(root / "prompts.json", dist / "prompts.json")
exe = dist / "Учебный писатель.exe"
try:
    import win32com.client
    shell = win32com.client.Dispatch("WScript.Shell")
    desktop = Path(shell.SpecialFolders("Desktop"))
    lnk = shell.CreateShortCut(str(desktop / "Учебный писатель.lnk"))
    lnk.TargetPath = str(exe)
    lnk.WorkingDirectory = str(dist)
    lnk.IconLocation = str(exe)
    lnk.save()
    print("Ярлык «Учебный писатель» создан на рабочем столе")
except Exception as e:  # noqa: BLE001
    print("Ярлык создать не получилось:", e)
print("Готово:", dist)
