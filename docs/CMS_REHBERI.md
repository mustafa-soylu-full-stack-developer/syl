# SYL ile Gelişmiş CMS Tasarım Rehberi

Bu belge yapay zekaya veya geliştirici ekibine verilebilecek hedef,
mimari ve güvenlik bağlamını açıklar. Kod kaynakları ile tasarım
hedefleri birbirinden ayrılmıştır.

> **Durum ayrımı:** bu rehber, uygulanmış başlangıç CMS'ini ve daha geniş CMS
> hedeflerini birlikte anlatır. Gerçekten çalışan parçalar, eksikler ve test
> adımları için [PROJE_DURUMU.md](PROJE_DURUMU.md) ve
> [KALITE_VE_TESTLER.md](KALITE_VE_TESTLER.md) dosyalarına bakın. Bu bir
> WordPress benzeri tamamlanmış CMS veya üretim dağıtım kılavuzu değildir.

## Hedef ve bugün çalışan kapsam

Depodaki CMS prototipi bugün kullanıcı kaydı/girişi, ilk hesapta admin rolü,
oturum/CSRF, içerik CRUD API'si, durum alanı, medya kaydı için 256 KiB sınırı,
denetim kaydı, JSON yedek indirme ve yayınlanmış içerikleri statik JSON/HTML
olarak dışa aktarma uçlarını içerir. Arayüzde içerik ekleme/düzenleme/silme,
arama ve durum filtresi bulunur. Bu özellikler örnek kapsamındadır.

Aşağıdakiler daha geniş ürün hedefleridir; mevcut UI/API tamamlandı demek
değildir:

- İçerik ekleme, taslak, yayınlama ve arşivleme
- Sayfa, gönderi, kategori, etiket ve menü yönetimi
- Kullanıcı hesapları, roller ve izinler
- Medya kütüphanesi ve varyant yönetimi
- Arama, önbellek ve yeniden oluşturulabilir statik çıktı
- Çoklu dil/TR-EN yönetimi
- Yedekleme, geri yükleme ve denetim kaydı
- Güvenli oturum açma ve parola sıfırlama
- SYLSIR ile hassas alanları şifreleme
- SYLDAMGA ile görsel imzalı yayın/medya damgası

## Mimari

```mermaid
flowchart LR
    Browser["Tarayıcı"] --> Gateway["HTTPS / Proxy"]
    Gateway --> SYL["SYL Web Motoru"]
    SYL --> Auth["Oturum / Yetki katmanı"]
    Auth --> CMS["CMS iş kuralları"]
    CMS --> Ambar["SYLAMBAR veri tabanları"]
    CMS --> Sir["SYLSIR şifreleme bağlantısı"]
    CMS --> Damga["SYLDAMGA görsel imza"]
    CMS --> Media["Medya depolama"]
```

Önerilen motor sınırı: kimlik doğrulama, oturum, dosya yükleme, arama,
e-posta, oran sınırlama ve günlükleme Python güvenli katmanında yapılır.
İçerik şablonları `.syl` ve stiller `.bezeme` ile sunulur.

## SYLAMBAR veri modeli

Tabloları varsayılan olarak şu şekilde ayırın:

| Tablo | Ana alanlar |
| --- | --- |
| `kullanicilar` | `_id`, `eposta`, `parola_hash`, `rol`, `_zaman` |
| Bellek içi oturumlar | Token, kullanıcı kimliği, süre sonu ve CSRF token'ı; sunucu yeniden başlayınca kaybolur |
| `cms_icerikler` | `_id`, `baslik`, `slug`, `govde`, `durum`, `dil`, kategori/etiket alanları, `_zaman` |
| `cms_kategoriler`, `cms_etiketler` | Genel CMS API'si üzerinden kayıt; ayrı yönetim ekranı yok |
| `cms_medya` | Sınırlı boyutta base64 data URL; harici dosya/CDN depolaması yok |
| `cms_denetim` | Bazı CMS işlemleri için kullanıcı, eylem, hedef ve ayrıntı |

Bu depoda `_id` ve `_zaman` Ambar tarafından eklenir. Parolalar PBKDF2-HMAC
SHA-256 ile hash'lenir. Oturumlar bellektedir; e-posta/parola sıfırlama ve
rol yönetim arayüzü yoktur. Kayıt olan ilk kullanıcıya `admin`, sonraki
kullanıcılara `kullanici` rolü atanır; ikinci roldeki hesap CMS düzenleme
yetkisi kazanmaz ve örnekte admin'in rol atayacağı ekran bulunmaz.

