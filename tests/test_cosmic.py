import importlib.util
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
import cosmic_menu


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


manager = load('cosmic_manager', ROOT / 'scripts/manage_install.py')
builder = load('cosmic_builder', ROOT / 'scripts/build_installer.py')


@unittest.skipIf(sys.platform == 'win32', 'Linux COSMIC Files menu only')
class CosmicMenuTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_classify_files_accepts_images_pdfs_and_file_uris(self):
        img1 = self.root / 'foto satu.png'
        img2 = self.root / 'produk.AVIF'
        pdf = self.root / 'dokumen.pdf'
        folder = self.root / 'folder'
        other = self.root / 'catatan.txt'
        folder.mkdir()
        for f in (img1, img2, pdf, other):
            f.write_bytes(b'data')

        kind, paths = cosmic_menu.classify_files([img1.as_uri(), str(img2)])
        self.assertEqual(kind, 'image')
        self.assertEqual(paths, [str(img1), str(img2)])

        kind, paths = cosmic_menu.classify_files([str(pdf)])
        self.assertEqual(kind, 'pdf')
        self.assertEqual(paths, [str(pdf)])

        with self.assertRaises(ValueError):
            cosmic_menu.classify_files([])
        with self.assertRaises(ValueError):
            cosmic_menu.classify_files([str(img1), str(pdf)])
        with self.assertRaises(ValueError):
            cosmic_menu.classify_files([str(folder)])
        with self.assertRaises(ValueError):
            cosmic_menu.classify_files([str(other)])
        with self.assertRaises(ValueError):
            cosmic_menu.classify_files(['file://remote-host/share/foto.png'])

    def test_choose_action_handles_cancel_selection_and_invalid(self):
        with patch.object(cosmic_menu.shutil, 'which', return_value='/usr/bin/zenity'):
            with patch.object(cosmic_menu.subprocess, 'run', return_value=subprocess.CompletedProcess([], 1, '', '')):
                self.assertIsNone(cosmic_menu.choose_action('image', 2))
            with patch.object(cosmic_menu.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, '\n', '')):
                self.assertIsNone(cosmic_menu.choose_action('pdf', 1))
            with patch.object(cosmic_menu.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, 'webp:standard\n', '')):
                self.assertEqual(cosmic_menu.choose_action('image', 3), ('webp', 'standard'))
            with patch.object(cosmic_menu.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, 'compress-pdf:small\n', '')):
                self.assertEqual(cosmic_menu.choose_action('pdf', 1), ('compress-pdf', 'small'))
            with patch.object(cosmic_menu.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, 'bogus:high\n', '')):
                with self.assertRaises(ValueError):
                    cosmic_menu.choose_action('image', 1)

    def test_launch_convert_writes_utf8_request_and_spawns_engine(self):
        data = self.root / 'data'
        script = data / 'praktix/convert.py'
        script.parent.mkdir(parents=True)
        script.write_text('# stub\n')
        captured = {}

        def fake_popen(cmd, **kwargs):
            captured['cmd'] = cmd
            captured['kwargs'] = kwargs
            request_path = Path(cmd[3])
            captured['payload'] = json.loads(request_path.read_text(encoding='utf-8'))
            request_path.unlink(missing_ok=True)

        with patch.dict(os.environ, XDG_DATA_HOME=str(data)):
            with patch.object(cosmic_menu.subprocess, 'Popen', side_effect=fake_popen):
                cosmic_menu.launch_convert('avif', 'high', ['/tmp/foto ü.png'])

        self.assertEqual(captured['cmd'][:3], ['/usr/bin/python3', str(script), '--request'])
        self.assertTrue(captured['kwargs'].get('start_new_session'))
        self.assertEqual(
            captured['payload'],
            {'format': 'avif', 'mode': 'high', 'files': ['/tmp/foto ü.png']},
        )


