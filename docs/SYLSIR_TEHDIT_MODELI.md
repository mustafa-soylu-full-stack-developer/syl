# SYLSIR — Tehdit Modeli ve Guvenlik Sinirlari

## Ne Korur

- SYLAMBAR `.ambar` dosyasindaki JSON verisini AES-256-GCM ile sifreler
- Auth etiketi ile veri degistirilmesini tespit eder
- Yerel diskte dinlenme halindeki (at-rest) veriyi korur

## Ne Korumaz

- Calisma zamaninda bellekteki (in-memory) veri
- SYL motoruna erisimi olan yetkili kullanicidan veri
- Cihaz ele gecirilmesi (fiziksel erisim, OS-level exploits)
- Parola kaybolursa veri kurtarma imkani **yoktur**
- Ag trafiğini (TLS ayrica gereklidir)
- Cok kullanicili veya rol bazli erisim

## Kriptografik Ozellikler

| Ozellik | Deger |
|---------|-------|
| Algoritma | AES-256-GCM |
| Nonce boyutu | 12 byte (96 bit), os.urandom ile uretilir |
| Auth tag | 128 bit (GCM varsayilani) |
| Anahtar boyutu | 16, 24 veya 32 byte |
| PBKDF2 (auth.py) | PBKDF2-HMAC-SHA256, 600,000 iterasyon |

## Guvenlik Iddialari Yapilmaz

- 'Kirilamaz' veya 'mutlak guvenlik' iddiasi yapilmaz
- Bagimsiz guvenlik incelemesi yoktur (2026 itibarilyla)
- KMS/HSM entegrasyonu yoktur
- Uretim anahtar yonetimi destegi yoktur

## Loglama Politikasi

- Anahtarlar, parolalar veya plaintext veri loglara yazilmaz
- SylsirError mesajlari kriptografik detay icermez
  ('authentication or key validation failed')

## Onerilen Kullanim

- Yerel gelistirme ve prototipleme
- Demo amacli disk sifrelemesi
- **Uretim sistemleri icin audited kutuphane onerilir:** `cryptography`, `PyNaCl`

## Karsilikli Test Vektorleri (Eksik — Yol Haritasi)

Web Crypto (JS) tarafi tarafindan uretilen sifrelenmis metni Python tarafinin
cozebilecegine dair test henuz eklenmemistir.
Bkz: `tests/test_syl_motor.py` → `SylsirTests`