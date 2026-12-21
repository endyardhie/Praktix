"""Per-user app, menu entry and uninstaller, with backup and rollback."""
import ast
import base64
import datetime
import json
import os
from pathlib import Path
import re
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
        'GenericName=Pengaturan Praktix',
        'Comment=Atur watermark, bingkai, dan kualitas. Proses file melalui klik kanan.',
        'Exec=' + desktop_command(launcher), 'Icon=' + str(icon).replace('\\', '\\\\'),
        'Terminal=false', 'Categories=Graphics;Utility;',
        'Keywords=Praktix;gambar;image;PDF;convert;compress;watermark;bingkai;',
        'StartupWMClass=Praktix', 'Actions=Settings;Uninstall;', '',
        '[Desktop Action Settings]', 'Name=Pengaturan Praktix',
        'Exec=' + desktop_command(launcher, '--settings'), '',
        '[Desktop Action Uninstall]', 'Name=Hapus Praktix',
        'Exec=' + desktop_command(launcher, '--uninstall'), ''])


def service_menu(source, script, icon, kind):
    """KDE service menu (read by Arke and Dolphin), built from the action list in cosmic_menu.py."""
    name = 'PDF_ACTIONS' if kind == 'pdf' else 'IMAGE_ACTIONS'
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') == name:
            actions = ast.literal_eval(node.value)
    ids = [action_id.replace(':', '-') for action_id, _label, _description in actions]
    mime = 'application/pdf;' if kind == 'pdf' else 'image/jpeg;image/png;image/webp;image/avif;'
    lines = ['[Desktop Entry]', 'Type=Service', 'X-KDE-ServiceTypes=KonqPopupMenu/Plugin',
             'MimeType=' + mime, 'X-KDE-Submenu=Praktix', 'Actions=' + ';'.join(ids) + ';']
    for key, (action_id, label, _description) in zip(ids, actions):
        lines += ['', '[Desktop Action ' + key + ']', 'Name=' + label, 'Icon=' + str(icon).replace('\\', '\\\\'),
                  'Exec=' + desktop_command('/usr/bin/python3', str(script), '--action', action_id) + ' %F']
    return '\n'.join(lines) + '\n'


def nautilus_extension(source):
    """GNOME Files variant of the Nemo menu. nautilus-python has already loaded the right API version."""
    return source.replace('gi.require_version("Nemo", "3.0")\n', '').replace('Nemo', 'Nautilus')


def ron_string(value):
    return '"' + value.replace('\\', '\\\\').replace('"', '\\"') + '"'


def cosmic_context_actions_path():
    config_root = Path(os.environ.get('XDG_CONFIG_HOME', Path.home() / '.config'))
    return config_root / 'cosmic/com.system76.CosmicFiles/v1/context_actions'


def cosmic_context_action_entry(menu_launcher):
    launcher = str(menu_launcher)
    if any(ord(char) < 32 for char in launcher):
        raise ValueError('Lokasi aplikasi mengandung karakter kontrol')
    # Quote executable for shlex::split; keep %F unquoted per Freedesktop spec.
    exec_line = '"' + launcher.replace('\\', '\\\\').replace('"', '\\"') + '" %F'
    return '\n'.join([
        '    (',
        '        name: "Praktix",',
        '        confirm: false,',
        '        selection: Files,',
        '        steps: [',
        '            ' + ron_string(exec_line) + ',',
        '        ],',
        '    ),',
    ])


def _skip_ws_and_comments(text, pos, end):
    while pos < end:
        char = text[pos]
        if char.isspace():
            pos += 1
        elif text[pos:pos + 2] == '//':
            newline = text.find('\n', pos + 2, end)
            pos = end if newline == -1 else newline + 1
        elif text[pos:pos + 2] == '/*':
            close = text.find('*/', pos + 2, end)
            if close == -1:
                raise RuntimeError('File context_actions COSMIC Files memiliki komentar yang tidak ditutup.')
            pos = close + 2
        else:
            break
    return pos


