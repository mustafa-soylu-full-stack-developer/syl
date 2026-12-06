# Yapay Zekaya Verilecek SYL CMS Promptları

## Ana istek

```text
SYL v2.655 kaynak deposunda çalışan, güvenli ve modüler bir CMS oluştur.

Önce docs/PROJE_DURUMU.md, docs/KURULUM.md, docs/CMS_REHBERI.md,
docs/KALITE_VE_TESTLER.md, docs/mimari.md ve README.md dosyalarını oku.
Mevcut motor API'lerini destekle: .syl şablonları, .bezeme stilleri,
SYLAMBAR, /api/ambar ve POST /__run sınırları.

Gereken modüller:
1. İçerik: taslak/yayınla/arşivle, kategori ve etiket
2. Sayfa: başlık, slug, gövde, dil, yayın tarihi
3. Medya: güvenli yükleme, rastgele dosya adı, MIME ve boyut kontrolü
4. Üyelik: kayıt/giriş değil, önce yönetici oturumu ve iki kullanıcılı rol
5. Rol: admin ve editor
6. Oturum: güvenli cookie, süre, yenileme ve oturum iptali
7. SYLSIR: mevcut AES-GCM adaptörü ve SYLAMBAR kancalarını denetle; anahtar
   yönetimi ve dosya göçü olmadan veriyi şifreli diye tanıtma
8. SYLDAMGA: standart QR ve dHash kamera prototipini ayır; görsel hash'i imza
   veya kimlik doğrulama olarak sunma
9. Yedekleme: .ambar indirme ve geri yükleme, yetkilendirme ile
10. Denetim: kullanıcı, işlem, hedef ve zaman kaydı

Kurallar:
- README'de belirtilen API sınırlarını aşma
- Yeni üçüncü parti paketi gerekçesiz ekleme; mevcut requirements.txt ve kaynak
  davranışını önce kontrol et
- API anahtarını HTML veya JavaScript'e üretim sırrı olarak koyma
- Bütün girdileri doğrula ve HTML escape uygula
- CSRF koruması ve hız limiti ekle
- Mevcut prototip ile gelecekteki hedefi birbirine karıştırma; uygulanmamış
  özelliği tamamlanmış olarak gösterme
- Ölçülmemiş hız veya güvenlik iddiası ekleme
- Python ve SYL arası sorumluluk sınırını belgeleriyle eşleştir
- Odaklı birim testleri ve manuel test adımları ekle
- Önce docs/KALITE_VE_TESTLER.md içindeki test matrisini uygula
```

## Öğrenme ve inceleme istemi

```text
SYL motorunu, örnek CMS'i ve mimariyi incele.
Önce gerçek dosyaları listele, eksik özelliği tahmin etme.
Güvenlik, sınır, veri modeli ve test açısından eksikleri tablo olarak yaz.
```

## Hatayı düzeltme istemi

```text
Bu hata raporunu çöz:
- hata çıktısı:
- beklenen davranış:
- tekrar üretim adımları:
- ortam:

Kök nedeni bul, yalnızca ilgili dosyaları değiştir ve
python3 -m unittest discover -s tests -v komutuyla doğrula.
```
