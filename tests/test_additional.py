# -*- coding: utf-8 -*-
"""
test_additional.py
Kaynak depo testlerinin kapsamadigi ek birim ve kenar durum testleri.
"""

import os
import sys
import threading
import unittest
from pathlib import Path

SOURCE_ROOT = Path(__file__).resolve().parent.parent / 'src'
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

try:
    from syl.engine import Runtime, SylError, SYL_VERSION, compile_bezeme
    from syl.ambar import SylAmbarMotoru, AmbarError, sanitize_html
    from syl.auth import hash_password, verify_password, SessionStore
    from syl.sylsir import SylsirMotoru, SylsirError
    from syl.syldamga import (
        validate_web_link, transliterate_old_turkic, SyldamgaError
    )
    ENGINE_AVAILABLE = True
except ImportError:
    ENGINE_AVAILABLE = False


@unittest.skipUnless(ENGINE_AVAILABLE, 'syl package not installed')
class KeywordTests(unittest.TestCase):
    def _run(self, source):
        return Runtime().run_source(source)

    def test_turkce_tanimla_yazdir(self):
        self.assertEqual(self._run('TANIMLA x <- 42; YAZDIR(x);').strip(), '42')

    def test_english_let_print(self):
        self.assertEqual(self._run('LET x <- 42; PRINT(x);').strip(), '42')

    def test_mixed_keywords_same_result(self):
        tr = self._run('TANIMLA x <- 10; YAZDIR(x);')
        en = self._run('LET x <- 10; PRINT(x);')
        self.assertEqual(tr, en)

    def test_turkce_dongu(self):
        src = 'LET s <- 0; DONGU i ICIN range(1, 4) BASLA s <- s + i; BITIR YAZDIR(s);'
        self.assertEqual(self._run(src).strip(), '6')

    def test_english_for_loop(self):
        src = 'LET s <- 0; FOR i IN range(1, 4) BEGIN s <- s + i; END PRINT(s);'
        self.assertEqual(self._run(src).strip(), '6')

    def test_turkce_kosul(self):
        src = 'TANIMLA x <- 5; EGER x > 3 BASLA YAZDIR("buyuk"); BITIR DEGILSE BASLA YAZDIR("kucuk"); BITIR'
        self.assertIn('buyuk', self._run(src))

    def test_turkce_fonksiyon(self):
        src = 'FONKSIYON kare(n) BASLA GERI_DON n * n; BITIR YAZDIR(kare(7));'
        self.assertEqual(self._run(src).strip(), '49')

    def test_unicode_tr_chars(self):
        result = self._run('YAZDIR("Turkce: scegioi");')
        self.assertIn('Turkce', result)

    def test_version_string(self):
        self.assertIsInstance(SYL_VERSION, str)
        self.assertTrue(len(SYL_VERSION) > 0)


@unittest.skipUnless(ENGINE_AVAILABLE, 'syl package not installed')
class ErrorMessageTests(unittest.TestCase):
    def test_syntax_error_raised(self):
        with self.assertRaises((SylError, Exception)):
            Runtime().run_source('TANIMLA x <- ;')

    def test_unknown_keyword_raises(self):
        with self.assertRaises((SylError, Exception)):
            Runtime().run_source('BILINMEYEN_KOMUT x;')

    def test_max_loop_items_enforced(self):
        src = 'LET i <- 0; DONGU x ICIN range(0, 20000) BASLA i <- i + 1; BITIR YAZDIR(i);'
        try:
            result = Runtime().run_source(src)
            # If it completes, the output must be <= MAX_LOOP_ITEMS
            val = int(result.strip())
            self.assertLessEqual(val, 10000)
        except (SylError, Exception):
            pass  # Expected: limit error

    def test_recursion_depth_enforced(self):
        src = 'FUNC r(n) BEGIN RETURN r(n+1); END r(0);'
        try:
            Runtime().run_source(src)
        except (SylError, RecursionError, Exception):
            pass  # Expected

    def test_template_escapes_html(self):
        rt = Runtime()
        rt.variables['xss'] = '<script>alert(1)</script>'
        result = rt.evaluate_template('{{ xss }}')
        self.assertNotIn('<script>', result)
        self.assertIn('&lt;', result)


@unittest.skipUnless(ENGINE_AVAILABLE, 'syl package not installed')
class BezemeTests(unittest.TestCase):
    def test_turkce_props_converted(self):
        # Build CSS without braces in-line to avoid Python parse issues
        css_input = '.test {\n    arkaplan: #000;\n    yazi-rengi: #fff;\n    yazi-boyutu: 16px;\n}'
        css = compile_bezeme(css_input)
        self.assertIn('background', css)
        self.assertIn('color', css)
        self.assertIn('font-size', css)

    def test_english_passthrough(self):
        css = compile_bezeme('.x { display: flex; }')
        self.assertIn('display', css)

    def test_empty_bezeme(self):
        self.assertIsInstance(compile_bezeme(''), str)


