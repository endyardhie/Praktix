"""Per-user app, menu entry and uninstaller, with backup and rollback."""
import ast
import base64
import datetime
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile


def atomic_write(path, content, mode=0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, name = tempfile.mkstemp(prefix='.praktix-install-', dir=path.parent)
    try:
        with os.fdopen(descriptor, 'wb') as stream:
            stream.write(content.encode('utf-8') if isinstance(content, str) else content)
        os.chmod(name, mode)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def desktop_command(path, *arguments):
    # Exec quoting first, then desktop-entry string escaping (two separate layers).
    parts = []
    for value in (str(path), *arguments):
        if any(ord(char) < 32 for char in value):
            raise ValueError('Lokasi aplikasi mengandung karakter kontrol')
        value = value.replace('%', '%%')
        for char in ('\\', '"', '`', '$'):
            value = value.replace(char, '\\' + char)
        parts.append('"' + value + '"')
    return ' '.join(parts).replace('\\', '\\\\')


def desktop_entry(launcher, icon):
    return '\n'.join([
        '[Desktop Entry]', 'Type=Application', 'Name=Praktix',
        'GenericName=Konversi Gambar dan Kompres PDF',
        'Comment=File Beres. Kerja Praktis. — Konversi, watermark, bingkai, dan pengaturan',
        'Exec=' + desktop_command(launcher), 'Icon=' + str(icon).replace('\\', '\\\\'),
        'Terminal=false', 'Categories=Graphics;Utility;',
        'Keywords=Praktix;gambar;image;PDF;convert;compress;watermark;bingkai;',
        'StartupWMClass=Praktix', 'Actions=Settings;Uninstall;', '',
        '[Desktop Action Settings]', 'Name=Pengaturan Praktix',
        'Exec=' + desktop_command(launcher, '--settings'), '',
        '[Desktop Action Uninstall]', 'Name=Hapus Praktix',
        'Exec=' + desktop_command(launcher, '--uninstall'), ''])


def installed_paths():
    data = Path(os.environ.get('XDG_DATA_HOME', Path.home() / '.local/share'))
    app = data / 'praktix'
    return {
        'convert.py': app / 'convert.py', 'desktop.py': app / 'desktop.py',
        'nemo_praktix.py': data / 'nemo-python/extensions/nemo_praktix.py',
        'praktix': Path.home() / '.local/bin/praktix',
        'logo.png': app / 'logo.png', 'uninstall.py': app / 'uninstall.py',
        'praktix.desktop': data / 'applications/io.github.endyardhie.Praktix.desktop'}


def manage(assets, action):
    paths = installed_paths()
    data = paths['convert.py'].parent.parent
    config = Path(os.environ.get('XDG_CONFIG_HOME', Path.home() / '.config')) / 'praktix/config.json'
    if action not in ('install', 'uninstall'):
        raise ValueError('Aksi tidak dikenal: ' + action)
    if action == 'install':
        for name in ('convert.py', 'nemo_praktix.py', 'desktop.py', 'uninstall.py'):
            ast.parse(assets[name])
        defaults = json.loads(assets['config.json'])
        assets = dict(assets)
        assets['logo.png'] = base64.b64decode(assets['logo.png'], validate=True)
        assets['praktix'] = '#!/usr/bin/env bash\nexec /usr/bin/python3 ' + shlex.quote(str(paths['desktop.py'])) + ' "$@"\n'
        assets['praktix.desktop'] = desktop_entry(paths['praktix'], paths['logo.png'])
    backup = None
    for key, path in paths.items():
        if path.is_symlink() or path.parent == data / 'praktix' and path.parent.is_symlink():
            raise RuntimeError('Target berupa symlink; tidak diubah: ' + str(path))
        if path.exists():
            if not path.is_file():
                raise RuntimeError('Target bukan file: ' + str(path))
            if backup is None:
                backup_root = data / 'praktix-backups'
                backup_root.mkdir(parents=True, exist_ok=True)
                backup = Path(tempfile.mkdtemp(prefix=datetime.datetime.now().strftime('%Y%m%d-%H%M%S-'), dir=backup_root))
            shutil.copy2(path, backup / key)
    changed = []
    created_config = False
    try:
        for key, path in paths.items():
            if action == 'install':
                atomic_write(path, assets[key], 0o755 if key == 'praktix' else 0o644)
            else:
                path.unlink(missing_ok=True)
            changed.append((key, path))
        if action == 'install':
            config.parent.mkdir(parents=True, exist_ok=True)
            try:
                with config.open('x', encoding='utf-8') as stream:
                    created_config = True
                    json.dump(defaults, stream, indent=2)
                    stream.write('\n')
            except FileExistsError:
                pass
    except BaseException:
        for key, path in reversed(changed):
            saved = backup / key if backup else None
            if saved and saved.exists():
                os.replace(saved, path)
            else:
                path.unlink(missing_ok=True)
        if created_config:
            config.unlink(missing_ok=True)
        raise
    database = shutil.which('update-desktop-database')
    if database:
        subprocess.run([database, str(paths['praktix.desktop'].parent)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    if backup:
        print('Backup:', backup)
    if action == 'install':
        print('Aplikasi: cari Praktix di daftar aplikasi.')
        print('Menu Nemo: Praktix > Konversi Gambar / Kompres PDF')
        print('Pengaturan:', config)
        print('CLI:', paths['praktix'])
        print('Uninstall: Praktix > Aplikasi > Hapus Praktix')
    else:
        print('Aplikasi, pintasan, dan menu Praktix dihapus.')
        print('Gambar, PDF, konfigurasi, log, dan backup tetap tersimpan.')