## İçerik yaşam döngüsü

```text
Taslak -> İnceleme -> Yayınlandı -> Arşiv -> Silme/geri yükleme
```

İstenen üretim davranışında her geçiş denetim tablosuna kullanıcı, hedef,
önceki ve sonraki durum ile yazılmalıdır. Mevcut prototip CMS API işlemlerini
genel denetim kaydına alır; durum geçişleri için ayrı bir iş akışı/inceleme
onayı sunmaz. Yayınlanan içerik slug benzersizliği kontrol edilir; dile göre
ayrı benzersizlik kuralı henüz yoktur.

## SYLSIR entegrasyonu

SYLSIR ayrı bir modül olarak geliştirilmeli ve `encrypt`/`decrypt` çiftleri
byte seviyesinde bağlanmalıdır:

```python
runtime.register_ambar_crypto_hooks(
    encrypt=sylsir_encrypt,
    decrypt=sylsir_decrypt,
)
```

Anahtar dosyada, çevre değişkeninde veya bir gizli depoda tutulmalıdır.
Anahtarı tarayıcıya veya `.syl` şablonuna koymayın. Anahtar döndürme,
kısmi şifre çözme ve tüm dosyanın yeni anahtarla yeniden şifrelenmesi ayrıca
tasarlanmalıdır.

## SYLDAMGA çıktıları

Vitrinde iki ayrı damga üretilir:

- Kilim esintili tekrarlanabilir görsel desen. Bu modern bir tasarımdır; tarihsel
  haberleşme/şifreleme veya kriptografik güvenlik iddiası taşımaz.
- `/api/syldamga/qr` bir URL'yi standart QR içeriğine kodlar ve çıktıyı
  kilim/Göktürk esintili görsel çerçeveyle süsler; yerleşik QR okuyucu ortadaki
  kodu tarayabilir.
- PWA kamerası ayrı 64 bit dHash eşleştirme API'sini kullanır; OCR veya
  kriptografik doğrulama değildir ve ışık/açı değişiminde garanti vermez.
- Göktürk harfleri görsel transliterasyondur, tarihsel kesin yazım değildir.

Telefon, bağlantı hedefine ağ üzerinden erişebilmelidir. QR taraması sınırsız
tekrarlanabilir; açılacak sayfanın erişilebilirliği ve ömrü QR'dan bağımsızdır.

## Üretim öncesi ek güvenlik gereksinimleri

- HTTPS reverse proxy ve güvenli cookie ayarları (örnek sunucu TLS sağlamaz)
- Giriş/kayıt için hız sınırlama, e-posta doğrulama ve parola sıfırlama akışı
- Oturumları kalıcı ve çok süreçli ortama uygun yönetme; rol atama/yönetim UI'si
- Medya MIME, boyut, gerçek içerik ve uzantı doğrulaması; harici dosya depolama
- Kayıtların tenant/kullanıcı bazlı yalıtımı ve ayrıntılı yetkilendirme matrisi
- Loglarda parola, anahtar ve oturum değeri tutmama
- Düzenli `.ambar` yedekleri, geri yükleme ve felaket kurtarma testi

## Performans

Ölçülü başlangıç hedefleri; performans iddiası değildir:

- Küçük içerik setlerinde dosya tabanlı saklama
- Sık okuyulan yayımlanmış içerik için önbellek
- Büyük veri setleri için indeks veya ayrı SQLite/PostgreSQL değerlendirme
- Medya dosyaları için içerik adresli depolama
- Zamanlanmış yeniden oluşturma yerine değişiklikte belge üretme

## Yapay zekaya bağlam şablonu

```text
Projeyi SYL dilinde geliştirmeye başla.

Kullan:
- .syl sayfa ve iş mantığı
- .bezeme stilleri
- SYLAMBAR veri saklama
- SYLSIR için eklenti kancasını, ancak gerçek kriptografi kütüphanesini ayrıca plana dahil et
- SYLDAMGA için doğrulanabilir görsel imza arayüzü

Zorunluluklar:
- Mevcut v2.655 sınırlarını değiştirmeden ilerle
- Üyelik için oturum, CSRF, parola hash'i, rol ve denetim kaydı ekle
- Üretim TLS gerektirdiğini ve loopback demo ile production'ı ayırdığını belge
- Hazırlanan kod için odaklı test ekle
- Yalancı özellik, ölçülmemiş hız ve tasarım önerisi olarak açıkça işaretleme
```
