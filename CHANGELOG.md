# SYL sürüm ve geliştirme kaydı

Bu dosya doğrulanabilir kaynak geçmişini, proje sahibinin tarih beyanlarını ve
gelecek planlarını birbirinden ayrı tutar. Kayıt veya arşiv olmadan geçmişe
dönük sürüm numarası ya da değişiklik uydurulmaz.

## Doğrulanmış kayıt

| Tarih / dönem | Kayıt | Durum |
| --- | --- | --- |
| 2001 başlangıç beyanı | Proje sahibinin belirttiği başlangıç yılı | Bu depodaki commit, tag veya arşivle doğrulanmadı |
| 2001–2025 | Bu depoda tarihli sürüm paketi, commit veya release tag yok | Sürümler ve yıl başına değişiklik sayıları doğrulanmış değil |
| 2026-11-25 | Git başlangıç commit'i `fc5f8d2` (`Initial commit`) | Depoda doğrulanabilen ilk kayıt; release tag'i değil |
| 2026-11-25 | SYL `2.655` çalışma sürümü | Bu çalışma alanındaki sürüm etiketi; yayımlanmış release/tag olduğu iddia edilmez |

Depoda yalnızca bir başlangıç commit'i ve hiç Git tag'i bulunmuyor. Bu bilgi,
2001'den önceki çevrimdışı veya özel çalışmanın olmadığı anlamına gelmez;
yalnızca mevcut kaynaklarla doğrulanamadığı anlamına gelir. Eski sürüm arşivleri,
tarihli yedekler veya release notları sağlanırsa her kayıt kaynağıyla birlikte
eklenebilir.

## 2.655 çalışma alanı değişiklikleri

- Public CMS demo modu, `.ambar` için SYLSIR AES-GCM disk şifrelemesi,
  CSRF'li oturum API'si ve 15 dakikalık demo sıfırlaması eklendi.
- Docker yayını, CI testi ve kısa kurulum/güvenlik rehberi eklendi.

## 2.654 çalışma alanı değişiklikleri

- Çekirdek, `src/syl/` Python paketine taşındı; `syl_motor.py` önceki komut
  biçimini koruyan uyumluluk başlatıcısı olarak kaldı.
- CMS örneğine PBKDF2 parola doğrulama, HttpOnly oturum ve CSRF koruması
  eklendi.
- CMS örneğinde içerik düzenleme, taslak/inceleme/yayın/arşiv yaşam döngüsü,
  kategori ve etiket alanları, sınırlı medya yükleme, denetim kaydı, rol
  yetkilendirmesi, parola değiştirme, yedekleme ve statik sayfa dışa aktarımı
  çalışma alanına eklenmiştir.
- SYLSIR AES-GCM şifreleme/çözme modülü ve SYLDAMGA PNG karekod üretimi
  bağımlılık tabanlı modüller olarak eklendi.
- SYLDAMGA için görsel kayıt/çözümleme API'si, PWA kamera akışı, CMS ve ana
  sayfa tarama kartı, SYLAMBAR kayıt modeli ve hedef yönlendirme prototipi
  çalışma alanına eklenmiştir.
- SYLDAMGA vitrini kilim esintili görsel damga ile Göktürk harfleri eşlikli,
  standart telefon QR okuyucularıyla taranabilir HTTP(S) bağlantı damgasını
  ayrı araçlar olarak sunar.
- SYL blokları `BASLA/BITIR` veya `BEGIN/END`, atama `<-`, ve basit
  komutlarda `;` biçimine geçti.
- Türkçe ve İngilizce komut sözcükleri, web örneği ve canlı kod alanı yeni
  sözdizimine uyarlandı.
- Mevcut uygulama sınırları, örnekleri ve kanca arayüzleri belgelendi.

## Yol haritası — henüz yayımlanmamış

Bu maddeler sürüm veya teslim tarihi vaadi değildir:

- Gerçek eski kaynaklar ve tarihler sağlandığında 2001–2025 kayıtlarını
  kanıtlarıyla arşivlemek.
- SYL sözdizimi için sürümlü gramer belgesi ve hata konumu testlerini
  genişletmek.
- `.bezeme` dönüşümü, standart kütüphane ve paketleme seçeneklerini ayrı ayrı
  tanımlayıp test etmek.
- SYLSIR ile SYLDAMGA'yı ayrı depolarda geliştirip, güvenli bir eklenti
  sözleşmesi kararlaştırıldıktan sonra bağlamak.
- Performans iddiası gerekirse tekrarlanabilir benchmark yayımlamak.
