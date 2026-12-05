# SYL CMS ortak demo yayını

Bu kılavuz, SYL web motorunu ve CMS örneğini herkesin kayıt olup deneyebileceği
bir **geçici demo** olarak çalıştırır. GitHub deposu kaynak kodu, belgeleri ve
CI testlerini barındırır. GitHub Pages tek başına Python sunucusu çalıştıramaz;
canlı `/api/auth`, `/api/ambar` ve
`.ambar` yazımı için HTTPS sağlayan bir Python hostu gerekir. Docker zorunlu
değildir; bu rehberdeki Render ayarı Python servisini doğrudan çalıştırır.
Özel alan adı şart değildir; hostun verdiği alt alan adı kullanılabilir.

## Canlı demo davranışı

- Her ziyaretçi kayıt olup giriş yapabilir. Demo hesapları editör yetkisindedir;
  ortak içerikleri oluşturup düzenleyebilir. Silme ve yedek indirme admin'e
  ayrıdır; public demo modunda ziyaretçilere admin rolü verilmez.
- Kayıt sayısı, IP başına API istekleri ve istek boyutu sınırlıdır.
- Sunucu her **900 saniyede (15 dakika)** `.ambar` tablolarını ve oturumları
  temizler. Kayıtlar, hesaplar ve oturumlar kalıcı hizmet verisi değildir.
- SYLAMBAR dosyasının sıkıştırılmış içeriği diske yazılmadan önce SYLSIR
  AES-GCM ile şifrelenir. Anahtar yalnızca hostun gizli ortam değişkeninde
  tutulur; HTML/JavaScript'e eklenmez.
- HTTP CMS API'si oturum cookie'si ve CSRF token'ı ile korunur. Genel
  `SYL-ANAHTAR` başka API işlemlerinde kalır; CMS tarayıcısına verilmez.
- Tüm demo kullanıcıları ortak içerikleri görebilir. **Gerçek e-posta,
  parola tekrarları, kişisel/gizli bilgi veya önemli içerik kullanmayın.**
  Disk şifrelemesi başka demo kullanıcılarından içeriği gizlemez; uygulama
  veriyi işlerken bellekte açık görür.

## Hostta gereken gizli ayarlar

```text
SYL_PUBLIC_DEMO=1
SYL_COOKIE_SECURE=1
SYL_DEMO_RESET_SECONDS=900
SYL_API_KEY=<host secret olarak üretilmiş rastgele anahtar>
SYL_AMBAR_KEY=<32 byte anahtarın base64url kodlanmış biçimi>
SYL_AMBAR_DIR=/tmp/syl-demo
```

`SYL_API_KEY` ve `SYL_AMBAR_KEY` değerlerini GitHub dosyasına, README'ye,
issue'lara veya sohbet mesajlarına koymayın. Hostun secret/environment ayarına
ekleyin. AES anahtarı kaybolursa mevcut `.ambar` içeriği çözülemez; demo
verisinin 15 dakikada silinmesi bu anahtar için yedek/kurtarma vaadi değildir.
Public modda şifreleme anahtarı, güvenli cookie ve özel API anahtarı
sağlanmadıysa uygulama başlamaz.

Anahtarları kendi makinenizde üretmek için:

```sh
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
python3 -c "import secrets,base64; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())"
```

İlk değer `SYL_API_KEY`, ikinci değer `SYL_AMBAR_KEY` içindir. Terminal
çıktılarını paylaşmayın.

## Docker kullanmadan yayınlama (Render)

Depo kökündeki `render.yaml`, CMS'i Render'ın Python servisi olarak başlatır;
Docker imajı oluşturmaz. Render'da **New > Blueprint** ile bu depoyu seçin.
Render, `SYL_API_KEY` ve `SYL_AMBAR_KEY` için rastgele gizli değerler üretir.
İlk dağıtım tamamlanınca hostun verdiği HTTPS adresini açıp kayıt, giriş ve
ortak içerik ekleme akışını deneyin. `/__health` HTTP 200 dönmelidir.

Ücretsiz servis boşta kaldığında uykuya geçebilir; ilk istek yavaş yanıt
verebilir. `/tmp/syl-demo` geçici alandır: servis yeniden başlarsa demo
hesapları ve içerikleri silinir. Uygulama ayrıca verileri her 900 saniyede
sıfırlar. Bu, ortak test demosu içindir; gerçek kullanıcı verisi saklamayın.

## GitHub'da yayın akışı

1. Değişiklikleri GitHub deposuna gönderin. `CI` workflow'u paket oluşturur ve
   `unittest` HTTP entegrasyonları dahil testleri çalıştırır.
2. Render Blueprint ile `render.yaml` üzerinden Python servisini oluşturun;
   API ve şifreleme anahtarlarını hostun gizli ortam değişkenleri olarak tutun.
3. HTTPS ve hostun verdiği genel URL'den kayıt/giriş, içerik ekleme ve
   düzenlemeyi deneyin.
4. 15 dakika sonra hesapların ve içeriğin sıfırlandığını kontrol edin.
5. SYLAMBAR kayıtlarını test hostunda inceleyecekseniz ham dosyanın AES-GCM
   şifreli olduğunu, `SYL_AMBAR_KEY` ile açıldığını doğrulayın; anahtarı
   kullanıcılara dağıtmayın.

GitHub Actions testleri uygulamayı public hosta kendiliğinden dağıtmaz. Render
hesabında Blueprint kurup servisi ilk kez oluşturmak gerekir. Depo, local
development/test özelliğiyle de fork edilip çalıştırılabilir; yerel CMS'in
varsayılanı public demo değildir.
