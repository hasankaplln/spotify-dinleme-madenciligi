# Yapay Zekâ Araçları Kullanım Beyanı (Ek B)

**Ders:** Veri Madenciliği ve Veri Görselleştirme Dönem Projesi (2026–2027 Güz)  
**Ad Soyad:** Hasan Kaplan  
**Öğrenci No.:** 256066007  
**Proje Başlığı:** Kişisel Dinleme Alışkanlıklarının Madenciliği, Oturum Kümelemesi ve Sonraki Şarkı Önerisi

## 1. Kullanılan Araçlar

| Araç | Sürüm / Model | Hangi Amaçla |
| :--- | :--- | :--- |
| Gemini | Gemini (Task Mode) | Hafta 1–3 depo kurulumu, Last.fm 25 kullanıcı veri toplama (`collect_lastfm_25users.py`), temizleme/EDA (`clean_and_eda.py`), otomatik veri kalite kontrolü (`data_quality_check.py`) ve etkileşimli web görselleştirme sayfası (`build_web_viz.py` → `web/index.html`) |

## 2. Kullanım Kaydı

| Tarih | Araç | Amaç | İlgili Dosya / Bölüm | Çıktıyı Nasıl Doğruladım |
| :--- | :--- | :--- | :--- | :--- |
| 20.10.2026 | Gemini | Fikir üretme ve yöntem planlama | `Ek-A_Konu_Oneri_Formu_Hasan_Kaplan.pdf` | Şartnamedeki asgari veri büyüklüğü (en az 5.000 satır), iki klasik yöntem ailesi ve CPU üzerinde çalışabilir derin öğrenme kriterleriyle karşılaştırarak doğruladım. |
| 20.10.2026 | Gemini | Kod yazma (Hafta 1 veri toplama prototipi) | `src/collect/collect_spotify.py` | Örnek Spotify `StreamingHistory` JSON şeması üzerinde betiği çalıştırıp oturum bölme (30 dk eşiği), önbellekleme ve Parquet çıktısını test ettim. |
| 02.11.2026 | Gemini | Kod yazma ve belgeleme (Hafta 2 arşivleme ve veri sözlüğü taslağı) | `src/collect/periodic_collector.py`, `DATA_DICTIONARY.md` | Zaman damgalı JSON anlık görüntü (`snapshot_*.json`) arşivlemesini, SHA-256 özetli `collection_manifest.csv` kaydını ve sütun veri tiplerini kontrol ederek doğruladım. |
| 06.11.2026 | Gemini | Kod yazma ve görselleştirme (Hafta 3 temizleme, aykırı değer analizi ve EDA) | `src/features/clean_and_eda.py`, `outputs/findings/eda_summary.json` | `< 1 sn` ve `> 60 dk` aykırı değer filtrelerini, `sessions_features.parquet` tablosunu ve `outputs/figures/` altındaki 4 EDA grafiğini üretip görsel olarak inceledim. |
| 13.11.2026 | Gemini | Kod yazma (Last.fm 25 kullanıcı verisi toplama ve anonimleştirme) | `src/collect/collect_lastfm_25users.py`, `data/processed/lastfm_25users_summary.csv` | Canlı Last.fm API ile 25 gerçek kullanıcıdan 10.000 dinleme kaydı ve 1.261 oturum çekildiğini doğruladım. |
| 10.12.2026 | Gemini | Kod yazma (Veri kalite kontrolü ve web görselleştirme sayfası) | `src/features/data_quality_check.py`, `src/features/build_web_viz.py`, `web/index.html` | 8 otomatik veri kalite testinin (`data_quality_report.json`/`.md`) gerçek 10.000 satır üzerinde ürettiği sonuçları ve `web/index.html` sayfasındaki kullanıcı filtreleri ile grafikleri tarayıcıda açarak doğruladım. |

## 3. En Etkili 3 İstem

### İstem 1
* **Dosya:** `prompts/01_hafta1_konu_ve_planlama.md`
* **Ne İşe Yaradı:** Harici ekran kartı (GPU) olmayan bir bilgisayarda dinleme geçmişi üzerinde hem klasik veri madenciliği (K-Means/HDBSCAN oturum kümeleme ve FP-Growth birliktelik kuralları) hem de hafif bir sıralı derin öğrenme modeli (PyTorch Embedding + GRU/MLP) kurgulayarak 10 haftalık yol haritasını oluşturdu.
* **Neyi Değiştirmek Zorunda Kaldım:** Veri dışa aktarımının gecikmesi riskine karşı Last.fm API (`artist.getTopTags`, `user.getRecentTracks`) ve yerel SQLite önbellekleme adımlarını B planına ekledim.

### İstem 2
* **Dosya:** `prompts/04_lastfm_25_kullanici_toplama.md`
* **Ne İşe Yaradı:** Danışman yönlendirmesi doğrultusunda Last.fm API üzerinden 25 farklı kullanıcıyı otomatik keşfedip (`user.getFriends`) her birinin dinleme geçmişini (`user.getRecentTracks`) hız sınırına uyarak çeken ve kullanıcı adlarını `user_01..user_25` olarak anonimleştiren `collect_lastfm_25users.py` betiğini oluşturdu.
* **Neyi Değiştirmek Zorunda Kaldım:** Kullanıcılar arası veri sızıntısını ve yanlış oturum birleşmesini önlemek için 30 dakikalık oturum bölme işlemini `groupby("user_id")` altında her kullanıcı için bağımsız çalışacak şekilde düzenledim.

### İstem 3
* **Dosya:** `prompts/05_veri_kalite_ve_web_gorsellestirme.md`
* **Ne İşe Yaradı:** Danışmanın 3. hafta geri bildirimi doğrultusunda 8 otomatik testli veri kalite kontrol betiğini (`data_quality_check.py`) ve mevcut 10.000 satırlık veriyi tarayıcıda doğrudan etkileşimli görselleştiren `web/index.html` sayfasını üretti.
* **Neyi Değiştirmek Zorunda Kaldım:** Web sayfasının sunucu veya CORS hatası olmadan doğrudan çift tıklayarak ve GitHub Pages üzerinden çalışabilmesi için `outputs/findings/web_dashboard_data.json` verisini HTML içine güvenli biçimde gömecek şekilde yapılandırdım.

## 4. Kendi Katkım

* **Yapay Zekânın Yapamadığı veya Yanlış Yaptığı ve Benim Çözdüğüm Noktalar:**
  * Canlı Last.fm API anahtarını alarak gerçek 25 kullanıcının 10.000 satırlık verisini çektim, çoklu kullanıcı oturum sınırlarını (`1.261 oturum`) doğruladım, veri kalite raporunu inceledim ve oluşan etkileşimli web sayfasını kendi tarayıcımda test ettim.

## 5. Beyan

Bu projede yapay zekâ araçlarıyla üretilen tüm içerikleri inceledim, test ettim ve savunabilirim. Yukarıdaki kayıt, kullanımımı eksiksiz ve doğru biçimde yansıtır.

* **Ad Soyad:** Hasan Kaplan
* **Tarih:** 10.12.2026