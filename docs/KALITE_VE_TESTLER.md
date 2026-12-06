# SYL Kalite Kontrolü ve Test Matrisi

Bu belge depoda uygulanmış kontrolleri ve manuel doğrulama adımlarını açıklar.
Bir özelliğin demo olması ile gerçek güvenlik modülü olması farklıdır. Güncel
bileşen durumu ve sistem sınırları için önce
[PROJE_DURUMU.md](PROJE_DURUMU.md) dosyasına bakın.

## Otomatik test alanları

| Alan | Kontrol | Komut |
| --- | --- | --- |
| Dil motoru | Türkçe/İngilizce anahtarlar, kapsam ve güvenli ifadeler | `python3 -m unittest discover -s tests -v` |
| `.bezeme` | Türkçe stil adlarının CSS karşılıkları | Aynı test komutu |
| SYLAMBAR | İkili format, CRUD, thread kilidi, bozuk yazmada geri alma | Aynı test komutu |
| HTTP API | Geçici localhost sunucusunda auth, CSRF, SYLAMBAR, CORS, manifest | Aynı test komutu |
| Paket | ZIP bütünlüğü ve çalıştırmak için gerekli dosyalar | Aynı test komutu |
| Üyelik | PBKDF2 parola hash'i ve oturum iptali | Aynı test komutu |
| Public demo | Oturum/CSRF ile CMS yazma, Secure cookie, 15 dakikalık reset ve session temizliği | Aynı test komutu |
| SYLSIR | AES-GCM şifrele/çöz turu ve `.ambar` diskte şifreli kalması | Aynı test komutu |
| SYLDAMGA | Kayıt/çözümleme API, süslemeli QR PNG üretimi, HTTP(S) doğrulama | Aynı test komutu |

SYLSIR ve QR testleri için opsiyonel bağımlılıkları kurun:

```sh
python3 -m pip install -r requirements.txt
python3 -m unittest discover -s tests -v
python3 -m compileall -q syl_motor.py src tests
```

HTTP testleri internet servisine bağlanmaz: test kendi `ThreadingHTTPServer`
örneğini geçici bir portta ve geçici veri dizininde açar, sonra kapatır. Bu
gerçek HTTP entegrasyonudur ama uzak ortama, tarayıcıya veya fiziksel kamera
donanımına yönelik canlı yayın testi değildir.

## Yerel web duman testi

Birinci terminal:

```sh
python3 syl_motor.py ornek_site/anasayfa.syl --no-browser --port 9000
```

İkinci terminal:

```sh
curl -i http://127.0.0.1:9000/__health
curl -i http://127.0.0.1:9000/
curl -i http://127.0.0.1:9000/gorunum.bezeme
```

Beklenen sonuçlar:

- `/__health` HTTP 200 ve motor sürümünü verir.
- `/` HTML, `.bezeme` rotası `text/css` döndürür.
- Örnek betik beklenen satırları yazdırır: `python3 syl_motor.py ornekler/merhaba.syl`.
- Tarayıcıda canlı kod alanı hem çıktı hem hata gösterebilir.
- `python3 syl_motor.py stil.bezeme` CSS çıktısı verir.
- Paket testi ZIP'i açıp gerekli dosyaları ve arşiv bütünlüğünü kontrol eder.

Tarayıcıdaki canlı demo kontrolleri otomatik testin yerine geçmez. Kamera
özelliğini test etmek için HTTPS, tarayıcı izni ve fiziksel cihaz gerekir.
Test sunucusunu terminalde `Ctrl+C` ile kapatın.

## Modül durumu

| Bileşen | Durum | Gerçek sonuç |
| --- | --- | --- |
| SYL çekirdeği | Uygulanmış demo motor | Dosya yürütme, ifadeler, bloklar ve web sunucusu |
| SYLAMBAR | Uygulanmış dosya deposu | Zlib sıkıştırmalı JSON, atomik yazım, HTTP API |
| Public demo | Geçici ortak demo modu | HTTPS arkasındaki container hostta hesap/içerik/oturum 900 saniyede sıfırlanır; public servis/üretim CMS değildir |
| SYLSIR | Uygulanmış kriptografi adaptörü ve tarayıcı denemesi | Public demo `.ambar` dosyası diskte AES-GCM ile şifrelenir; browser Web Crypto örneği ayrı akıştır; üretim anahtar yönetimi yoktur |
| SYLDAMGA | Görsel/QR prototipi | QR çıktısının içinde standart QR bulunur; PWA eşleştirmesi 64 bit dHash benzerlik aramasıdır |
| CMS başlangıcı | Uygulanmış yerel prototip | Oturum, CSRF, roller, içerik API'si, sınırlı medya, audit, backup ve export bulunur; rol yönetim arayüzü/TLS/üretim politikası yoktur |

## Güvenlik kabul sınırları

- Loopback dışında sunucuyu internet yüzüne açmayın.
- Üretim yöneticisi anahtarını HTML veya JavaScript içine gömmeyin.
- Public demo yalnızca ayrı, HTTPS arkasındaki hostta ve
  [DEMO_YAYINI.md](DEMO_YAYINI.md) içindeki zorunlu secrets ile çalıştırılmalıdır.
  Kullanıcı verisi ortak ve geçicidir; gerçek kişisel/gizli veri girmeyin.
- AES-GCM at-rest şifrelemesi uygulama belleğinde veya oturum açmış ortak demo
  kullanıcılarından veriyi gizlemez; anahtar hostun secret store'unda kalmalıdır.
- CMS'te örnek amaçlı CSRF, oturum, rol kontrolü ve PBKDF2 hash'i vardır;
  HTTPS yoktur ve medya içeriği/gerçek MIME doğrulaması üretim seviyesinde
  değildir. Bu kontrolleri üretim sertleştirmesi olarak kabul etmeyin.
- Görsel parmak izi kriptografik kimlik değildir. Otomatik yönlendirme PWA
  kamera eşleşmesiyle çalışır; standart telefon kameraları rastgele görselden
  URL açmaz.
- Bu depo üretim CMS veya çok kiracılı servis olarak sunulmaz.
