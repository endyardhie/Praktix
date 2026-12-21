"""Exercise the packaged executable, native menu, install/update/uninstall on Windows."""
import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import winreg
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
CLSID = '{A76BBA8F-5815-4D22-B548-9F562B0C8D71}'


def execute(command, **kwargs):
    result = subprocess.run([str(x) for x in command], timeout=180, **kwargs)
    assert result.returncode == 0, (command, result.returncode)


def check_app(app, folder):
    execute([app, '--self-check'])
    # Multi-image UTF-8 requests use the same protocol as the Explorer extension.
    sources = []
    for name in ('foto ü & [1].png', 'gambar 日本語.png'):
        source = folder / name
        Image.new('RGBA', (48, 30), (20, 120, 160, 100)).save(source)
        sources.append(source)
    originals = [p.read_bytes() for p in sources]
    for fmt in ('avif', 'jpg', 'pdf', 'png', 'webp'):
        for mode in ('high', 'standard', 'small'):
            request = folder / 'request.json'
            request.write_text(json.dumps({'format': fmt, 'mode': mode, 'files': [str(p) for p in sources], 'no_gui': True}, ensure_ascii=False), encoding='utf-8')
            execute([app, '--request', request])
            assert not request.exists(), 'Request file must be cleaned up'
            for source in sources:
                target = source.with_name(source.stem + '-' + mode + '.' + fmt)
                assert target.stat().st_size > 0, target
                if fmt == 'pdf':
                    from pypdf import PdfReader
                    assert len(PdfReader(target).pages) == 1
                elif fmt != 'avif':
                    with Image.open(target) as result:
                        result.load()
                        assert result.size == (48, 30)
    for source, original in zip(sources, originals):
        assert source.read_bytes() == original
    pdfs = [p.with_name(p.stem + '-high.pdf') for p in sources]
    for mode in ('high', 'standard', 'small'):
        request = folder / 'pdf-request.json'
        request.write_text(json.dumps({'format': 'compress-pdf', 'mode': mode,
            'files': list(map(str, pdfs)), 'no_gui': True}, ensure_ascii=False), encoding='utf-8')
        execute([app, '--request', request])
        assert not request.exists()
        for source in pdfs:
            target = source.with_name(source.stem + '-compress-' + mode + '.pdf')
            assert target.stat().st_size <= source.stat().st_size
            assert len(PdfReader(target).pages) == 1
    execute([ROOT / 'build/shell-test.exe', *sources, pdfs[0]])
    # Real COM activation uses the registered in-process shell DLL.
    ole32 = ctypes.OleDLL('ole32')
    ole32.CoInitialize(None)
    class GUID(ctypes.Structure):
        _fields_ = [('a', ctypes.c_ulong), ('b', ctypes.c_ushort), ('c', ctypes.c_ushort), ('d', ctypes.c_ubyte * 8)]
    clsid, iid = GUID(), GUID()
    ole32.CLSIDFromString(CLSID, ctypes.byref(clsid))
    ole32.CLSIDFromString('{000214E4-0000-0000-C000-000000000046}', ctypes.byref(iid))
    instance = ctypes.c_void_p()
    ole32.CoCreateInstance(ctypes.byref(clsid), None, 1, ctypes.byref(iid), ctypes.byref(instance))
    assert instance.value
    table = ctypes.cast(instance, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(table[2])(instance)
    ole32.CoFreeUnusedLibrariesEx(0, 0)
    ole32.CoUninitialize()


def registry_value(key):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as handle:
        return winreg.QueryValueEx(handle, '')[0]


with tempfile.TemporaryDirectory(prefix='praktix-windows-') as temp:
    folder = Path(temp) / 'Gambar 日本語 ü'
    folder.mkdir()
    installer = next((ROOT / 'dist').glob('*-Setup.exe'))
    # Install in a path with spaces and Unicode, as a regular per-user app.
    install = folder / 'Aplikasi ü' / 'Praktix'
    execute([installer, '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/DIR=' + str(install), '/LOG=' + str(folder / 'install.log')])
    app = install / 'Praktix.exe'
    assert app.is_file()
    for ext in ('jpg', 'jpeg', 'png', 'webp', 'avif', 'pdf'):
        assert registry_value(r'Software\Classes\SystemFileAssociations\.' + ext + r'\shellex\ContextMenuHandlers\Praktix') == CLSID
    assert registry_value('Software\\Classes\\CLSID\\' + CLSID + r'\InprocServer32') == str(install / 'PraktixShell.dll')
    check_app(app, folder)
    # The file's real Explorer context menu, as the Shell builds it (the CI runner is elevated).
    probe = folder / 'menu probe'; probe.mkdir()
    Image.new('RGB', (8, 8), 'red').save(probe / 'a.png')
    execute([sys.executable, ROOT / 'windows/probe_menu.py', probe / 'a.png'])
    outputs = [p for p in folder.iterdir() if '-high.' in p.name or '-standard.' in p.name or '-small.' in p.name]
    assert len(outputs) == 36
    config = Path(os.environ['LOCALAPPDATA']) / 'Praktix/config/config.json'
    # Test the frozen app's shared settings and bundled font, not only source imports.
    edit = folder / 'Watermark dan bingkai'; edit.mkdir()
    photo = edit / 'foto.png'; Image.new('RGB', (100, 80), 'black').save(photo)
    config.write_text(json.dumps({'watermark_enabled': True, 'watermark_text': 'Praktix ü',
        'watermark_opacity': 100, 'frame_enabled': True, 'frame_width': 5}), encoding='utf-8')
    execute([app, '--format', 'png', 'high', '--no-gui', '--', photo])
    with Image.open(edit / 'foto-high.png') as result:
        assert result.size == (108, 88)
        assert result.getpixel((0, 0))[:3] == (255, 255, 255)
        assert result.crop((4, 4, 104, 84)).convert('RGB').getbbox() is not None
    logo = edit / 'logo.png'; Image.new('RGBA', (20, 10), (255, 0, 0, 128)).save(logo)
    config.write_text(json.dumps({'watermark_enabled': True, 'watermark_type': 'logo',
        'watermark_logo': str(logo), 'watermark_opacity': 50, 'watermark_margin': 0,
        'watermark_scale': 20}), encoding='utf-8')
    execute([app, '--format', 'png', 'high', '--no-gui', '--', photo])
    with Image.open(edit / 'foto-high-1.png') as result:
        assert result.getpixel((99, 79)) == (64, 0, 0, 255)
    # Explicit context actions work with automatic conversion decorations disabled.
    config.write_text(json.dumps({'watermark_text': 'Praktix', 'frame_width': 5}), encoding='utf-8')
    for action, dimensions in [('watermark', (100, 80)), ('frame', (108, 88))]:
        request = edit / 'action.json'
        request.write_text(json.dumps({'format': action, 'mode': 'high', 'no_gui': True, 'files': [str(photo)]}), encoding='utf-8')
        execute([app, '--request', request])
        assert not request.exists()
        with Image.open(edit / ('foto-' + action + '.png')) as result:
            assert result.size == dimensions
    config.write_text('{"speed":8,"threads":1}', encoding='utf-8')
    execute([installer, '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/DIR=' + str(install)])
    assert json.loads(config.read_text()) == {'speed': 8, 'threads': 1}
    execute([install / 'unins000.exe', '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART'])
    assert config.is_file()
    assert not app.exists()
    assert all(p.exists() for p in outputs)
    for ext in ('jpg', 'jpeg', 'png', 'webp', 'avif', 'pdf'):
        try:
            registry_value(r'Software\Classes\SystemFileAssociations\.' + ext + r'\shellex\ContextMenuHandlers\Praktix')
        except FileNotFoundError:
            pass
        else:
            raise AssertionError('Menu registration remains after uninstall: ' + ext)
print('Windows package: 30 image conversions, 6 PDF compressions, Unicode batch, adaptive native menu, COM activation, install, update and uninstall passed.')
