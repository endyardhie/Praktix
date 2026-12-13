"""Remove only identified legacy app files after Praktix has been verified."""
import datetime
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def candidates():
    home = Path.home()
    data = Path(os.environ.get('XDG_DATA_HOME', home / '.local/share'))
    result = {}
    for base in {data, home / '.local/share'}:
        result[base / 'img2avif/convert.py'] = ('avifenc', 'def prepare(')
        result[base / 'nemo-python/extensions/nemo_img2avif.py'] = ('Nemo', 'img2avif')
        result[base / 'nemo-python/extensions/compress_pdf.py'] = ('CompressPDFExtension', 'gs')
        result[base / 'nemo-python/extensions/nemo_compress_pdf.py'] = ('NemoCompressPDF', 'nemo-compress-pdf')
        result[base / 'nemo/actions/compress-pdf.nemo_action'] = ('Compress PDF', 'gs')
    for name in ('img2avif', 'convert-image'):
        result[home / '.local/bin' / name] = ('python3', 'img2avif/convert.py')
    return result


def migrate():
    data = Path(os.environ.get('XDG_DATA_HOME', Path.home() / '.local/share'))
    app = data / 'praktix'
    launcher = Path.home() / '.local/bin/praktix'
    if not all(path.is_file() for path in (app / 'convert.py', app / 'desktop.py', app / 'uninstall.py', launcher,
                                           data / 'applications/io.github.endyardhie.Praktix.desktop')):
        raise RuntimeError('Praktix belum lengkap; aplikasi lama belum dihapus.')
    # Invoke the actual installed app, using the same Python as its launcher.
    subprocess.run([str(launcher), '--self-check'], check=True)
    selected, skipped = [], []
    for path, markers in candidates().items():
        if path.is_symlink():
            skipped.append(str(path) + ' (symlink)')
            continue
        if not path.exists():
            continue
        if not path.is_file() or not all(marker in path.read_text(encoding='utf-8', errors='replace') for marker in markers):
            skipped.append(str(path) + ' (isi tidak dikenali)')
            continue
        # Do not follow a symlinked app directory to a different installation.
        if any(parent.is_symlink() for parent in path.parents if parent != Path.home()):
            skipped.append(str(path) + ' (folder symlink)')
            continue
        selected.append(path)
    package = subprocess.run(['dpkg-query', '-W', '-f=${Status}', 'nemo-compress-pdf'],
                             capture_output=True, text=True, check=False)
    has_package = package.returncode == 0 and package.stdout.strip() == 'install ok installed'
    if not selected and not has_package:
        print('Tidak ada aplikasi lama yang teridentifikasi.')
        for item in skipped:
            print('Tetap disimpan, perlu diperiksa manual:', item)
        return
    backup_root = data / 'praktix-migration-backups'
    backup_root.mkdir(parents=True, exist_ok=True)
    backup = Path(tempfile.mkdtemp(prefix=datetime.datetime.now().strftime('%Y%m%d-%H%M%S-'), dir=backup_root))
    saved = []
    for index, path in enumerate(selected):
        destination = backup / ('user-' + str(index) + '-' + path.name)
        shutil.copy2(path, destination)
        saved.append((path, destination))
    # Preserve package-owned app files before asking APT to remove that exact package.
    if has_package:
        listing = subprocess.run(['dpkg-query', '-L', 'nemo-compress-pdf'], capture_output=True, text=True, check=True)
        for name in listing.stdout.splitlines():
            path = Path(name)
            allowed = name.startswith(('/usr/lib/nemo-compress-pdf/', '/usr/share/nemo-python/extensions/'))
            if allowed and path.is_file() and not path.is_symlink():
                destination = backup / 'package' / path.relative_to('/')
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, destination)
    (backup / 'manifest.json').write_text(json.dumps({
        'files': [{'original': str(a), 'backup': str(b)} for a, b in saved],
        'removed_package': 'nemo-compress-pdf' if has_package else None,
        'skipped': skipped}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    if has_package:
        subprocess.run(['sudo', 'apt-get', '-o', 'APT::Get::AutomaticRemove=false',
                        'remove', '-y', 'nemo-compress-pdf'], check=True)
    removed = []
    try:
        for path, destination in saved:
            path.unlink()
            removed.append((path, destination))
    except BaseException:
        for path, destination in removed:
            shutil.copy2(destination, path)
        raise
    for path, _ in removed:
        print('Aplikasi lama dilepas:', path)
    for item in skipped:
        print('Tetap disimpan, perlu diperiksa manual:', item)
    print('Backup aplikasi lama:', backup)
    print('Foto, PDF, konfigurasi, log, dan paket dependensi bersama tidak dihapus.')


if __name__ == '__main__':
    migrate()
