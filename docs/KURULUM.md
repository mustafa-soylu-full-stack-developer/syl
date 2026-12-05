# SYL CMS - Kurulum Rehberi

Bu rehber SYL motoru ve örnek CMS'i farklı ortamlarda çalıştırır. SYL çekirdeği
ve CMS örneği Python 3.10+ standart kütüphanesiyle çalışır. SYLSIR AES-GCM
adaptörü ve SYLDAMGA QR PNG üretimi için `requirements.txt` paketleri gerekir.

## 1. Gereksinimler

- Python 3.10 veya üzeri
- Modern bir tarayıcı
- Linux/macOS için `bash`
- Windows için PowerShell
- Opsiyonel SYLSIR/QR özellikleri için `python3 -m pip install -r requirements.txt`

Kurulumu internetin önüne geçirmeden önce terminal, API anahtarı ve
veri dosyası için ayrı güvenlik değerlendirmesi yapın.

## 2. Otomatik kurulum

### Linux ve macOS

```sh
cd ornek_cms
chmod +x kurulum.sh
./kurulum.sh
```

Betik Python sürümünü kontrol eder, `.venv` sanal ortamı oluşturur ve CMS'i
varsayılan olarak `http://127.0.0.1:8090` adresinde başlatır.

### Windows PowerShell

```powershell
cd ornek_cms
Set-ExecutionPolicy -Scope Process Bypass
.\kurulum.ps1
```

Komutun tam yolları için betikleri dışarıdan çağırabilirsiniz:

```powershell
.\ornek_cms\kurulum.ps1
```

## 3. Otomatik kurulum olmadan

```sh
python3 syl_motor.py ornek_cms/anasayfa.syl --host 127.0.0.1 --port 8090
```

Windows:

```powershell
py syl_motor.py ornek_cms/anasayfa.syl --host 127.0.0.1 --port 8090
```

Tarayıcı otomatik açılmassa `http://127.0.0.1:8090` adresini açın.
Durdurmak için terminalde `Ctrl+C` kullanın.

## 4. İlk CMS çalıştırması

1. Yerel kullanımda CMS'i açıp ilk kullanıcıyı kaydedin. İlk hesap `admin`,
   sonraki hesaplar `kullanici` rolü alır. Public demo modu ve ortak editör
   hesapları için [demo yayın rehberine](DEMO_YAYINI.md) bakın.
2. İlk hesapla giriş yapın; başlık, URL gövdesi, metin, kategori/etiket ve
   isteğe bağlı küçük görsel girerek içerik oluşturun.
3. Durumu taslak, inceleme, yayında veya arşiv olarak seçin.
4. İçerik SYLAMBAR API'siyle `syl_data.ambar` dosyasına yazılır.
5. Sayfa yenilendiğinde içerikler tekrar okunur.

Örnek `.ambar` dosyası `ornek_cms/syl_data.ambar` altında oluşur. Bu örnek
üretim içeriği değildir. Oturumlar sunucu belleğinde tutulur ve sunucu yeniden
başlayınca kullanıcı yeniden giriş yapmalıdır. CMS'te rol atama ekranı yoktur;
ikinci ve sonraki kayıtlı hesaplar içerik yazma yetkisi almaz.

## 5. Üretim öncesi manuel kurulum

1. Ayrı bir çalışma kullanıcısı oluşturun.
2. Projeyi kullanıcıya yazma hakkı verecek şekilde kopyalayın.
3. `SYL_API_KEY` için güçlü, rastgele bir anahtar oluşturun.
4. Sunucuyu loopback adresinde başlatın.
5. Uygulamayı Nginx veya Caddy gibi HTTPS reverse proxy arkasına alın.
6. Reverse proxy'de dosya boyutu, istek limiti ve TLS ayarlarını uygulayın.
7. `.ambar` dosyasına yalnızca uygulama kullanıcısının yazabilmesini sağlayın.
8. Düzenli `.ambar` yedeği alın; dosyayı ziplerseniz şifreleme ekleyin.

```sh
SYL_API_KEY='uzun-rastgele-anahtar' \
python3 syl_motor.py ornek_cms/anasayfa.syl \
  --host 127.0.0.1 --port 8090 --no-browser
```

## 6. Güncelleme ve kaldırma

Güncellemeden önce `ornek_cms/syl_data.ambar` dosyasını yedekleyin. Yeni sürümü ayırın
ve `.ambar` dosyasını aynı dizinde bırakın. Linux sanal ortamını kaldırmak
için yalnızca bilinçli olarak `.venv` dizinini silin.

## 7. Bilinen sınırlar

- Örnek CMS PBKDF2 parola doğrulama, HttpOnly oturum ve CSRF koruması sağlar.
- SYLSIR Python adaptörü AES-GCM kullanır; anahtar yönetimi, kurtarma ve CMS
  alanlarını otomatik şifreleme bu kurulumun parçası değildir.
- SYLDAMGA'nın süslemeli PNG çıktısı standart QR kodu içerir. Kamera tabanlı
  dHash eşleştirmesi ayrı ve deneysel bir prototiptir.
- Örnek sunucuda kullanıcı oturumu/rol/CSRF kontrolleri ile SYLAMBAR API
  anahtarı birlikte bulunur; bu, kapsamlı üretim kimlik sistemi değildir.
- Canlı örnek, üretim uygulama sunucusu olarak hizmet vermemelidir.
