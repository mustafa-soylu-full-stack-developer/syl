import json
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
import threading
from tempfile import TemporaryDirectory
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from syl_motor import (
    SYL_VERSION,
    AmbarError,
    Runtime,
    SylAmbarMotoru,
    SylError,
    SylGuvenlikKalkani,
    compile_bezeme,
)
from syl.ambar import AMBAR_SIGNATURE, sanitize_html
from syl.auth import SessionStore, hash_password, verify_password
from syl.sylsir import SylsirMotoru
from syl.syldamga import (
    SyldamgaError,
    generate_qr_png,
    generate_syldamga_qr_png,
    transliterate_old_turkic,
    validate_web_link,
)
from syl.engine import _make_handler, run_server


class SylRuntimeTests(unittest.TestCase):
    def test_cms_download_package_is_complete_and_valid(self):
        package = Path(__file__).resolve().parents[1] / "ornek_site" / "syl-cms-demo.zip"
        self.assertTrue(package.is_file())
        with zipfile.ZipFile(package) as archive:
            bad_member = archive.testzip()
            names = set(archive.namelist())
            self.assertIsNone(bad_member)
            self.assertIn("syl_motor.py", names)
            self.assertIn("Dockerfile", names)
            self.assertIn(".dockerignore", names)
            self.assertIn("src/syl/engine.py", names)
            self.assertIn("ornek_cms/anasayfa.syl", names)
            self.assertIn("ornek_cms/kurulum.sh", names)
            self.assertIn("ornek_cms/kurulum.ps1", names)
            self.assertIn("docs/KURULUM.md", names)
            self.assertIn("docs/CMS_REHBERI.md", names)
            self.assertIn("docs/PROJE_DURUMU.md", names)
            self.assertIn("docs/README.md", names)
            self.assertIn("docs/DEMO_YAYINI.md", names)
            self.assertIn("docs/AI_CMS_PROMPTU.md", names)
            self.assertIn("PAKET_BILGISI.json", names)

    def test_version_is_centralized(self):
        self.assertEqual(SYL_VERSION, "2.655")

    def test_bilingual_control_flow_and_functions(self):
        source = """\
TANIMLA toplam <- 0;
DONGU sayi ICIN range(1, 4) BASLA
    IF sayi > 1 BEGIN
        toplam <- toplam + sayi;
    END
    ELSE BEGIN
        toplam <- toplam + 10;
    END
BITIR
FUNC ikiyle_carp(sayi) BEGIN
    RETURN sayi * 2;
END
YAZDIR(ikiyle_carp(toplam));
"""
        self.assertEqual(Runtime().run_source(source), "30\n")

    def test_turkish_function_and_return_aliases(self):
        source = """\
FONKSIYON topla(a, b) BASLA
    GERI_DON a + b;
BITIR
YAZDIR(topla(2, 3));
"""
        self.assertEqual(Runtime().run_source(source), "5\n")

    def test_template_interpolation_escapes_values(self):
        runtime = Runtime()
        runtime.variables["ad"] = "<Mustafa>"
        self.assertEqual(runtime.evaluate_template("<p>{{ ad }}</p>"), "<p>&lt;Mustafa&gt;</p>")
        self.assertIn("Mustafa SOYLU", runtime.evaluate_template("{{ author }}"))

    def test_module_hooks_are_explicitly_registered(self):
        runtime = Runtime()
        runtime.register_module_hook("sylsir", lambda value: value + 1)
        self.assertEqual(runtime.call_module_hook("SYLSIR", 4), 5)
        runtime.run_source('MODUL_BAGLA("SYLDAMGA");')
        with self.assertRaises(SylError):
            runtime.call_module_hook("SYLDAMGA")

    def test_routes_resolve_inside_the_program_root(self):
        with TemporaryDirectory() as directory:
            page = Path(directory) / "page.syl"
            page.write_text("<h1>hello</h1>", encoding="utf-8")
            runtime = Runtime(root=directory)
            runtime.run_source('SAYFA("/", "page.syl");')
            self.assertEqual(runtime.routes["/"], page.resolve())
            with self.assertRaises(SylError):
                runtime.run_source('ROUTE("/escape", "../outside.syl");')

    def test_unsafe_expressions_and_oversized_ranges_are_rejected(self):
        with self.assertRaises(SylError):
            Runtime().run_source('YAZDIR((1).__class__);')
        with self.assertRaises(SylError):
            Runtime(max_loop_items=3).run_source(
                "DONGU n ICIN range(4) BASLA\nPRINT(n);\nBITIR"
            )
        with self.assertRaises(SylError):
            Runtime().run_source('YAZDIR("x" * 100000000);')
        with self.assertRaises(SylError):
            Runtime().run_source("RETURN 1;")
        with self.assertRaises(SylError):
            Runtime().run_source("IF True BEGIN\nPRINT(1);\n")
        with self.assertRaises(SylError):
            Runtime().run_source('TANIMLA old = "python";')

    def test_bezeme_properties_translate_without_changing_selectors(self):
        css = compile_bezeme(
            "body {\n arkaplan: #10131d;\n yazi-rengi: white;\n"
            " kose-yuvarla: 1rem;\n canlandir: appear 1s ease;\n}"
        )
        self.assertEqual(
            css,
            "body{background:#10131d;color:white;border-radius:1rem;animation:appear 1s ease;}",
        )

    def test_ambar_binary_round_trip_and_crud(self):
        with TemporaryDirectory() as directory:
            store = SylAmbarMotoru("records.ambar", directory)
            saved = store.insert("notes", {"message": "hello"})
            self.assertEqual(saved["message"], "hello")
            self.assertTrue(saved["_id"])
            self.assertTrue(saved["_zaman"])
            self.assertEqual(store.path.read_bytes()[: len(AMBAR_SIGNATURE)], AMBAR_SIGNATURE)
            self.assertEqual(store.find("notes", {"message": "hello"}), [saved])
            self.assertEqual(store.update("notes", {"_id": saved["_id"]}, {"message": "updated"}), 1)
            self.assertEqual(store.find("notes")[0]["message"], "updated")
            self.assertEqual(store.delete("notes", {"_id": saved["_id"]}), 1)
            self.assertEqual(store.find("notes"), [])
            reopened = SylAmbarMotoru("records.ambar", directory)
            self.assertEqual(reopened.find("notes"), [])
            self.assertFalse(store.path.with_name("records.ambar.tmp").exists())

    def test_ambar_example_is_repeatable(self):
        example = Path(__file__).resolve().parents[1] / "ornekler" / "ambar.syl"
        source = example.read_text(encoding="utf-8")
        with TemporaryDirectory() as directory:
            runtime = Runtime(root=directory)
            runtime.run_source(source)
            runtime.run_source(source)
            remaining = runtime.ambar.find("urunler")
            self.assertEqual(len(remaining), 1)
            self.assertEqual(remaining[0]["ad"], "Bozok2027 defteri")
            self.assertEqual(remaining[0]["stok"], 8)

    def test_password_hash_and_sylsir_round_trip(self):
        encoded = hash_password("guvenli-parola")
        self.assertTrue(verify_password("guvenli-parola", encoded))
        self.assertFalse(verify_password("yanlis-parola", encoded))
        motor = SylsirMotoru.from_bytes(bytes(range(32)))
        encrypted = motor.encrypt(b"SYL gizli veri")
        self.assertNotEqual(encrypted[12:], b"SYL gizli veri")
        self.assertEqual(motor.decrypt(encrypted), b"SYL gizli veri")
        sessions = SessionStore(lifetime_seconds=3600)
        first = sessions.create("user-1")
        second = sessions.create("user-1")
        sessions.delete_for_user("user-1")
        self.assertIsNone(sessions.get(first.token))
        self.assertIsNone(sessions.get(second.token))

    def test_sylsir_encrypts_ambar_at_rest_and_demo_reset_clears_sessions(self):
        with TemporaryDirectory() as directory:
            runtime = Runtime(root=directory)
            motor = SylsirMotoru.from_bytes(bytes(range(32)))
            runtime.register_ambar_crypto_hooks(motor.encrypt, motor.decrypt)
            store = runtime.open_ambar("protected.ambar")
            store.insert("cms_icerikler", {"govde": "private demo text"})
            session = runtime.sessions.create("demo-user")

            encrypted_file = store.path.read_bytes()
            self.assertNotIn(b"private demo text", encrypted_file)
            self.assertGreater(len(encrypted_file), len(AMBAR_SIGNATURE))
            self.assertEqual(store.find("cms_icerikler")[0]["govde"], "private demo text")

            removed = runtime.reset_demo_data()
            self.assertEqual(removed, 1)
            self.assertEqual(store.find("cms_icerikler"), [])
            self.assertIsNone(runtime.sessions.get(session.token))
            self.assertEqual(store.path.read_bytes()[:len(AMBAR_SIGNATURE)], AMBAR_SIGNATURE)

    def test_public_demo_rejects_invalid_encryption_key_without_opening_store(self):
        with TemporaryDirectory() as directory:
            runtime = Runtime(root=directory)
            environment = {
                "SYL_PUBLIC_DEMO": "1",
                "SYL_COOKIE_SECURE": "1",
                "SYL_AMBAR_KEY": "c2hvcnQ=",
                "SYL_DEMO_RESET_SECONDS": "900",
            }
            with patch.dict("os.environ", environment, clear=False):
                with self.assertRaisesRegex(SylError, "valid 32-byte SYL_AMBAR_KEY"):
                    run_server(runtime, api_key="private-test-key")
            self.assertIsNone(runtime.ambar)

    def test_syldamga_qr_png_is_generated(self):
        png = generate_qr_png("https://bozok2027.example")
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertGreater(len(png), 100)
        syldamga_png = generate_syldamga_qr_png("https://bozok2027.example")
        self.assertTrue(syldamga_png.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertGreater(len(syldamga_png), len(png))
        for target in (
            "https://bozok2027.example",
            "https://wa.me/905551234567",
            "https://instagram.com/syl_programlama",
            "https://facebook.com/sylprogramlama",
            "https://linkedin.com/in/mustafa-soylu",
            "https://youtube.com/@bozok2027",
            "https://x.com/sylprogramlama",
        ):
            with self.subTest(target=target):
                rendered = generate_syldamga_qr_png(target)
                self.assertTrue(rendered.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertEqual(validate_web_link("https://example.com/merhaba"), "https://example.com/merhaba")
        self.assertTrue(transliterate_old_turkic("syl").startswith("𐰽"))
        with self.assertRaises(SyldamgaError):
            validate_web_link("javascript:alert(1)")
        with self.assertRaises(SyldamgaError):
            validate_web_link("https://bad host.example")

    def test_ambar_writes_are_thread_safe_and_reject_bad_paths(self):
        with TemporaryDirectory() as directory:
            store = SylAmbarMotoru("safe.ambar", directory)
            errors = []

            def insert_batch(batch):
                try:
                    for number in range(10):
                        store.insert("events", {"batch": batch, "number": number})
                except Exception as error:
                    errors.append(error)

            workers = [threading.Thread(target=insert_batch, args=(batch,)) for batch in range(4)]
            for worker in workers:
                worker.start()
            for worker in workers:
                worker.join()
            self.assertEqual(errors, [])
            self.assertEqual(len(store.find("events")), 40)
            self.assertEqual(
                SylAmbarMotoru("../../still-inside.ambar", directory).path.parent,
                Path(directory).resolve(),
            )
            with self.assertRaises(AmbarError):
                SylAmbarMotoru("not-a-database.txt", directory)

    def test_ambar_failed_serialization_rolls_back_memory(self):
        with TemporaryDirectory() as directory:
            store = SylAmbarMotoru("rollback.ambar", directory)
            with self.assertRaises(AmbarError):
                store.insert("bad", {"number": float("nan")})
            self.assertEqual(store.find("bad"), [])
            self.assertFalse(store.path.with_name("rollback.ambar.tmp").exists())

    def test_security_key_and_rate_limiter(self):
        guard = SylGuvenlikKalkani(requests_per_second=2)
        self.assertTrue(guard.verify_key("secret", "secret"))
        self.assertFalse(guard.verify_key("wrong", "secret"))
        self.assertTrue(guard.allow_request("127.0.0.1", now=10))
        self.assertTrue(guard.allow_request("127.0.0.1", now=10.2))
        self.assertFalse(guard.allow_request("127.0.0.1", now=10.3))
        self.assertTrue(guard.allow_request("127.0.0.1", now=11.1))

    def test_recursive_api_html_sanitization_is_idempotent(self):
        value = {"items": ["<script>alert(1)</script>", {"quote": '"unsafe"'}]}
        sanitized = sanitize_html(value)
        self.assertEqual(sanitize_html(sanitized), sanitized)
        self.assertNotIn("<script>", sanitized["items"][0])

    def test_auth_sessions_csrf_and_crypto_qr_http_api(self):
        with TemporaryDirectory() as directory:
            runtime = Runtime(root=directory)
            server = ThreadingHTTPServer(
                ("127.0.0.1", 0),
                _make_handler(runtime, "test-secret", SylGuvenlikKalkani()),
            )
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            base_url = f"http://127.0.0.1:{server.server_port}"
            try:
                register = Request(
                    f"{base_url}/api/auth",
                    data=json.dumps({
                        "islem": "kayit",
                        "eposta": "admin@example.com",
                        "parola": "guvenli-parola",
                    }).encode(),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urlopen(register) as response:
                    auth = json.loads(response.read())
                    cookie = response.headers["Set-Cookie"].split(";", 1)[0]
                self.assertIn("@", auth["kullanici"]["eposta"])

                cms = Request(
                    f"{base_url}/api/ambar",
                    data=json.dumps({
                        "islem": "ekle",
                        "tablo": "cms_icerikler",
                        "veri": {"baslik": "Merhaba"},
                    }).encode(),
                    headers={
                        "Content-Type": "application/json",
                        "SYL-ANAHTAR": "test-secret",
                        "Cookie": cookie,
                        "X-SYL-CSRF": auth["csrf"],
                    },
                    method="POST",
                )
                with urlopen(cms) as response:
                    inserted = json.loads(response.read())
                self.assertEqual(inserted["kayit"]["baslik"], "Merhaba")

                qr_request = Request(
                    f"{base_url}/api/syldamga/qr?url=https%3A%2F%2Fexample.com%2Fpage"
                )
                with urlopen(qr_request) as response:
                    self.assertEqual(response.headers["Content-Type"], "image/png")
                    self.assertTrue(response.read().startswith(b"\x89PNG"))
                fingerprint = "0101010101010101" * 4
                seal_register = Request(
                    f"{base_url}/api/syldamga/register",
                    data=json.dumps({
                        "target": "https://example.com/damga",
                        "style": "gokturk",
                        "glyph": "gokturk",
                        "fingerprint": fingerprint,
                        "image": "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQ",
                        "text": "SYLDAMGA test kaydı",
                    }).encode(),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urlopen(seal_register) as response:
                    seal = json.loads(response.read())
                self.assertEqual(response.headers["Content-Type"], "application/json; charset=utf-8")
                self.assertTrue(seal["share_url"].startswith("/d/SYL-"))

                seal_resolve = Request(
                    f"{base_url}/api/syldamga/resolve",
                    data=json.dumps({"fingerprint": fingerprint}).encode(),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urlopen(seal_resolve) as response:
                    resolved = json.loads(response.read())
                self.assertEqual(resolved["target"], "https://example.com/damga")
            finally:
                server.shutdown()
                server.server_close()
                worker.join(timeout=2)

    def test_cms_category_media_and_lifecycle_validation(self):
        with TemporaryDirectory() as directory:
            runtime = Runtime(root=directory)
            runtime.open_ambar("cms-validation.ambar")

            category = runtime.ambar.insert("cms_kategoriler", {"ad": "Haber", "slug": "haber"})
            media = runtime.ambar.insert("cms_medya", {
                "dosya_adı": "image.png",
                "mime": "image/png",
                "veri_url": "data:image/png;base64,iVBORw0KGgo=",
            })
            content = runtime.ambar.insert("cms_icerikler", {
                "baslik": "İçerik",
                "slug": "icerik",
                "durum": "taslak",
                "medya_id": media["_id"],
                "kategori": "Haber",
            })

            self.assertEqual(category["slug"], "haber")
            self.assertEqual(media["dosya_adı"], "image.png")
            self.assertEqual(content["durum"], "taslak")
            self.assertTrue(runtime.ambar.update(
                "cms_icerikler",
                {"_id": content["_id"]},
                {"durum": "yayında"},
            ))
            self.assertEqual(
                runtime.ambar.find("cms_icerikler", {"_id": content["_id"]})[0]["durum"],
                "yayında",
            )

    def test_authenticated_ambar_http_api_and_cors(self):
        with TemporaryDirectory() as directory:
            runtime = Runtime(root=directory)
            server = ThreadingHTTPServer(
                ("127.0.0.1", 0),
                _make_handler(runtime, "test-secret", SylGuvenlikKalkani()),
            )
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            base_url = f"http://127.0.0.1:{server.server_port}"
            try:
                body = json.dumps(
                    {"islem": "ekle", "tablo": "notes", "veri": {"text": "<script>bad</script>"}}
                ).encode()
                request = Request(
                    f"{base_url}/api/ambar",
                    data=body,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with self.assertRaises(HTTPError) as response:
                    urlopen(request)
                self.assertEqual(response.exception.code, 401)
                response.exception.close()
                self.assertEqual(response.exception.headers["Access-Control-Allow-Origin"], "*")

                request.add_header("SYL-ANAHTAR", "test-secret")
                with urlopen(request) as response:
                    inserted = json.loads(response.read())
                    self.assertEqual(response.status, 200)
                self.assertIn("&lt;script&gt;", inserted["kayit"]["text"])
                find_request = Request(
                    f"{base_url}/api/ambar",
                    data=json.dumps({"islem": "bul", "tablo": "notes"}).encode(),
                    headers={"Content-Type": "application/json", "SYL-ANAHTAR": "test-secret"},
                    method="POST",
                )
                with urlopen(find_request) as response:
                    found = json.loads(response.read())
                self.assertEqual(found["kayitlar"], [inserted["kayit"]])
                with urlopen(Request(f"{base_url}/manifest.json")) as response:
                    self.assertEqual(json.loads(response.read())["display"], "standalone")
            finally:
                server.shutdown()
                server.server_close()
                worker.join(timeout=2)

    def test_public_demo_users_can_use_csrf_cms_api_without_browser_api_key(self):
        with TemporaryDirectory() as directory:
            runtime = Runtime(root=directory)
            runtime.public_demo = True
            server = ThreadingHTTPServer(
                ("127.0.0.1", 0),
                _make_handler(runtime, "private-server-key", SylGuvenlikKalkani()),
            )
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            base_url = f"http://127.0.0.1:{server.server_port}"
            try:
                register = Request(
                    f"{base_url}/api/auth",
                    data=json.dumps({
                        "islem": "kayit",
                        "eposta": "demo@example.com",
                        "parola": "guvenli-parola",
                    }).encode(),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urlopen(register) as response:
                    auth = json.loads(response.read())
                    cookie = response.headers["Set-Cookie"].split(";", 1)[0]
                    self.assertIn("Secure", response.headers["Set-Cookie"])
                self.assertEqual(auth["kullanici"]["rol"], "editor")

                insert = Request(
                    f"{base_url}/api/ambar",
                    data=json.dumps({
                        "islem": "ekle",
                        "tablo": "cms_icerikler",
                        "veri": {"baslik": "Public demo"},
                    }).encode(),
                    headers={
                        "Content-Type": "application/json",
                        "Cookie": cookie,
                        "X-SYL-CSRF": auth["csrf"],
                    },
                    method="POST",
                )
                with urlopen(insert) as response:
                    self.assertEqual(json.loads(response.read())["kayit"]["baslik"], "Public demo")

                protected = Request(
                    f"{base_url}/api/ambar",
                    data=json.dumps({
                        "islem": "ekle",
                        "tablo": "private",
                        "veri": {"value": "no key"},
                    }).encode(),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with self.assertRaises(HTTPError) as response:
                    urlopen(protected)
                self.assertEqual(response.exception.code, 401)
                response.exception.close()
            finally:
                server.shutdown()
                server.server_close()
                worker.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