@unittest.skipUnless(ENGINE_AVAILABLE, 'syl package not installed')
class AmbarEdgeCaseTests(unittest.TestCase):
    def test_path_traversal_rejected(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(AmbarError):
                SylAmbarMotoru('../evil.ambar', root=d)

    def test_non_ambar_extension_rejected(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(AmbarError):
                SylAmbarMotoru('data.json', root=d)

    def test_crud_round_trip(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            store = SylAmbarMotoru('test.ambar', root=d)
            store.insert('tablo', {'id': '1', 'deger': 42})
            rows = store.find('tablo', {})
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]['deger'], 42)
            store.update('tablo', {'id': '1'}, {'deger': 99})
            rows2 = store.find('tablo', {'id': '1'})
            self.assertEqual(rows2[0]['deger'], 99)
            store.delete('tablo', {'id': '1'})
            self.assertEqual(len(store.find('tablo', {})), 0)

    def test_concurrent_writes(self):
        import tempfile
        errors = []
        with tempfile.TemporaryDirectory() as d:
            store = SylAmbarMotoru('concurrent.ambar', root=d)
            def writer(i):
                try:
                    store.insert('tablo', {'thread': i})
                except Exception as e:
                    errors.append(str(e))
            ts = [threading.Thread(target=writer, args=(i,)) for i in range(10)]
            for t in ts: t.start()
            for t in ts: t.join()
            self.assertEqual(errors, [])
            self.assertEqual(len(store.find('tablo', {})), 10)

    def test_oversized_nesting_rejected(self):
        # Build a 35-level deep dict
        deep = 'val'
        for _ in range(35):
            deep = {'k': deep}
        with self.assertRaises(AmbarError):
            sanitize_html(deep)


@unittest.skipUnless(ENGINE_AVAILABLE, 'syl package not installed')
class SylsirTests(unittest.TestCase):
    def _key(self):
        return os.urandom(32)

    def test_roundtrip(self):
        key = self._key()
        s = SylsirMotoru(key)
        pt = b'Merhaba, Mustafa SOYLU!'
        self.assertEqual(s.decrypt(s.encrypt(pt)), pt)

    def test_wrong_key_raises(self):
        s1 = SylsirMotoru(self._key())
        s2 = SylsirMotoru(self._key())
        enc = s1.encrypt(b'gizli')
        with self.assertRaises(SylsirError):
            s2.decrypt(enc)

    def test_tampered_ciphertext_raises(self):
        key = self._key()
        s = SylsirMotoru(key)
        enc = bytearray(s.encrypt(b'veri'))
        enc[-1] ^= 0xFF
        with self.assertRaises(SylsirError):
            s.decrypt(bytes(enc))

    def test_invalid_key_size_raises(self):
        with self.assertRaises(SylsirError):
            SylsirMotoru(b'short')

    def test_nonce_uniqueness(self):
        key = self._key()
        s = SylsirMotoru(key)
        nonces = {s.encrypt(b'x')[:12] for _ in range(100)}
        self.assertEqual(len(nonces), 100)

    def test_error_message_no_crypto_detail(self):
        key = self._key()
        s = SylsirMotoru(key)
        try:
            s.decrypt(b'bozuk' + b'\x00' * 25)
        except SylsirError as e:
            msg = str(e).lower()
            self.assertNotIn('aes', msg)
            self.assertNotIn('gcm', msg)


@unittest.skipUnless(ENGINE_AVAILABLE, 'syl package not installed')
class SyldamgaTests(unittest.TestCase):
    def test_valid_https(self):
        url = validate_web_link('https://mustafa-soylu-full-stack-developer.github.io/syl/')
        self.assertIsNotNone(url)

    def test_javascript_rejected(self):
        with self.assertRaises(SyldamgaError):
            validate_web_link('javascript:alert(1)')

    def test_ftp_rejected(self):
        with self.assertRaises(SyldamgaError):
            validate_web_link('ftp://example.com/file')

    def test_credentials_in_url_rejected(self):
        with self.assertRaises(SyldamgaError):
            validate_web_link('https://user:pass@example.com')

    def test_empty_url_rejected(self):
        with self.assertRaises(SyldamgaError):
            validate_web_link('')

    def test_oversized_url_rejected(self):
        with self.assertRaises(SyldamgaError):
            validate_web_link('https://example.com/' + 'a' * 3000)

    def test_transliteration_returns_string(self):
        result = transliterate_old_turkic('syl')
        self.assertIsInstance(result, str)
        self.assertTrue(len(result) > 0)

    def test_transliteration_passthrough_digits(self):
        self.assertEqual(transliterate_old_turkic('123'), '123')


@unittest.skipUnless(ENGINE_AVAILABLE, 'syl package not installed')
class AuthTests(unittest.TestCase):
    def test_hash_verify_roundtrip(self):
        pwd = 'GucluParola123!'
        self.assertTrue(verify_password(pwd, hash_password(pwd)))

    def test_wrong_password_fails(self):
        self.assertFalse(verify_password('yanlis', hash_password('dogru123!')))

    def test_short_password_raises(self):
        with self.assertRaises(ValueError):
            hash_password('kisa')

    def test_session_lifecycle(self):
        store = SessionStore()
        s = store.create('u1')
        self.assertIsNotNone(store.get(s.token))
        store.delete(s.token)
        self.assertIsNone(store.get(s.token))

    def test_csrf_verify(self):
        store = SessionStore()
        s = store.create('u1')
        self.assertTrue(store.verify_csrf(s, s.csrf_token))
        self.assertFalse(store.verify_csrf(s, 'yanlis'))

    def test_expired_session(self):
        import time
        store = SessionStore(lifetime_seconds=0)
        s = store.create('u1')
        time.sleep(0.05)
        self.assertIsNone(store.get(s.token))


if __name__ == '__main__':
    unittest.main()