@unittest.skipIf(sys.platform == 'win32', 'Linux COSMIC Files installer only')
class CosmicInstallerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        env = patch.dict(
            os.environ,
            XDG_CONFIG_HOME=str(self.root / 'config'),
            XDG_DATA_HOME=str(self.root / 'data'),
        )
        env.start()
        self.addCleanup(env.stop)
        home = patch.object(Path, 'home', return_value=self.root)
        home.start()
        self.addCleanup(home.stop)

    def test_ron_entry_quotes_paths_with_spaces_for_shlex(self):
        launcher = Path('/home/endy ardhie/.local/bin/praktix-menu')
        rendered = manager.update_cosmic_context_actions('', launcher, 'install')
        self.assertIn('name: "Praktix"', rendered)
        self.assertIn('selection: Files', rendered)
        self.assertIn('confirm: false', rendered)
        step_line = [line.strip() for line in rendered.splitlines() if 'praktix-menu' in line][0]
        # Strip trailing comma and decode RON string literal.
        ron_literal = step_line.rstrip(',')
        decoded = json.loads(ron_literal)
        self.assertEqual(shlex.split(decoded), [str(launcher), '%F'])

    def test_update_preserves_custom_entries_and_is_idempotent(self):
        launcher = Path('/home/endy/.local/bin/praktix-menu')
        existing = """// User actions
[
    (
        name: "Custom (a, b)",
        confirm: false,
        selection: Any,
        steps: [
            "sh -c 'echo [hi], there'",
        ],
    ),
]
"""
        once = manager.update_cosmic_context_actions(existing, launcher, 'install')
        twice = manager.update_cosmic_context_actions(once, launcher, 'install')
        self.assertEqual(once, twice)
        self.assertEqual(twice.count('name: "Praktix"'), 1)
        self.assertIn('name: "Custom (a, b)"', twice)
        self.assertIn("echo [hi], there", twice)

        removed = manager.update_cosmic_context_actions(twice, launcher, 'uninstall')
        self.assertIsNotNone(removed)
        self.assertNotIn('name: "Praktix"', removed)
        self.assertIn('name: "Custom (a, b)"', removed)

        only_praktix = manager.update_cosmic_context_actions('', launcher, 'install')
        self.assertIsNone(manager.update_cosmic_context_actions(only_praktix, launcher, 'uninstall'))

        with self.assertRaises(RuntimeError):
            manager.update_cosmic_context_actions('not-a-list', launcher, 'install')

    def test_install_and_uninstall_cosmic_only_preserves_unrelated_actions_and_data(self):
        actions_file = manager.cosmic_context_actions_path()
        actions_file.parent.mkdir(parents=True)
        actions_file.write_text(
            '[\n    (\n        name: "Open in Terminal",\n        confirm: false,\n        selection: Folders,\n        steps: [\n            "cosmic-term",\n        ],\n    ),\n]\n',
            encoding='utf-8',
        )
        manager.manage(builder.build_assets(), 'install', file_managers=('cosmic',))
        app = self.root / 'data/praktix'
        self.assertTrue((app / 'cosmic_menu.py').is_file())
        self.assertTrue((self.root / '.local/bin/praktix-menu').is_file())
        self.assertFalse((self.root / 'data/nemo-python/extensions/nemo_praktix.py').exists())
        installed_ron = actions_file.read_text(encoding='utf-8')
        self.assertIn('name: "Open in Terminal"', installed_ron)
        self.assertIn('name: "Praktix"', installed_ron)

        manager.manage({}, 'uninstall')
        self.assertFalse((app / 'cosmic_menu.py').exists())
        self.assertFalse((self.root / '.local/bin/praktix-menu').exists())
        self.assertFalse((app / 'desktop.py').exists())
        remaining_ron = actions_file.read_text(encoding='utf-8')
        self.assertIn('name: "Open in Terminal"', remaining_ron)
        self.assertNotIn('name: "Praktix"', remaining_ron)
        self.assertTrue((self.root / 'config/praktix/config.json').is_file())

    def test_uninstall_removes_context_actions_when_empty(self):
        actions_file = manager.cosmic_context_actions_path()
        manager.manage(builder.build_assets(), 'install', file_managers=('cosmic',))
        self.assertTrue(actions_file.is_file())
        manager.manage({}, 'uninstall')
        self.assertFalse(actions_file.exists())

    def test_resolve_file_managers_auto_detects_cosmic(self):
        def fake_which(name):
            return '/usr/bin/cosmic-files' if name == 'cosmic-files' else None

        with patch.object(manager.shutil, 'which', side_effect=fake_which):
            self.assertEqual(manager.resolve_file_managers('auto'), ('cosmic',))
        with patch.object(manager.shutil, 'which', return_value=None):
            self.assertEqual(manager.resolve_file_managers('auto'), ('nemo',))


