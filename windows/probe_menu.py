"""Print the labels of the Explorer context menu for one file (CI diagnostics)."""
import ctypes
import sys
from pathlib import Path
import pythoncom
import win32gui
from win32com.shell import shell

path = Path(sys.argv[1])
pythoncom.CoInitialize()
desktop = shell.SHGetDesktopFolder()
folder_pidl = desktop.ParseDisplayName(0, None, str(path.parent))[1]
folder = desktop.BindToObject(folder_pidl, None, shell.IID_IShellFolder)
item = folder.ParseDisplayName(0, None, path.name)[1]
handler = folder.GetUIObjectOf(0, [item], shell.IID_IContextMenu, 0)[1]
menu = win32gui.CreatePopupMenu()
handler.QueryContextMenu(menu, 0, 1, 0x7FFF, 0)
labels = []
for index in range(win32gui.GetMenuItemCount(menu)):
    buffer = ctypes.create_unicode_buffer(256)
    ctypes.windll.user32.GetMenuStringW(menu, index, buffer, 256, 0x400)
    labels.append(buffer.value)
print(ascii(labels))
sys.exit(0 if 'Praktix' in labels else 3)