def parse_ron_list_items(text):
    """Extract top-level RON list item substrings without external dependencies."""
    length = len(text)
    start = _skip_ws_and_comments(text, 0, length)
    if start == length:
        return []
    if text[start] != '[':
        raise RuntimeError('Format context_actions COSMIC Files tidak dikenali (tidak dimulai dengan "[").')
    items = []
    pos = start + 1
    item_start = pos
    depth = 0
    in_string = False
    escaped = False
    list_end = None
    while pos < length:
        char = text[pos]
        if in_string:
            if escaped:
                escaped = False
            elif char == '\\':
                escaped = True
            elif char == '"':
                in_string = False
            pos += 1
            continue
        if text[pos:pos + 2] == '//':
            newline = text.find('\n', pos + 2, length)
            pos = length if newline == -1 else newline + 1
            continue
        if text[pos:pos + 2] == '/*':
            close = text.find('*/', pos + 2, length)
            if close == -1:
                raise RuntimeError('File context_actions COSMIC Files memiliki komentar yang tidak ditutup.')
            pos = close + 2
            continue
        if char == '"':
            in_string = True
        elif char in '([{':
            depth += 1
        elif char in ')]}':
            if depth == 0 and char == ']':
                raw = text[item_start:pos].strip()
                if raw:
                    items.append(raw)
                list_end = pos + 1
                break
            if depth == 0:
                raise RuntimeError('Format context_actions COSMIC Files tidak seimbang.')
            depth -= 1
        elif char == ',' and depth == 0:
            raw = text[item_start:pos].strip()
            if raw:
                items.append(raw)
            item_start = pos + 1
        pos += 1
    if list_end is None:
        raise RuntimeError('Format context_actions COSMIC Files tidak ditutup dengan "]".')
    trailing = _skip_ws_and_comments(text, list_end, length)
    if trailing != length:
        raise RuntimeError('Format context_actions COSMIC Files memiliki data tambahan setelah "]".')
    return items


def is_praktix_cosmic_entry(item):
    return bool(re.search(r'\bname\s*:\s*"Praktix"', item)) and 'praktix-menu' in item


def update_cosmic_context_actions(existing_text, menu_launcher, action):
    """Return updated RON text for context_actions, or None if the file should be removed."""
    items = [] if not existing_text else parse_ron_list_items(existing_text)
    kept = [item for item in items if not is_praktix_cosmic_entry(item)]
    if action == 'uninstall':
        if not kept:
            return None
        if len(kept) == len(items):
            return existing_text
        body = '\n'.join('    ' + item.rstrip().rstrip(',') + ',' for item in kept)
        return '[\n' + body + '\n]\n'
    entry = cosmic_context_action_entry(menu_launcher)
    formatted = ['    ' + item.rstrip().rstrip(',') + ',' for item in kept]
    formatted.append(entry)
    return '[\n' + '\n'.join(formatted) + '\n]\n'


def resolve_file_managers(requested='auto'):
    if requested in (None, '', 'auto'):
        found = []
        if shutil.which('nemo'):
            found.append('nemo')
        if shutil.which('cosmic-files'):
            found.append('cosmic')
        if shutil.which('nautilus'):
            found.append('nautilus')
        return tuple(found) if found else ('nemo',)
    if requested == 'both':
        return ('nemo', 'cosmic')
    chosen = tuple(requested.split(','))
    if all(name in ('nemo', 'cosmic', 'nautilus') for name in chosen):
        return chosen
    raise ValueError('Pengelola file tidak dikenal: ' + str(requested))


def installed_paths(file_managers=None):
    data = Path(os.environ.get('XDG_DATA_HOME', Path.home() / '.local/share'))
    app = data / 'praktix'
    selected = set(resolve_file_managers() if file_managers is None else file_managers)
    paths = {
        'convert.py': app / 'convert.py',
        'desktop.py': app / 'desktop.py',
        'praktix': Path.home() / '.local/bin/praktix',
        'logo.png': app / 'logo.png',
        'uninstall.py': app / 'uninstall.py',
        'cosmic_menu.py': app / 'cosmic_menu.py',
        'praktix-image.desktop': data / 'kio/servicemenus/praktix-image.desktop',
        'praktix-pdf.desktop': data / 'kio/servicemenus/praktix-pdf.desktop',
        'praktix.desktop': data / 'applications/io.github.endyardhie.Praktix.desktop',
    }
    if 'nemo' in selected:
        paths['nemo_praktix.py'] = data / 'nemo-python/extensions/nemo_praktix.py'
    if 'nautilus' in selected:
        paths['nautilus_praktix.py'] = data / 'nautilus-python/extensions/nautilus_praktix.py'
    if 'cosmic' in selected:
        paths['praktix-menu'] = Path.home() / '.local/bin/praktix-menu'
    return paths


