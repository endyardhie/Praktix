import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
import convert as c
import desktop


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


manager = load('settings_manager', ROOT / 'scripts/manage_install.py')
builder = load('settings_builder', ROOT / 'scripts/build_installer.py')
migration = load('legacy_migration', ROOT / 'scripts/migrate_legacy.py')


class SettingsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        env = patch.dict(os.environ, XDG_CONFIG_HOME=str(self.root / 'config'),
                         XDG_DATA_HOME=str(self.root / 'data'), LOCALAPPDATA=str(self.root / 'local'))
        env.start(); self.addCleanup(env.stop)

    def test_saved_settings_survive_reload_and_invalid_save_leaves_previous_file(self):
        cfg = dict(c.DEFAULTS, frame_enabled=True, frame_color='#123456', custom_future_key='preserve')
        c.save_settings(cfg)
        path = c.user_directory('config') / 'config.json'
        original = path.read_bytes()
        self.assertTrue(c.settings()['frame_enabled'])
        self.assertEqual(c.settings()['custom_future_key'], 'preserve')
        with self.assertRaises(ValueError):
            c.save_settings(dict(cfg, frame_color='invalid'))
        self.assertEqual(path.read_bytes(), original)
        c.save_settings(dict(cfg, frame_enabled=False))
        self.assertEqual(path.with_suffix('.json.bak').read_bytes(), original)
        self.assertFalse(c.settings()['frame_enabled'])

    def test_invalid_types_ranges_empty_text_and_bad_position_are_rejected(self):
        for changes in ({'frame_enabled': 'false'}, {'watermark_enabled': 1},
                        {'watermark_opacity': 0}, {'frame_width': 21},
                        {'watermark_position': 'outside'}, {'watermark_enabled': True},
                        {'watermark_text': 'x' * 201}, {'watermark_text': 'line\nbreak'}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                c.validate_settings(changes)

    def test_default_decorations_are_disabled_and_frame_preserves_center_pixels(self):
        image = Image.new('RGBA', (100, 80), (10, 20, 30, 90))
        self.assertIs(c.apply_edits(image, c.DEFAULTS), image)
        result = c.apply_edits(image, dict(c.DEFAULTS, frame_enabled=True, frame_width=5, frame_color='#123456'))
        self.assertEqual(result.size, (108, 88))
        self.assertEqual(result.getpixel((0, 0)), (18, 52, 86, 255))
        self.assertEqual(result.crop((4, 4, 104, 84)).tobytes(), image.tobytes())
        self.assertEqual(image.size, (100, 80))

    def test_logo_positions_opacity_and_source_pixels(self):
        logo = self.root / 'logo ü.png'
        Image.new('RGBA', (20, 10), (255, 0, 0, 128)).save(logo)
        image = Image.new('RGBA', (100, 80), (0, 0, 0, 255))
        cfg = dict(c.DEFAULTS, watermark_enabled=True, watermark_type='logo',
                   watermark_logo=str(logo), watermark_margin=0, watermark_scale=20, watermark_opacity=50)
        right = c.apply_edits(image, cfg)
        left = c.apply_edits(image, dict(cfg, watermark_position='top-left'))
        self.assertEqual(right.getpixel((99, 79)), (64, 0, 0, 255))
        self.assertEqual(right.getpixel((0, 0)), (0, 0, 0, 255))
        self.assertEqual(left.getpixel((0, 0)), (64, 0, 0, 255))
        self.assertEqual(image.getpixel((99, 79)), (0, 0, 0, 255))

    def test_text_and_frame_are_encoded_losslessly_relative_to_edited_pixels(self):
        source = self.root / 'foto.png'
        Image.new('RGBA', (160, 100), '#142D45').save(source)
        original = source.read_bytes()
        cfg = dict(c.DEFAULTS, watermark_enabled=True, watermark_text='Noken.id ü',
                   watermark_color='#FFFFFF', frame_enabled=True, frame_width=5)
        prepared = c.prepare(source, 'high', cfg, 'png')
        edited = c.apply_edits(prepared, cfg)
        self.assertNotEqual(edited.tobytes(), prepared.tobytes())
        target, size = c.convert(source, 'high', cfg, False, c.Progress('high', 1, True), io.StringIO(), 'png')
        with Image.open(target) as result:
            self.assertEqual(result.convert('RGBA').tobytes(), edited.tobytes())
        self.assertEqual(size, (170, 110))
        self.assertEqual(source.read_bytes(), original)
        with self.assertRaises(FileNotFoundError):
            c.convert(source, 'high', dict(cfg, watermark_type='logo', watermark_logo=str(self.root / 'missing.png')),
                      False, c.Progress('high', 1, True), io.StringIO(), 'png')
        self.assertEqual(len(list(self.root.glob('foto-high*.png'))), 1)

    def test_cli_and_desktop_use_same_saved_decorations(self):
        source = self.root / 'input.png'
        Image.new('RGB', (100, 80), 'blue').save(source)
        c.save_settings(dict(c.DEFAULTS, frame_enabled=True, frame_width=5))
        result = subprocess.run([sys.executable, str(ROOT / 'src/desktop.py'), '--format', 'png',
                                 'high', '--no-gui', '--', str(source)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        with Image.open(self.root / 'input-high.png') as image:
            self.assertEqual(image.size, (108, 88))

    def test_direct_actions_keep_format_resolution_and_apply_only_chosen_decoration(self):
        cfg = dict(c.DEFAULTS, watermark_enabled=True, frame_enabled=True,
                   watermark_text='Praktix', frame_width=5, standard_edge=10, small_edge=5)
        for extension in ('png', 'jpg', 'webp'):
            source = self.root / ('original.' + extension)
            Image.new('RGB', (100, 80), 'blue').save(source)
            original = source.read_bytes()
            for action, size in [('watermark', (100, 80)), ('frame', (108, 88))]:
                with self.subTest(extension=extension, action=action):
                    target, actual = c.convert(source, 'high', cfg, False, c.Progress('high', 1, True), io.StringIO(), action)
                    self.assertEqual(target.name, 'original-' + action + '.' + extension)
                    self.assertEqual(actual, size)
                    with Image.open(target) as result:
                        self.assertEqual(result.size, size)
                    self.assertEqual(source.read_bytes(), original)
            with self.assertRaises(ValueError):
                c.convert(source, 'small', cfg, False, c.Progress('small', 1, True), io.StringIO(), 'frame')
        # Explicit actions work even when automatic decoration during conversion is off.
        target, _ = c.convert(source, 'high', dict(cfg, frame_enabled=False, watermark_enabled=False), False,
                              c.Progress('high', 1, True), io.StringIO(), 'frame')
        self.assertEqual(target.name, 'original-frame-1.webp')

    def test_direct_watermark_requires_configuration_without_publishing(self):
        source = self.root / 'empty.png'; Image.new('RGB', (40, 30), 'blue').save(source)
        with self.assertRaisesRegex(ValueError, 'Pengaturan Praktix'):
            c.convert(source, 'high', c.DEFAULTS, False, c.Progress('high', 1, True), io.StringIO(), 'watermark')
        self.assertFalse((self.root / 'empty-watermark.png').exists())
        with self.assertRaisesRegex(ValueError, 'hanya untuk gambar'):
            c.convert(self.root / 'document.pdf', 'high', c.DEFAULTS, False, c.Progress('high', 1, True), io.StringIO(), 'frame')

    def test_update_picks_newest_newer_release_and_rejects_bad_download(self):
        def release(tag, name, **extra):
            return dict(extra, tag_name=tag, assets=[{'name': name}])
        releases = [release('v0.9.0', 'install-praktix.sh', draft=True), release('v0.10.0', 'install-praktix.sh'),
                    release('v0.6.0', 'install-praktix.sh'), release('v0.11.0', 'other.txt')]
        self.assertEqual(desktop.find_update(releases, '0.5.0')['version'], '0.10.0')
        self.assertIsNone(desktop.find_update(releases, '0.10.0'))
        self.assertIsNone(desktop.find_update(releases, '0.5.0', windows=True))
        asset = {'name': 'install-praktix.sh', 'browser_download_url': desktop.DOWNLOAD_PREFIX + 'v1/install-praktix.sh',
                 'digest': 'sha256:' + '0' * 64}
        with patch.object(desktop, 'fetch', return_value=b'tampered'), self.assertRaisesRegex(RuntimeError, 'Checksum'):
            desktop.download_update(asset)

    def test_download_reports_progress_and_theme_choice_persists(self):
        from unittest.mock import MagicMock
        response = MagicMock()
        response.headers = {'Content-Length': '150000'}
        response.read.side_effect = [b'a' * 65536, b'b' * 65536, b'c' * 18928, b'']
        response.__enter__.return_value = response
        seen = []
        with patch.object(desktop.urllib.request, 'urlopen', return_value=response):
            data = desktop.fetch('https://example.invalid', lambda done, total: seen.append((done, total)))
        self.assertEqual(len(data), 150000)
        self.assertEqual(seen, [(65536, 150000), (131072, 150000), (150000, 150000)])
        self.assertEqual(desktop.theme_preference(), 'auto')
        desktop.save_theme_preference('dark')
        self.assertEqual(desktop.theme_preference(), 'dark')

    def test_plain_shortcut_only_opens_settings_and_never_runs_engine(self):
        from unittest.mock import MagicMock
        for args in ([], ['--settings'], ['--uninstall']):
            root = MagicMock()
            with patch.object(sys, 'argv', ['praktix', *args]), patch('tkinter.Tk', return_value=root), \
                 patch.object(desktop, 'App') as app, patch.object(c, 'main') as process:
                self.assertEqual(desktop.main(), 0)
                app.assert_called_once_with(root, 'Aplikasi' if args == ['--uninstall'] else 'Watermark')
                root.mainloop.assert_called_once()
                process.assert_not_called()

    @unittest.skipUnless(shutil.which('avifenc') and shutil.which('avifdec'), 'Real libavif CLI is not installed')
    def test_direct_avif_actions_through_context_request_keep_avif_and_source(self):
        source = self.root / 'original.png'; Image.new('RGB', (64, 40), 'steelblue').save(source)
        probe = subprocess.run(['avifenc', '--help'], capture_output=True, text=True, encoding='utf-8', errors='replace', check=True)
        modern = '--qcolor' in probe.stdout + probe.stderr
        cfg = dict(c.DEFAULTS, speed=8, threads=1, watermark_text='Praktix', frame_width=5)
        with (self.root / 'codec.log').open('w', encoding='utf-8') as log:
            avif, _ = c.convert(source, 'high', cfg, modern, c.Progress('high', 1, True), log, 'avif')
        original = avif.read_bytes()
        c.save_settings(cfg)
        for action, size in [('watermark', (64, 40)), ('frame', (68, 44))]:
            request = self.root / 'request.json'
            request.write_text(json.dumps({'format': action, 'mode': 'high', 'no_gui': True, 'files': [str(avif)]}), encoding='utf-8')
            result = subprocess.run([sys.executable, str(ROOT / 'src/desktop.py'), '--request', str(request)], capture_output=True, text=True, encoding='utf-8', errors='replace')
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertFalse(request.exists())
            target = avif.with_name(avif.stem + '-' + action + '.avif')
            decoded = self.root / 'decoded.png'
            subprocess.run(['avifdec', str(target), str(decoded)], capture_output=True, check=True)
            with Image.open(decoded) as image: self.assertEqual(image.size, size)
            self.assertEqual(avif.read_bytes(), original)


@unittest.skipIf(sys.platform == 'win32', 'Linux installer and migration only')
class IntegrationTests(unittest.TestCase):
    def setUp(self):
        SettingsTests.setUp(self)
        home = patch.object(Path, 'home', return_value=self.root)
        home.start(); self.addCleanup(home.stop)

    def test_installed_uninstaller_removes_menu_icon_and_launcher_but_keeps_data(self):
        manager.manage(builder.build_assets(), 'install')
        app = self.root / 'data/praktix'
        config = self.root / 'config/praktix/config.json'
        keep = self.root / 'foto.png'; keep.write_bytes(b'original')
        log = self.root / 'cache/praktix/test.log'; log.parent.mkdir(parents=True); log.write_text('keep')
        result = subprocess.run([sys.executable, str(app / 'uninstall.py')],
                                env=dict(os.environ, HOME=str(self.root)), capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((app / 'desktop.py').exists())
        self.assertFalse((app / 'uninstall.py').exists())
        self.assertFalse((self.root / '.local/bin/praktix').exists())
        self.assertFalse((self.root / 'data/applications/io.github.endyardhie.Praktix.desktop').exists())
        self.assertTrue(config.is_file()); self.assertTrue(log.is_file())
        self.assertEqual(keep.read_bytes(), b'original')

    def test_legacy_cleanup_identifies_backs_up_and_preserves_unrelated_files(self):
        manager.manage(builder.build_assets(), 'install', file_managers=('nemo',))
        legacy = self.root / 'data/nemo-python/extensions/nemo_img2avif.py'
        legacy.write_text('# Nemo img2avif old menu')
        unknown = legacy.with_name('compress_pdf.py'); unknown.write_text('my unrelated script')
        target = self.root / 'outside.py'; target.write_text('keep')
        linked = legacy.with_name('nemo_compress_pdf.py'); linked.symlink_to(target)
        keep = self.root / 'dokumen.pdf'; keep.write_bytes(b'pdf original')
        def run(command, **kwargs):
            return subprocess.CompletedProcess(command, 1 if command[0] == 'dpkg-query' else 0, '', '')
        with patch.object(migration.subprocess, 'run', side_effect=run) as calls:
            migration.migrate()
        self.assertFalse(legacy.exists()); self.assertTrue(unknown.exists()); self.assertTrue(linked.is_symlink())
        self.assertEqual(target.read_text(), 'keep'); self.assertEqual(keep.read_bytes(), b'pdf original')
        backups = list((self.root / 'data/praktix-migration-backups').glob('*/manifest.json'))
        manifest = json.loads(backups[0].read_text())
        self.assertEqual(Path(manifest['files'][0]['backup']).read_text(), '# Nemo img2avif old menu')
        self.assertFalse(any(call.args[0][0] == 'sudo' for call in calls.call_args_list))

    def test_failed_praktix_check_keeps_legacy_apps(self):
        manager.manage(builder.build_assets(), 'install', file_managers=('nemo',))
        legacy = self.root / 'data/nemo-python/extensions/nemo_img2avif.py'; legacy.write_text('# Nemo img2avif')
        with patch.object(migration.subprocess, 'run', side_effect=subprocess.CalledProcessError(1, 'self-check')):
            with self.assertRaises(subprocess.CalledProcessError): migration.migrate()
        self.assertTrue(legacy.is_file())

    def test_package_cleanup_removes_only_named_package_without_autoremove(self):
        manager.manage(builder.build_assets(), 'install')
        def run(command, **kwargs):
            output = 'install ok installed' if '-W' in command else ''
            return subprocess.CompletedProcess(command, 0, output, '')
        with patch.object(migration.subprocess, 'run', side_effect=run) as calls:
            migration.migrate()
        commands = [call.args[0] for call in calls.call_args_list if call.args[0][0] == 'sudo']
        self.assertEqual(commands, [['sudo', 'apt-get', '-o', 'APT::Get::AutomaticRemove=false', 'remove', '-y', 'nemo-compress-pdf']])


@unittest.skipUnless(sys.platform == 'win32' or os.environ.get('DISPLAY'), 'Desktop display required')
class DesktopTests(unittest.TestCase):
    def test_hub_tabs_persist_settings_and_reset_requires_save(self):
        import tkinter as tk
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, LOCALAPPDATA=folder, XDG_CONFIG_HOME=folder):
            root = tk.Tk(className='Praktix'); root.withdraw()
            try:
                app = desktop.App(root)
                root.update_idletasks()
                self.assertEqual(list(app.pages), ['Watermark', 'Bingkai', 'Gambar', 'PDF', 'Aplikasi'])
                for method in ('start', 'pick', 'home'):
                    self.assertFalse(hasattr(app, method))
                self.assertIsNotNone(app.preview_size)
                self.assertFalse((c.user_directory('config') / 'config.json').exists())
                app.variable('frame_enabled').set(True)
                app.variable('frame_width').set('4')
                app.variable('watermark_enabled').set(True)
                app.variable('watermark_text').set('Noken.id')
                app.book.select(app.pages['Bingkai'])
                app.refresh_preview()
                self.assertEqual(app.preview_size, (506, 346))
                with patch('tkinter.messagebox.showerror') as error:
                    self.assertTrue(app.save())
                    error.assert_not_called()
                self.assertTrue(c.settings()['frame_enabled'])
                self.assertTrue(c.settings()['watermark_enabled'])
                with patch('tkinter.messagebox.askyesno', return_value=True): app.reset()
                self.assertTrue(c.settings()['frame_enabled'])
                self.assertNotEqual(app.values(), app.cfg)
                self.assertTrue(app.save())
                self.assertFalse(c.settings()['frame_enabled'])
            finally:
                root.destroy()
