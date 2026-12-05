# SYL / Bozok2027 — Proje haritası ve gerçek durum

SYL, Türkçe ve İngilizce komut sözcükleriyle küçük programlar çalıştırmayı,
`.syl` sayfalarını yerel web sunucusunda göstermeyi ve SYLAMBAR adlı tek
dosyalı JSON deposunu denemeyi sağlayan deneysel bir Python yorumlayıcısıdır.
Depodaki CMS, SYLSIR ve SYLDAMGA parçaları bu çekirdeğin etrafındaki
prototiplerdir; hepsi aynı olgunlukta veya üretime hazır tek bir ürün değildir.

## Proje haritası

| Bileşen | Bugün depoda ne var? | Ne vaat etmiyor? |
| --- | --- | --- |
| **SYL** | Türkçe/İngilizce anahtar sözcükleri, blokları, değişkenleri, ifadeleri, döngüleri ve fonksiyonları çalıştıran sınırlı yorumlayıcı; yerel HTTP sunucusu ve şablon desteği | Python'un tamamı, native derleyici, işletim sistemi dili veya ölçülmüş performans üstünlüğü |
| **`.bezeme`** | Türkçe özellik adlarını CSS'e dönüştüren hafif dönüştürücü | Tam CSS doğrulayıcısı veya yeni bir tarayıcı biçimlendirme motoru |
| **SYLAMBAR** | Bir `.ambar` dosyasında zlib ile sıkıştırılmış JSON tabloları; CRUD, atomik dosya değiştirme ve aynı süreç içinde kilitleme | İndeksli/dağıtık veritabanı, süreçler arası eşzamanlılık garantisi, yedekleme planı veya tam ACID veritabanı |
| **Örnek CMS** | Yerel kullanımda ilk kullanıcıya admin rolü; public demo modunda ortak editör kayıtları; oturum/CSRF, içerik alanları, kategori/etiket, sınırlı medya, audit ve dışa aktarma uçları; public demoda 15 dakikalık hesap/içerik/oturum sıfırlaması | Tam bir CMS ürünü: public demo kullanıcıları ortak içeriği görür; rol yönetimi, parola kurtarma, büyük medya kütüphanesi ve üretim sertleştirmesi yok |
| **SYLSIR** | Python AES-GCM adaptörü; public demo modunda SYLAMBAR `.ambar` dosyasını diskte şifrelemek için kullanılır; ana sayfada ayrı Web Crypto metin demosu | Anahtar kasası/kurtarma, TLS veya üretim anahtar yönetimi sağlamaz. Disk şifrelemesi uygulama veya yetkili kullanıcıların veriyi görmesini engellemez |
| **SYLDAMGA** | Kilim esintili görsel üretimi; kayıt/çözümleme API'si; 64 bit dHash benzerlik araması; `/d/<id>` yönlendirmesi; ayrıca süslemeli PNG içinde standart QR üretimi | QR'sız, kriptografik veya her fotoğraf/açı/ışık altında çalışan benzersiz görsel tanıma sistemi |

Detaylı kaynak haritası:

- `src/syl/engine.py` — parser, yorumlayıcı, `.bezeme` ve HTTP uçları
- `src/syl/ambar.py` — SYLAMBAR dosya deposu
- `src/syl/auth.py`, `src/syl/security.py` — örnek oturum, parola ve API korumaları
- `src/syl/sylsir.py` — AES-GCM Python adaptörü
- `src/syl/syldamga.py` — HTTP(S) doğrulama ve QR PNG üretimi
- `ornek_site/anasayfa.syl` — iki dilli tanıtım sitesi ve tarayıcı demoları
- `ornek_cms/anasayfa.syl` — yerel CMS arayüzü prototipi
- `tests/test_syl_motor.py` — dil, depo, güvenlik yardımcıları ve HTTP API testleri

## Parçalar nasıl bir araya gelir?

```text
SYL kaynak dosyası (.syl)
  -> parser ve sınırlandırılmış yorumlayıcı
  -> terminal çıktısı veya yerel HTTP sunucusu
       -> .syl şablonları / .bezeme -> HTML ve CSS
       -> /api/ambar -> SYLAMBAR'daki JSON tabloları
       -> /api/auth -> örnek kullanıcı ve oturum akışı
       -> SYLDAMGA kayıt/çözümleme -> SYLAMBAR -> hedef URL
       -> public demo: SYLSIR AES-GCM -> şifreli .ambar dosyası
```

Tarayıcıdaki örnekler Python motorunun içine gömülü bir frontend framework'ü
değildir; HTML, CSS, JavaScript ve SYL sunucusuyla ayrı katmanlardır. SYLSIR
Python adaptörü ayrı bir API'dir; ana sayfadaki şifreleme denemesi tarayıcının
Web Crypto API'sini kullanır. Bunlar birbirine bağlı bir ürün vizyonuna işaret
eder, ancak şu anda tek bir uçtan uca güvenlik/dağıtım sistemi oluşturmaz.

## SYLDAMGA: QR ve kamera eşleştirmesi farklı işler

1. **QR PNG uç noktası:** `/api/syldamga/qr`, HTTP(S) bağlantısını standart QR
   verisine kodlar; görsel çıktı Göktürk/kilim esintili çerçeveyle süslenir.
   Telefonun yerleşik QR okuyucusu ortadaki QR kodunu okuyabilir. Bu,
   QR'sız yeni bir optik kod standardı değildir.