def manage(assets, action, file_managers=None):
    if action not in ('install', 'uninstall'):
        raise ValueError('Aksi tidak dikenal: ' + action)
    if action == 'uninstall':
        selected = ('nemo', 'cosmic', 'nautilus')
    elif file_managers is None:
        selected = resolve_file_managers('auto')
    elif isinstance(file_managers, str):
        selected = resolve_file_managers(file_managers)
    else:
        selected = tuple(file_managers)
    paths = installed_paths(selected)
    data = paths['convert.py'].parent.parent
    config = Path(os.environ.get('XDG_CONFIG_HOME', Path.home() / '.config')) / 'praktix/config.json'
    cosmic_actions_path = cosmic_context_actions_path() if 'cosmic' in selected else None
    cosmic_updated = None
    cosmic_existed = False
    if action == 'install':
        syntax_files = ['convert.py', 'desktop.py', 'uninstall.py', 'cosmic_menu.py']
        if 'nemo' in selected:
            syntax_files.append('nemo_praktix.py')
        for name in syntax_files:
            ast.parse(assets[name])
        defaults = json.loads(assets['config.json'])
        assets = dict(assets)
        assets['nautilus_praktix.py'] = nautilus_extension(assets['nemo_praktix.py'])
        assets['logo.png'] = base64.b64decode(assets['logo.png'], validate=True)
        assets['praktix'] = '#!/usr/bin/env bash\nexec /usr/bin/python3 ' + shlex.quote(str(paths['desktop.py'])) + ' "$@"\n'
        assets['praktix.desktop'] = desktop_entry(paths['praktix'], paths['logo.png'])
        for kind in ('image', 'pdf'):
            assets['praktix-%s.desktop' % kind] = service_menu(assets['cosmic_menu.py'], paths['cosmic_menu.py'], paths['logo.png'], kind)
        if 'cosmic' in selected:
            assets['praktix-menu'] = '#!/usr/bin/env bash\nexec /usr/bin/python3 ' + shlex.quote(str(paths['cosmic_menu.py'])) + ' "$@"\n'
    if cosmic_actions_path is not None:
        if cosmic_actions_path.is_symlink() or any(parent.is_symlink() for parent in (cosmic_actions_path.parent, cosmic_actions_path.parent.parent) if parent.exists()):
            raise RuntimeError('Target COSMIC Files berupa symlink; tidak diubah: ' + str(cosmic_actions_path))
        if cosmic_actions_path.exists():
            if not cosmic_actions_path.is_file():
                raise RuntimeError('Target COSMIC Files bukan file: ' + str(cosmic_actions_path))
            cosmic_existed = True
            existing_cosmic = cosmic_actions_path.read_text(encoding='utf-8')
            cosmic_updated = update_cosmic_context_actions(existing_cosmic, paths['praktix-menu'], action)
        elif action == 'install':
            cosmic_updated = update_cosmic_context_actions('', paths['praktix-menu'], 'install')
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
    if cosmic_existed and cosmic_actions_path is not None and (action == 'install' or cosmic_updated != existing_cosmic):
        if backup is None:
            backup_root = data / 'praktix-backups'
            backup_root.mkdir(parents=True, exist_ok=True)
            backup = Path(tempfile.mkdtemp(prefix=datetime.datetime.now().strftime('%Y%m%d-%H%M%S-'), dir=backup_root))
        shutil.copy2(cosmic_actions_path, backup / 'cosmic_context_actions')
    changed = []
    cosmic_changed = False
    created_config = False
    try:
        for key, path in paths.items():
            if action == 'install':
                atomic_write(path, assets[key], 0o755 if key in ('praktix', 'praktix-menu') or key.startswith('praktix-') else 0o644)
            else:
                path.unlink(missing_ok=True)
            changed.append((key, path))
        if cosmic_actions_path is not None:
            if action == 'install':
                atomic_write(cosmic_actions_path, cosmic_updated, 0o644)
                cosmic_changed = True
            elif cosmic_existed:
                if cosmic_updated is None:
                    cosmic_actions_path.unlink(missing_ok=True)
                    cosmic_changed = True
                elif cosmic_updated != existing_cosmic:
                    atomic_write(cosmic_actions_path, cosmic_updated, 0o644)
                    cosmic_changed = True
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
        if cosmic_changed and cosmic_actions_path is not None:
            saved_cosmic = backup / 'cosmic_context_actions' if backup else None
            if saved_cosmic and saved_cosmic.exists():
                os.replace(saved_cosmic, cosmic_actions_path)
            else:
                cosmic_actions_path.unlink(missing_ok=True)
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
        if 'nemo' in selected:
            print('Menu Nemo: Praktix > Konversi Gambar / Kompres PDF')
        if 'nautilus' in selected:
            print('Menu Files (GNOME): klik kanan file > Praktix')
        if 'cosmic' in selected:
            print('Menu COSMIC Files: klik kanan file > Praktix')
            print('Aksi COSMIC Files:', cosmic_actions_path)
        print('Pengaturan:', config)
        print('Menu Arke / Dolphin: klik kanan file > More options > Praktix')
        print('CLI:', paths['praktix'])
        print('Uninstall: Praktix > Aplikasi > Hapus Praktix')
    else:
        print('Aplikasi, pintasan, dan menu Praktix dihapus.')
        print('Gambar, PDF, konfigurasi, log, dan backup tetap tersimpan.')
