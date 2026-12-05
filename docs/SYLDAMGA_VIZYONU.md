# SYLDAMGA: görsel kimlik ve yönlendirme modeli

## Amaç

SYLDAMGA, bir metni, görseli veya kilim/Göktürk esintili tasarımı kayıt kimliğiyle
birleştirmeyi hedefleyen deneysel bir prototiptir. Bu depoda iki farklı tarama
yolu vardır: standart QR içeren süslemeli PNG ve PWA içindeki görsel-hash
benzerlik araması. Bunları aynı teknoloji gibi değerlendirmeyin.

Göktürk/kilim görünümü yeni bir QR standardı değildir. QR PNG çıktısı standart
QR kodunu görsel çerçeveyle süsler; yerleşik telefon QR okuyucusu bunu okuyabilir.
64 bit dHash ile kamera eşleştirmesi ise yalnızca PWA/uygulama çalışırken
denenir. Telefonun yerleşik kamerası özel dHash görselini kendiliğinden açmaz.
Güncel uygulama matrisi için [PROJE_DURUMU.md](PROJE_DURUMU.md) dosyasına bakın.

## Sistem bileşenleri

| Bileşen | Görev |
| --- | --- |
| SYL | Dil sözdizimi, yorumlama, `.syl` sayfa işleme ve web isteği |
| SYLAMBAR | Sıkıştırılmış JSON kayıt, atomik yazım, CRUD ve yerel depolama |
| SYLSIR | AES-GCM Python adaptörü ve ayrı tarayıcı Web Crypto denemesi |
| SYLDAMGA | Süslemeli QR PNG ve dHash tabanlı kamera eşleştirme prototipi |
| CMS örneği | Kullanıcı, oturum, CSRF, içerik ve sınırlı görsel yönetimi |

## Planlanan kayıt modeli (tamamlanmış özellik değildir)

Bir kayıt aşağıdaki alanlara sahip olabilir:

- Kısa metin veya açıklama
- Kullanıcı belirlediği hedef URL
- Web sitesi ve sosyal hesap bağlantıları
- Telefon veya iletişim bilgisi
- Wi-Fi ağına ait kullanıcıya ait bilgiler
- Kilim, Göktürk veya özel Oran görsel tarzı
- Görsel parmak izi
- Kayıt kimliği ve oluşturulma zamanı

Depodaki örnek kayıt formu metni 4000 karakterle sınırlar; 5–500 kelimelik
ürün kuralı henüz uygulanmış bir doğrulama değildir.
Wi-Fi şifreleri, telefon, kimlik veya finansal bilgiler hassas veridir.
SYLSIR anahtarını PWA JavaScript içinde saklamayın.

## Depodaki görsel eşleştirme akışı

```text
Görsel yükle
  -> kareye sığdırılmış 320 x 320 önizleme
  -> yatay piksel farklarına dayalı 64-bit dHash
  -> SYLAMBAR kaydı
  -> /d/<damga-kodu> paylaşım adresi (sunucu yönlendirmesi)
  -> PWA kamera görüntüsünü örnekler
  -> Hamming uzaklığı; en iyi eşleşme uzaklığı <= 18 ise kabul
  -> Hedef HTTP(S) adresi
```

Eşik 18, 64 bit içindeki hatalara tolerans veren deneysel bir seçimdir; ölçülmüş
yanlış kabul/ret oranı değildir. Görsel parmak izi kriptografik kimlik, OCR
veya yüz tanıma değildir. Farklı kırpma, ölçek, açı ve ışıkta eşleşme garantisi
yoktur.

### Standart QR çıktısı

`/api/syldamga/qr?url=...` HTTP(S) URL'sini standart QR içeriğine kodlar.
`generate_syldamga_qr_png` bu QR'ı Göktürk/kilim esintili bir görsel çerçeve
içine koyar. Dekorasyon ayrı görsel kimliktir; QR'ın kendisi standart QR'dır.

## Paylaşım

Kullanıcı damga oluşturduktan sonra aynı işlev PWA üzerinden paylaşılabilir:

- Benzersiz `/d/<damga-kodu>` adresi,
- Oluşturulan görselin PNG indirilmesi,
- Mobil cihazın yerel paylaşım menüsü,
- İsteğe bağlı bağımsız uygulama veya PWA kısayolu.

GitHub Pages yalnızca statik dosya sunar. Tekrar görüntü kaydı yapmak veya
kişiler arası canlı eşleşme yapmak için SYLDAMBAR API'sine istek gönderebilen
bir backend, serverless fonksiyon veya kontrollü bir SYL sunucusu gerekir.

## Güvenlik ve izin

SYLDAMGA ürününde aşağıdaki kontroller zorunlu tutulmalıdır:

- HTTPS ve kamera izni
- Hedef URL doğrulaması
- HTTP dışı protokol ve JavaScript bağlantılarını reddetme
- Oturum, CSRF ve kullanıcı yetkilendirmesi
- Kayıt başına tarih/sonlandırma süreleri
- Kişisel veri maskesi ve silme talebi
- Eşleşme yüzdesi için güvenli eşik
- Çok kullanıcıda hız sınırı ve kötüye kullanım koruması
- Şifreli alanlarda kullanıcıya ait anahtar yönetimi

## Kullanıcıya açık açıklama

- Görüntüyü herkesin görebildiği sıradan bir paylaşım olarak ele alın.
- Hassas bilgileri görsele basmayın.
- Kamera erişimi yalnızca tarama sırasında kullanılır.
- Görsel parmak izi kimlik doğrulama yerine benzerlik araması için kullanılır.
- Yanlış eşleşme ihtimali vardır.

## Geliştirme aşaması

Bu çalışma ilk prototip aşamasındadır. Şu anda depo içinde:

- `/d/<id>` yönlendirme örneği,
- Görsel kaydetme API örneği,
- Benzerlik çözümleme API örneği,
- CMS görsel paneli,
- Ana sayfa kamera tarama kartı,
- SYLAMBAR tabanlı kayıt yapısı,
- Otomatik tarama zamanlayıcısı

bulunur.

Sonraki aşamalar:

- Gerçek görsel segmentasyonu ve daha güçlü öznitelik çıkarımı,
- OCR ile metin damgasını karşılaştırma,
- İki boyutlu kilim rengi ve dokusunu normalize eden işlem,
- Kullanıcı seçmeli PWA kurulum akışı,
- Statik JSON/PWA veya dinamik backend dağıtım seçenekleri,
- Mobil kamera testleri,
- Açık hata ve yanlış eşleşme ölçütleri,
- Sertifikalı sıfır-gizlilik veya uçtan uca şifreleme seçimi.