2. **PWA kamera eşleştirmesi:** Kayıt anındaki görsel 320×320 önizlemeye
   dönüştürülür ve 64 bit fark-hash'i alınır. Tarayıcı canlı kareden aynı tür
   hash çıkarır; sunucu en yakın kaydı Hamming uzaklığıyla arar ve uzaklık
   en çok 18 ise hedefe yönlendirir. Bu bir benzerlik prototipidir; OCR,
   kriptografik doğrulama veya yanlış eşleşmeye karşı güvence değildir.
3. **Paylaşım adresi:** `/d/<id>` sunucu yönlendirmesidir. Adresin başkalarının
   cihazında çalışması için o SYL sunucusuna ağdan erişilebilmelidir.

Kamera erişimi güvenli bağlam (HTTPS veya tarayıcının izin verdiği localhost)
ve kullanıcı izni ister. Rastgele bir telefonun yerleşik kamerası, PWA
çalışmadan özel dHash görselini tanıyıp URL açmaz.

## Güçlü yanlar ve sınırlar

**Neyi kolaylaştırır:** Türkçe/İngilizce komutlarla öğrenme ve prototipleme;
küçük bir SYL dosyasını tek komutla çalıştırma; çekirdekte ek Python paketi
kurmadan yerel deneme; taşınabilir `.ambar` dosyasını inceleyebilme; kaynak
kodu ve sınırları görünür biçimde değiştirebilme.

**Neyi garanti etmez:** Sınırsız kapasite veya özellik, internette her yerde
çalışma, PHP/Python'dan hızlı olma, üretim güvenliği, yedek kaybına karşı
dayanıklılık, çok kullanıcılı ölçek veya kamera ile hatasız tanıma. Her motor,
dosya formatı, sunucu ve kamera iş akışı fiziksel ve teknik sınırlara tabidir.
Özellikle yerel HTTP sunucusu loopback geliştirme içindir; internete doğrudan
açılmamalıdır. Public demo için ayrı Docker/HTTPS hostu, özel API ve şifreleme
anahtarları gereklidir; bu mod da yalnızca herkese açık geçici deneme içindir,
üretim CMS değildir. Yayın yapılandırması için [DEMO_YAYINI.md](DEMO_YAYINI.md)
belgesine bakın.

## Test: otomatik HTTP entegrasyonu ve tarayıcıda manuel deneme

### Otomatik testler

Depo kökünden:

```sh
python3 -m pip install -r requirements.txt
python3 -m unittest discover -s tests -v
python3 -m compileall -q syl_motor.py src tests
```

Testler `unittest` kullanır. HTTP testleri geçici dizinde `ThreadingHTTPServer`
başlatıp gerçek HTTP istekleri gönderir; auth kaydı, CSRF'li SYLAMBAR yazımı,
QR yanıtı, SYLDAMGA kayıt/çözümleme, kimlik doğrulama hatası, CORS ve manifest
yanıtını denetler. Public demo odaklı testler CMS oturumu/CSRF yetkilendirmesini,
Secure cookie'yi, disk üzerindeki AES-GCM şifrelemesini ve veri/oturum
sıfırlamasını da kontrol eder. Diğer testler parser/ifade sınırlarını,
`.ambar` CRUD ve geri almayı, eşzamanlı thread yazımlarını, parola hash'ini
ve ZIP paket bütünlüğünü doğrular.

Bu, **localhost üzerinde otomatik entegrasyon testidir**; herkese açık
internetteki yayına, her işletim sistemi/tarayıcıya veya fiziksel telefon
kamera eşleşmesine dair canlı servis testi değildir. Sürüm için kesin test
sayısını tahmin etmeyin; komutun kendi çıktısını esas alın.

### Tarayıcıda manuel duman testi

```sh
python3 syl_motor.py ornek_site/anasayfa.syl --no-browser --port 9000
```

Başka bir terminalde:

```sh
curl -i http://127.0.0.1:9000/__health
curl -i http://127.0.0.1:9000/
curl -i http://127.0.0.1:9000/gorunum.bezeme
```

Beklenenler: `/__health` HTTP 200 ve motor sürümünü; `/` HTML'i; `.bezeme`
rotası dönüştürülmüş `text/css` içeriğini verir. Tarayıcıda ayrıca TR/EN
değişimini, canlı kod alanında başarılı ve hatalı kodu, SYLAMBAR ekle/bul
işlemini ve SYLSIR metin denemesini kontrol edin. SYLDAMGA kamera testi için
HTTPS altında, kamera izni verilmiş gerçek cihazda ayrıca denenmelidir.

Test komutu sunucuyu başlatmaz veya durdurmaz; duman testi için ayrı terminali
`Ctrl+C` ile kapatın. Test sırasında üretilen örnek `.ambar` dosyalarını
üretim verisi olarak kullanmayın.

## Yol haritasını okuma

`CHANGELOG.md` doğrulanmış kaynak değişikliklerini ve henüz yayımlanmamış
planları ayırır. `CMS_REHBERI.md` ve `SYLDAMGA_VIZYONU.md` içindeki gelecek
zamanlı maddeler ürün gereksinimi/tasarım hedefidir; mevcut kodun özelliği
olarak değerlendirilmemelidir. Tarih, sürüm, güvenlik veya performans iddiaları
ancak doğrulanabilir kayıt/test/ölçümle eklenmelidir.

## Anahtar kelimeler

SYL programlama dili, Türkçe programlama dili, bilingual programming language,
Python tabanlı yorumlayıcı, SYL web motoru, `.syl` dosyası, `.bezeme` CSS,
SYLAMBAR JSON veri deposu, yerel CMS prototipi, SYLSIR AES-GCM,
SYLDAMGA görsel damga, PWA kamera eşleştirmesi, Bozok2027.
