import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image
from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, DictionaryObject, NameObject, TextStringObject
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import ImageReader

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('compress_converter', ROOT / 'src/convert.py')
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)


class CompressPdfTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.cfg = c.DEFAULTS.copy()

    def document(self, path=None, transparent=False):
        path = path or self.root / 'scan ü & [1].pdf'
        image = Image.effect_noise((800, 1000), 40).convert('RGB')
        if transparent:
            image = image.convert('RGBA')
            image.putalpha(100)
        doc = Canvas(str(path), pagesize=(200, 250), pageCompression=0)
        for index in range(2):
            doc.drawImage(ImageReader(image), 0, 0, 200, 230, mask='auto')
            doc.drawString(10, 235, 'Invoice Noken ' + str(index + 1))
            doc.linkURL('https://noken.id', (10, 230, 190, 245))
            doc.showPage()
        doc.save()
        return path

    def compress(self, source, mode='standard'):
        with (self.root / 'test.log').open('a') as log:
            return c.compress_pdf(source, mode, self.cfg, c.Progress(mode, 1, True, 'compress-pdf'), log)[0]

    def test_three_presets_keep_text_pages_links_geometry_and_original(self):
        source = self.document()
        original = source.read_bytes()
        source_image = PdfReader(source).pages[0].images[0].image.tobytes()
        sizes = []
        for mode in c.MODES:
            output = self.compress(source, mode)
            reader = PdfReader(output, strict=True)
            sizes.append(output.stat().st_size)
            self.assertLessEqual(sizes[-1], len(original))
            self.assertEqual(len(reader.pages), 2)
            for index, page in enumerate(reader.pages):
                self.assertEqual(tuple(map(float, page.mediabox)), (0, 0, 200, 250))
                self.assertIn('Invoice Noken ' + str(index + 1), page.extract_text())
                self.assertEqual(page['/Annots'][0].get_object()['/A']['/URI'], 'https://noken.id')
            if mode == 'high':
                self.assertEqual(reader.pages[0].images[0].image.tobytes(), source_image)
        self.assertLess(sizes[2], sizes[1])
        self.assertEqual(source.read_bytes(), original)

    def test_transparent_images_keep_soft_mask(self):
        source = self.document(transparent=True)
        before = PdfReader(source).pages[0].images[0].image
        after = PdfReader(self.compress(source, 'small')).pages[0].images[0].image
        self.assertEqual(after.mode, 'RGBA')
        self.assertEqual(after.tobytes(), before.tobytes())

    def test_same_name_never_overwritten(self):
        source = self.document()
        first = self.compress(source)
        second = self.compress(source)
        self.assertNotEqual(first, second)
        self.assertTrue(first.exists())
        self.assertEqual(second.name, source.stem + '-compress-standard-1.pdf')

    def test_encrypted_and_signed_pdf_are_not_modified(self):
        source = self.document()
        writer = PdfWriter(clone_from=source)
        writer.encrypt('secret')
        encrypted = self.root / 'encrypted.pdf'
        writer.write(encrypted)
        with self.assertRaisesRegex(ValueError, 'terenkripsi'):
            self.compress(encrypted)
        signed = self.root / 'signed.pdf'
        writer = PdfWriter(clone_from=source)
        signature = DictionaryObject({NameObject('/FT'): NameObject('/Sig'),
            NameObject('/T'): TextStringObject('Signature'),
            NameObject('/V'): DictionaryObject({NameObject('/Type'): NameObject('/Sig')})})
        field = writer._add_object(signature)
        writer._root_object[NameObject('/AcroForm')] = DictionaryObject({NameObject('/Fields'): ArrayObject([field])})
        writer.write(signed)
        with self.assertRaisesRegex(ValueError, 'tanda tangan'):
            self.compress(signed)
        self.assertFalse(list(self.root.glob('*-compress-*.pdf')))

    def test_failure_and_cancel_leave_no_output(self):
        source = self.document()
        with patch.object(c, 'publish', side_effect=OSError('disk full')):
            with self.assertRaisesRegex(OSError, 'disk full'):
                self.compress(source)
        with patch.object(c.Progress, 'check', side_effect=c.Cancelled):
            with self.assertRaises(c.Cancelled):
                self.compress(source)
        self.assertFalse(list(self.root.glob('*-compress-*.pdf')))
        self.assertFalse(list(self.root.glob('.praktix-*')))

    def test_cli_unicode_batch_request_and_originals(self):
        sources = [self.document(), self.document(self.root / 'nota 日本語.pdf')]
        before = [p.read_bytes() for p in sources]
        request = self.root / 'request.json'
        request.write_text(json.dumps({'format':'compress-pdf', 'mode':'small', 'no_gui':True,
                                      'files':[str(p) for p in sources]}, ensure_ascii=False), encoding='utf-8')
        env = dict(os.environ, XDG_CONFIG_HOME=str(self.root / 'config'), XDG_CACHE_HOME=str(self.root / 'cache'), LOCALAPPDATA=str(self.root / 'local'))
        result = subprocess.run([sys.executable, str(ROOT / 'src/convert.py'), '--request', str(request)], env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(request.exists())
        for source, data in zip(sources, before):
            self.assertEqual(source.read_bytes(), data)
            self.assertTrue(source.with_name(source.stem + '-compress-small.pdf').exists())


if __name__ == '__main__':
    unittest.main()
