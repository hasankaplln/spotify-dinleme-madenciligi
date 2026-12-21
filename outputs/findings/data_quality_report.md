# Veri Kalite Kontrol Raporu

**Oluşturma Zamanı (UTC):** `2026-12-19T17:54:32Z`  
**Genel Veri Kalite Skoru:** **96.2 / 100** (`PASS: 7`, `WARN: 1`, `FAIL: 0`)

## 1. Veri Seti Genel Özeti

- **Toplam Dinleme Kaydı:** 39,367 satır
- **Kullanıcı Sayısı:** 100 kişi (`user_01` – `user_100`)
- **Tekil Sanatçı / Şarkı:** 10,768 sanatçı / 25,635 şarkı
- **Toplam Dinleme Oturumu:** 4,538 oturum
- **Tarih Aralığı:** `2005-07-08` → `2026-12-19`

## 2. Kalite Kontrol Test Sonuçları

| Kod | Kontrol Adı | Durum | Ölçülen Değer | Açıklama |
| :--- | :--- | :---: | :--- | :--- |
| `QC-01` | Şema ve Zorunlu Sütun Bütünlüğü | **PASS** | 9/9 sütun mevcut | Tüm zorunlu sütunlar eksiksiz. |
| `QC-02` | Eksik Değer (Null / Boş Metin) Kontrolü | **PASS** | 0 eksik hücre (%0.000) | Temel sütunlarda hiç eksik veya boş metin kaydı yok. |
| `QC-03` | Mükerrer Kayıt (Duplicate) Kontrolü | **PASS** | 0 mükerrer satır | Kullanıcı + zaman + sanatçı + şarkı kombinasyonunda tekrar yok. |
| `QC-04` | Zaman Damgası ve Kronolojik Sıra Kontrolü | **PASS** | 2005-07-08 → 2026-12-19 | Gelecek tarihli kayıt: 0. Kullanıcı içi kronolojik sıralama: Doğru |
| `QC-05` | Dinleme Süresi ve Aykırı Değer (Outlier) Kontrolü | **PASS** | IQR üst sınırı: 8.73 dk (1302 kayıt üstünde) | <1 sn hatalı kayıt: 0, >60 dk anomali: 0. Medyan parça süresi: 3.99 dk. |
| `QC-06` | Kullanıcı Kapsama ve Asgari Veri Büyüklüğü (≥5.000 Satır) | **PASS** | 100 kullanıcı, 39,367 satır | Kişi başı kayıt — En az: 154, Medyan: 400, En çok: 400. |
| `QC-07` | Müzik Türü (Last.fm Etiket) Zenginleştirme Kapsamı | **WARN** | %10.5 etiketli (48 benzersiz tür) | Last.fm artist.getTopTags API önbelleği üzerinden tür eşleştirmesi değerlendirildi. |
| `QC-08` | Dinleme Oturumu (Session) Bütünlüğü | **PASS** | 4,538 oturum (ort. 8.7 şarkı/oturum) | Negatif boşluk süresi: 0, boş oturum: 0. Medyan oturum süresi: 20.2 dk. |

## 3. Sütun Profil Özeti

| Sütun | Veri Tipi | Eksik Sayısı | Eksik (%) | Tekil Değer |
| :--- | :--- | ---: | ---: | ---: |
| `user_id` | `str` | 0 | %0.0 | 100 |
| `user_hash` | `str` | 0 | %0.0 | 100 |
| `played_at` | `datetime64[us, UTC]` | 0 | %0.0 | 39,128 |
| `artist_name` | `str` | 0 | %0.0 | 10,768 |
| `track_name` | `str` | 0 | %0.0 | 25,635 |
| `album_name` | `str` | 0 | %0.0 | 13,063 |
| `primary_genre` | `str` | 0 | %0.0 | 51 |
| `loved` | `int64` | 0 | %0.0 | 2 |
| `source` | `str` | 0 | %0.0 | 2 |
| `ms_played` | `int64` | 0 | %0.0 | 11,953 |
| `gap_minutes` | `float64` | 0 | %0.0 | 5,726 |
| `is_new_session` | `bool` | 0 | %0.0 | 2 |
| `session_id` | `int64` | 0 | %0.0 | 4,538 |
| `minutes_played` | `float64` | 0 | %0.0 | 5,814 |
| `is_skipped` | `bool` | 0 | %0.0 | 2 |
| `hour` | `int32` | 0 | %0.0 | 24 |
| `day_of_week` | `str` | 0 | %0.0 | 7 |
| `is_weekend` | `bool` | 0 | %0.0 | 2 |
| `day_period` | `str` | 0 | %0.0 | 4 |