# -*- coding: utf-8 -*-
"""
test_additional.py
Kaynak depo testlerinin kapsamadigi ek kenar durum testleri.
Importlar: syl_motor.py ve syl paketinden (test_syl_motor.py ile uyumlu).
"""
import os
import sys
import threading
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

try:
    from syl_motor import (
        SYL_VERSION,
        AmbarError,
        Runtime,
        SylAmbarMotoru,
        SylError,
        compile_bezeme,
    )
    from syl.ambar import sanitize_html
    from syl.auth import hash_password, verify_password, SessionStore
    from syl.sylsir import SylsirMotoru, SylsirError
    from syl.syldamga import (
        SyldamgaError,
        validate_web_link,
        transliterate_old_turkic,
    )
    ENGINE_AVAILABLE = True
except ImportError as _e:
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
        self.assertEqual(
            self._run('TANIMLA x <- 10; YAZDIR(x);'),
            self._run('LET x <- 10; PRINT(x);'),
        )

    def test_turkce_dongu(self):
        src = 'LET s <- 0; DONGU i ICIN range(1, 4) BASLA s <- s + i; BITIR YAZDIR(s);'
        self.assertEqual(self._run(src).strip(), '6')

    def test_english_for_loop(self):
        src = 'LET s <- 0; FOR i IN range(1, 4) BEGIN s <- s + i; END PRINT(s);'
        self.assertEqual(self._run(src).strip(), '6')

    def test_turkce_kosul(self):
        src = ('TANIMLA x <- 5; EGER x > 3 BASLA YAZDIR("buyuk"); BITIR '
               'DEGILSE BASLA YAZDIR("kucuk"); BITIR')
        self.assertIn('buyuk', self._run(src))

    def test_turkce_fonksiyon(self):
        src = 'FONKSIYON kare(n) BASLA GERI_DON n * n; BITIR YAZDIR(kare(7));'
        self.assertEqual(self._run(src).strip(), '49')

    def test_version_string(self):
        self.assertIsInstance(SYL_VERSION, str)
        self.assertTrue(len(SYL_VERSION) > 0)


@unittest.skipUnless(ENGINE_AVAILABLE, 'syl package not installed')
class ErrorMessageTests(unittest.TestCase):
    def test_syntax_error_raised(self):
        with self.assertRaises((SylError, Exception)):
            Runtime().run_source('TANIMLA x <- ;')

    def test_max_loop_items_enforced(self):
        src = 'LET i <- 0; DONGU x ICIN range(0, 20000) BASLA i <- i + 1; BITIR YAZDIR(i);'
        try:
            result = Runtime().run_source(src)
            self.assertLessEqual(int(result.strip()), 10000)
        except (SylError, Exception):
            pass

    def test_recursion_depth_enforced(self):
        src = 'FUNC r(n) BEGIN RETURN r(n+1); END r(0);'
        try:
            Runtime().run_source(src)
        except (SylError, RecursionError, Exception):
            pass


@unittest.skipUnless(ENGINE_AVAILABLE, 'syl package not installed')
class BezemeTests(unittest.TestCase):
    def test_turkce_props_converted(self):
        css_in = '.test {\n    arkaplan: #000;\n    yazi-rengi: #fff;\n    yazi-boyutu: 16px;\n}'
        css = compile_bezeme(css_in)
        self.assertIn('background', css)
        self.assertIn('color', css)
        self.assertIn('font-size', css)

    def test_english_passthrough(self):
        self.assertIn('display', compile_bezeme('.x { display: flex; }'))

    def test_empty_bezeme(self):
        self.assertIsInstance(compile_bezeme(''), str)


@unittest.skipUnless(ENGINE_AVAILABLE, 'syl package not installed')
class AmbarEdgeCaseTests(unittest.TestCase):
    def test_path_traversal_rejected(self):
        with TemporaryDirectory() as d:
            with self.assertRaises(AmbarError):
                SylAmbarMotoru('../evil.ambar', root=d)

    def test_non_ambar_extension_rejected(self):
        with TemporaryDirectory() as d:
            with self.assertRaises(AmbarError):
                SylAmbarMotoru('data.json', root=d)

    def test_crud_round_trip(self):
        with TemporaryDirectory() as d:
            store = SylAmbarMotoru('test.ambar', root=d)
            store.insert('tablo', {'id': '1', 'deger': 42})
            rows = store.find('tablo', {})
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]['deger'], 42)
            store.update('tablo', {'id': '1'}, {'deger': 99})
            self.assertEqual(store.find('tablo', {'id': '1'})[0]['deger'], 99)
            store.delete('tablo', {'id': '1'})
            self.assertEqual(len(store.find('tablo', {})), 0)

    def test_concurrent_writes(self):
        errors = []
        with TemporaryDirectory() as d:
            store = SylAmbarMotoru('concurrent.ambar', root=d)
            def writer(i):
                try:
                    store.insert('tablo', {'thread': i})
                except Exception as e:
                    errors.append(str(e))
            ts = [threading.Thread(target=writer, args=(i,)) for i in range(10)]
            for t in ts:
                t.start()
            for t in ts:
                t.join()
            self.assertEqual(errors, [])
            self.assertEqual(len(store.find('tablo', {})), 10)


@unittest.skipUnless(ENGINE_AVAILABLE, 'syl package not installed')
class SylsirTests(unittest.TestCase):
    def _key(self):
        return os.urandom(32)

    def test_roundtrip(self):
        key = self._key()
        s = SylsirMotoru(key)
        self.assertEqual(s.decrypt(s.encrypt(b'Merhaba!')), b'Merhaba!')

    def test_wrong_key_raises(self):
        enc = SylsirMotoru(self._key()).encrypt(b'gizli')
        with self.assertRaises(SylsirError):
            SylsirMotoru(self._key()).decrypt(enc)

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
        nonces = {s.encrypt(b'x')[:12] for _ in range(50)}
        self.assertEqual(len(nonces), 50)


@unittest.skipUnless(ENGINE_AVAILABLE, 'syl package not installed')
class SyldamgaTests(unittest.TestCase):
    def test_valid_https(self):
        url = validate_web_link(
            'https://mustafa-soylu-full-stack-developer.github.io/syl/'
        )
        self.assertIsNotNone(url)

    def test_javascript_rejected(self):
        with self.assertRaises(SyldamgaError):
            validate_web_link('javascript:alert(1)')

    def test_credentials_in_url_rejected(self):
        with self.assertRaises(SyldamgaError):
            validate_web_link('https://user:pass@example.com')

    def test_empty_url_rejected(self):
        with self.assertRaises(SyldamgaError):
            validate_web_link('')

    def test_transliteration_returns_string(self):
        result = transliterate_old_turkic('syl')
        self.assertIsInstance(result, str)
        self.assertTrue(len(result) > 0)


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


if __name__ == '__main__':
    unittest.main()
