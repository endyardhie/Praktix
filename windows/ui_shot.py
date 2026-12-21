import sys, time, os, tempfile, tkinter as tk
os.environ['XDG_CONFIG_HOME'] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import desktop
from PIL import ImageGrab
theme, tab, out = sys.argv[1], sys.argv[2], sys.argv[3]
root = tk.Tk(className='Praktix'); root.geometry('+0+0')
app = desktop.App(root, tab); app.theme_choice.set(theme); app.apply_theme()
if len(sys.argv) > 4:
    app.show_update({'version': '0.6.0', 'size': 30_000_000}, None)
    app.update_asset = {'version': '0.6.0', 'size': 30_000_000}
    app.update_bar.pack(anchor='e', fill='x', pady=(app.px(6), app.px(6)), before=app.update_button)
    app.update_progress = (13_500_000, 30_000_000); app.show_progress()
else:
    app.show_update(None, None)
root.attributes('-topmost', True)
for _ in range(40): root.update(); time.sleep(.05)
x, y, w, h = root.winfo_rootx(), root.winfo_rooty(), root.winfo_width(), root.winfo_height()
try:
    ImageGrab.grab(bbox=(x, y, x + w, y + h)).save(out)
except OSError:
    ImageGrab.grab().crop((x, y, x + w, y + h)).save(out)
print(w, h, app.scale)
root.destroy()
