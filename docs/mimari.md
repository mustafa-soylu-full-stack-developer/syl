# SYL v2.655 — Mimari, demo ve çalışma sınırları

Bu belge, v2.655 referans motorunun bugün yaptığı işleri ve Bozok2027
yol haritasında henüz yapılmamış işleri birbirinden ayırır. Şemalar GitHub'da
Mermaid desteğiyle görüntülenir. Güncel özellik matrisi, testler ve demo
sınırları için [PROJE_DURUMU.md](PROJE_DURUMU.md) ana başvuru belgesidir.

## 1. Demoyu çalıştırma ve görme

Depo kök dizininde Python 3.10+ ile:

```sh
python3 syl_motor.py ornek_site/anasayfa.syl
```

Motor yerel web sunucusunu başlatır ve varsayılan tarayıcıyı açmayı dener.
Tarayıcı açılmazsa `http://127.0.0.1:8080` adresini açın. Sunucu çalışırken
terminal penceresini kapatmayın; `Ctrl+C` ile durdurun.

Windows'ta `python3` yerine `py` kullanabilirsiniz:

```powershell
py syl_motor.py ornek_site/anasayfa.syl
```

| Deneme | Komut / adım | Beklenen sonuç |
| --- | --- | --- |
| Terminal programı | `python3 syl_motor.py ornekler/merhaba.syl` | Değişken, döngü ve koşul çıktısı |
| Web vitrini | `python3 syl_motor.py ornek_site/anasayfa.syl` | Tarayıcıda TR/EN tanıtım sitesi |
| Canlı kod | Sitede kodu değiştirip **Çalıştır** düğmesine basın | Sağ panelde SYL çıktısı veya hata |
| Stil dönüşümü | `python3 syl_motor.py stil.bezeme` | Standart CSS çıktısı |
| Sürümü görme | `python3 syl_motor.py --version` | `SYL motor 2.655` |

Varsayılan port doluysa `--port 9000` ekleyin. Tarayıcıyı otomatik açmamak
için `--no-browser` kullanın. Sunucu varsayılan olarak `127.0.0.1` üzerinde
dinler.

## 2. Komut satırından çalışma akışı

```mermaid
flowchart TD
    A["python3 syl_motor.py dosya"] --> B{"Dosya türü"}
    B -->|HTML içeren .syl| C["Yerel web sunucusunu başlat"]
    C --> D["Dosyayı / rotasına bağla"]
    D --> E["Tarayıcıyı aç"]
    B -->|SYL betiği| F["SYL Parser"]
    F --> G["Kontrollü Statement ağacı"]
    G --> H["Runtime: ifadeler ve komutlar"]
    H --> I["Terminal çıktısı"]
    H --> J["SAYFA / SUNUCU_BASLAT ile web"]
    B -->|.bezeme| K["Türkçe özellik adlarını CSS'e çevir"]
    K --> L["CSS'i terminale yaz"]
```

SYL ifadeleri Python'ın AST ayrıştırıcısıyla okunur; motor Python `eval`
kullanmaz. İzin verilen düğüm, operatör ve yerleşik işlevleri yorumlayarak
çalıştırır. Bu nedenle SYL, Python'un tüm sözdizimini veya modüllerini
desteklediğini iddia etmez. SYL'nin kendi komut yapısı `BASLA/BITIR` (veya
`BEGIN/END`) blokları, `<-` atama işareti ve noktalı virgülle biten basit
komutlardan oluşur; girinti sözdiziminin parçası değildir.

## 3. Web isteği ve stil akışı

```mermaid
flowchart LR
    Browser["Tarayıcı"] -->|GET /| Server["ThreadingHTTPServer"]
    Server --> Guard["Rota / dosya kökü kontrolü"]
    Guard --> Template[".syl şablonu"]
    Template --> Interpolate["{{ ifade }} değerlendirme ve HTML escape"]
    Interpolate --> HTML["HTML yanıtı"]
    Browser -->|GET .bezeme| Server
    Server --> Translate["Türkçe stil özelliği eşlemesi"]
    Translate --> CSS["CSS yanıtı"]
    Browser -->|POST /__run| Server
    Server --> Limit["İstek, adım, döngü ve çıktı sınırları"]
    Limit --> Parse["SYL parser ve güvenli ifade yorumlayıcı"]
    Parse --> JSON["JSON çıktı / hata"]
```

Şablondaki `{{ degisken }}` değerleri HTML-escape işleminden geçer. `.bezeme`
dosyaları istendiğinde Türkçe özellik adları CSS karşılıklarına çevrilir;
standart CSS özellikleri ve seçicileri olduğu gibi kullanılabilir. Dönüştürücü
tam bir CSS ayrıştırıcısı değildir; alias eşlemesi ve kompakt çıktı sağlar.

## 4. Dil örneği