class HiDpiScaleTests(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(ROOT / 'src'))
        import desktop
        self.desktop = desktop

    def test_parse_cosmic_output_info_prefers_xwayland_primary(self):
        sample = """
output "HDMI-A-1" enabled=#true {
  scale 1.00
  xwayland_primary #false
  modes {
    mode 1920 1080 60000 current=#true preferred=#true
  }
}
output "eDP-1" enabled=#true {
  description make="Samsung Display Corp." model="0x4142"
  scale 2.00
  xwayland_primary #true
  modes {
    mode 3840 2160 60001 current=#true preferred=#true
  }
}
"""
        self.assertEqual(self.desktop.parse_cosmic_output_info(sample), (2.0, 3840))

    def test_detect_ui_scale_handles_cosmic_xrdb_override_and_double_scale_guard(self):
        from unittest.mock import MagicMock
        sample = """
output "eDP-1" enabled=#true {
  scale 2.00
  xwayland_primary #true
  modes {
    mode 3840 2160 60001 current=#true preferred=#true
  }
}
"""
        unscaled_root = MagicMock()
        unscaled_root.winfo_screenwidth.return_value = 3840
        unscaled_root.winfo_fpixels.return_value = 96.0
        scaled_root = MagicMock()
        scaled_root.winfo_screenwidth.return_value = 1920
        scaled_root.winfo_fpixels.return_value = 96.0

        def fake_which(name):
            return '/usr/bin/' + name if name == 'cosmic-randr' else None

        with patch.object(self.desktop.convert, 'windows', return_value=False), \
             patch.dict(os.environ, {}, clear=False), \
             patch.object(self.desktop.shutil, 'which', side_effect=fake_which), \
             patch.object(self.desktop.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, sample, '')):
            os.environ.pop('PRAKTIX_SCALE', None)
            os.environ.pop('GDK_SCALE', None)
            self.assertEqual(self.desktop.detect_ui_scale(unscaled_root), 2.0)
            self.assertEqual(self.desktop.detect_ui_scale(scaled_root), 1.0)
            self.desktop.apply_ui_scale(unscaled_root)
            unscaled_root.tk.call.assert_called_once_with('tk', 'scaling', (96.0 / 72.0) * 2.0)

        with patch.object(self.desktop.convert, 'windows', return_value=False), \
             patch.dict(os.environ, PRAKTIX_SCALE='1.75'):
            self.assertEqual(self.desktop.detect_ui_scale(unscaled_root), 1.75)

        self.assertEqual(self.desktop.parse_xft_dpi('Xft.dpi: 192\n'), 192.0)
        self.assertIsNone(self.desktop.parse_xft_dpi('Xcursor.size: 24\n'))


class ServiceMenuTests(unittest.TestCase):
    def test_arke_menu_lists_every_action_and_preset_skips_chooser(self):
        import importlib.util
        from unittest.mock import patch
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
        import cosmic_menu
        spec = importlib.util.spec_from_file_location('mi', Path(__file__).resolve().parents[1] / 'scripts/manage_install.py')
        manager = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(manager)
        source = Path(cosmic_menu.__file__).read_text(encoding='utf-8')
        menu = manager.service_menu(source, '/a b/cosmic_menu.py', '/logo.png', 'image')
        self.assertEqual(menu.count('\nExec='), len(cosmic_menu.IMAGE_ACTIONS))
        self.assertIn('"/a b/cosmic_menu.py" "--action" "avif:high" %F', menu)
        with patch.object(cosmic_menu, 'choose_action') as chooser, patch.object(cosmic_menu, 'launch_convert') as launch:
            self.assertEqual(cosmic_menu.main(['--action', 'jpg:small', '/x/a.png']), 0)
            chooser.assert_not_called()
            launch.assert_called_once_with('jpg', 'small', [str(Path('/x/a.png'))])


class NautilusTests(unittest.TestCase):
    def test_generated_extension_builds_menu_with_gnome_signature(self):
        import types
        from unittest.mock import MagicMock
        root = Path(__file__).resolve().parents[1]
        spec = importlib.util.spec_from_file_location('mi2', root / 'scripts/manage_install.py')
        manager = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(manager)
        source = manager.nautilus_extension((root / 'src/nemo_praktix.py').read_text(encoding='utf-8'))
        self.assertNotIn('Nemo', source)
        repository = MagicMock()
        repository.GObject.GObject = type('GObject', (), {})
        repository.Nautilus.MenuProvider = type('MenuProvider', (), {})
        repository.Gio.File.new_for_uri.return_value.get_path.return_value = '/x/a.png'
        fake = types.ModuleType('gi'); fake.repository = repository
        namespace = {}
        with patch.dict(sys.modules, {'gi': fake, 'gi.repository': repository}):
            exec(compile(source, 'nautilus_praktix.py', 'exec'), namespace)
        item = MagicMock(); item.is_directory.return_value = False
        self.assertEqual(len(namespace['PraktixMenu']().get_file_items([item])), 1)

if __name__ == '__main__':
    unittest.main()
