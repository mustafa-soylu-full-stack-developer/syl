# -*- coding: utf-8 -*-
"""
test_additional.py
Ek kenar durum testleri — tum importlar syl_motor.py ile uyumlu.
"""
import os
import threading
import unittest
from tempfile import TemporaryDirectory

# Tum importlari tek try/except ile sar
try:
    from syl_motor import (
        SYL_VERSION,
        AmbarError,
        Runtime,
        SylAmbarMotoru,
        SylError,
        compile_bezeme,
    )
    from syl.auth import hash_password, verify_password, SessionStore
    from syl.sylsir import SylsirMotoru, SylsirError
    from syl.syldamga import SyldamgaError, validate_web_link, transliterate_old_turkic
    ENGINE_AVAILABLE = True
except ImportError as _e:
    ENGINE_AVAILABLE = False


@unittest.skipUnless(ENGINE_AVAILABLE, 'syl package not installed')
class ImportSmokeTest(unittest.TestCase):
    """Paket importlarinin basarili oldugunu dogrular."""

    def test_version_is_string(self):
        self.assertIsInstance(SYL_VERSION, str)
        self.assertTrue(len(SYL_VERSION) >= 1)

    def test_runtime_instantiation(self):
        rt = Runtime()
        self.assertIsNotNone(rt)

    def test_compile_bezeme_empty(self):
        result = compile_bezeme('')
        self.assertIsInstance(result, str)

    def test_compile_bezeme_english_passthrough(self):
        result = compile_bezeme('.x { display: flex; }')
        self.assertIn('display', result)

    def test_compile_bezeme_turkish_props(self):
        css_in = '.test {\n    arkaplan: #000;\n    yazi-rengi: #fff;\n}'
        result = compile_bezeme(css_in)
        self.assertIn('background', result)


@unittest.skipUnless(ENGINE_AVAILABLE, 'syl package not installed')
class KeywordSmokeTest(unittest.TestCase):
    """Bilingual keyword calistirma smoke testleri."""

    def _run(self, src):
        return Runtime().run_source(src)

    def test_turkce_tanimla(self):
        self.assertEqual(self._run('TANIMLA x <- 7; YAZDIR(x);').strip(), '7')

    def test_english_let(self):
        self.assertEqual(self._run('LET x <- 7; PRINT(x);').strip(), '7')

    def test_toplama(self):
        self.assertEqual(self._run('LET a <- 3; LET b <- 4; PRINT(a + b);').strip(), '7')

    def test_string_concat(self):
        result = self._run('LET s <- "Syl"; PRINT(s + " v2");')
        self.assertIn('Syl v2', result)


@unittest.skipUnless(ENGINE_AVAILABLE, 'syl package not installed')
class AmbarSmokeTest(unittest.TestCase):
    """SylAmbarMotoru temel CRUD smoke testi."""

    def test_path_traversal_rejected(self):
        with TemporaryDirectory() as d:
            with self.assertRaises(AmbarError):
                SylAmbarMotoru('../evil.ambar', d)

    def test_extension_check(self):
        with TemporaryDirectory() as d:
            with self.assertRaises(AmbarError):
                SylAmbarMotoru('data.json', d)

    def test_insert_find(self):
        with TemporaryDirectory() as d:
            store = SylAmbarMotoru('test.ambar', d)
            store.insert('tablo', {'id': '1', 'val': 42})
            rows = store.find('tablo', {})
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]['val'], 42)


@unittest.skipUnless(ENGINE_AVAILABLE, 'syl package not installed')
class SylsirSmokeTest(unittest.TestCase):
    """AES-256-GCM roundtrip smoke testi."""

    def test_encrypt_decrypt(self):
        key = os.urandom(32)
        s = SylsirMotoru(key)
        pt = b'Merhaba SYL!'
        self.assertEqual(s.decrypt(s.encrypt(pt)), pt)

    def test_wrong_key(self):
        enc = SylsirMotoru(os.urandom(32)).encrypt(b'x')
        with self.assertRaises(SylsirError):
            SylsirMotoru(os.urandom(32)).decrypt(enc)

    def test_bad_key_size(self):
        with self.assertRaises(SylsirError):
            SylsirMotoru(b'kisa')


@unittest.skipUnless(ENGINE_AVAILABLE, 'syl package not installed')
class SyldamgaSmokeTest(unittest.TestCase):
    def test_valid_url(self):
        r = validate_web_link('https://mustafa-soylu-full-stack-developer.github.io/syl/')
        self.assertIsNotNone(r)

    def test_javascript_blocked(self):
        with self.assertRaises(SyldamgaError):
            validate_web_link('javascript:void(0)')

    def test_empty_blocked(self):
        with self.assertRaises(SyldamgaError):
            validate_web_link('')

    def test_transliterate(self):
        r = transliterate_old_turkic('syl')
        self.assertIsInstance(r, str)


@unittest.skipUnless(ENGINE_AVAILABLE, 'syl package not installed')
class AuthSmokeTest(unittest.TestCase):
    def test_hash_verify(self):
        pwd = 'GucluParola123!'
        self.assertTrue(verify_password(pwd, hash_password(pwd)))

    def test_wrong_pwd(self):
        self.assertFalse(verify_password('yanlis', hash_password('dogru123!')))

    def test_short_raises(self):
        with self.assertRaises(ValueError):
            hash_password('kisa')

    def test_session(self):
        store = SessionStore()
        s = store.create('u1')
        self.assertIsNotNone(store.get(s.token))
        store.delete(s.token)
        self.assertIsNone(store.get(s.token))


if __name__ == '__main__':
    unittest.main()