```syl
TANIMLA toplam <- 0;
DONGU sayi ICIN range(1, 4) BASLA
    EGER sayi > 1 BASLA
        toplam <- toplam + sayi;
    BITIR
    DEGILSE BASLA
        toplam <- toplam + 10;
    BITIR
BITIR

FONKSIYON ikiyle_carp(deger) BASLA
    GERI_DON deger * 2;
BITIR

YAZDIR(ikiyle_carp(toplam));
```

Blokların girintisi görsel amaçlıdır; `BITIR` / `END` blok sınırını belirler.
Atama, döngü, koşul, fonksiyon ve çıktı hem Türkçe hem İngilizce anahtar
kelimelerle kullanılabilir. İşlev kapsamı fonksiyona yerel bir ortam kopyasıdır;
kapsam kuralları büyük bir dilin tüm özelliklerini sunmaz.

## 5. Bozok2027 ekosistemi ve kanca örneği

```mermaid
flowchart LR
    Core["SYL v2.655 çekirdeği"] --> Ambar["SYLAMBAR JSON deposu"]
    Core --> Http["Yerel HTTP sunucusu"]
    Http --> Cms["CMS prototipi"]
    Http --> Damga["SYLDAMGA kayıt / QR / hash eşleşmesi"]
    Core --> Hooks["Python modül kancaları"]
    Hooks --> Sir["SYLSIR AES-GCM adaptörü"]
```

`ornekler/ekosistem_kancalari.syl`, SYL içinden modül kancası adını kaydetme
mekanizmasını gösterir. Gerçek Python callback'leri uygulamayı başlatan
güvenilir Python kodundan bağlanır:

```python
from syl_motor import Runtime

runtime = Runtime()
runtime.register_module_hook("SYLSIR", lambda value: f"Demo hook: {value}")
print(runtime.call_module_hook("SYLSIR", "merhaba"))
```

Bu callback yalnızca API bağlantısını örnekler; kriptografi yapmaz. Gerçek
AES-GCM yardımcıları `src/syl/sylsir.py` içinde, QR ve görsel eşleştirme
uçları `src/syl/engine.py` ile `src/syl/syldamga.py` içindedir. Bunlar
deneysel entegrasyonlardır; üretim anahtar yönetimi veya güvenli görsel
kimlik doğrulaması oldukları anlamına gelmez. Python callback'leri motor
süreci içinde çalışır; güvenilmeyen eklentileri yüklemeyin.

## 6. Bilinen sınırlar ve güvenli kullanım

- Python 3.10+ gerekir. Motor standart kütüphaneyle çalışır; tek başına
  çalıştırılabilir dosya veya Python gerektirmeyen kurulum üretmez.
- Motor bir referans yorumlayıcıdır; optimize eden native derleyici,
  bytecode VM, paket yöneticisi veya üretim uygulama sunucusu değildir.
- SYL dili genel amaçlı dosya sistemi/kabuk API'si sunmaz. Python motorunda
  ayrıca yerel web sunucusu, SYLAMBAR ve örnek CMS API'leri vardır; bunlar
  dilin her programına sınırsız işletim sistemi erişimi vermez.
- Vitrindeki `POST /__run` demo içindir. İstek boyutu, yorumlama adımı, döngü
  ve çıktı sınırları bulunsa da sunucu kimlik doğrulama, çok kiracılı yalıtım,
  TLS veya üretim saldırılarına karşı sertleştirme sağlamaz. Dış ağa açmayın.
- `--host` ile başka bir arayüze bağlamak mümkündür; bu, sunucuyu üretime
  hazır veya güvenli hale getirmez.
- `.bezeme` dönüştürücüsü kapsamlı CSS standardı doğrulaması yapmaz.
- SYLSIR AES-GCM adaptörü ve SYLDAMGA QR/görsel-hash prototipi bu depoda
  mevcuttur. Kamera eşleşmesi kriptografik doğrulama değildir; SYLSIR
  anahtar yönetimi ve uygulama genelinde şifreli saklama da sağlamaz.
- PHP, ASP veya Python'a göre hız iddiası için aynı iş yükünde tekrarlanabilir
  benchmark gerekir. Bu depo böyle bir benchmark sunmaz.

Geliştirme kontrolleri:

```sh
python3 -m unittest discover -s tests -v
python3 -m py_compile src/syl/engine.py syl_motor.py
```

## 7. Kaynak klasör yapısı

```text
src/syl/
  engine.py       yorumlayıcı, web sunucusu ve .bezeme çeviricisi
  __init__.py     Python API dışa aktarımları
  __main__.py     python -m syl giriş noktası
syl_motor.py      eski komut biçimi için uyumluluk başlatıcısı
ornekler/         çalıştırılabilir SYL örnekleri
ornek_site/       tarayıcı demosu ve .bezeme teması
docs/             mimari ve sürüm geçmişi
tests/            odaklı standart kütüphane testleri
```

Motoru paket giriş noktasından çalıştırmak için depo kökünde:

```sh
PYTHONPATH=src python3 -m syl ornekler/merhaba.syl
```
