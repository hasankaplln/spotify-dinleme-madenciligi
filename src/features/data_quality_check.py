#!/usr/bin/env python3
"""Veri Kalite Kontrolü Betiği (src/features/data_quality_check.py)

Proje: Kişisel Dinleme Alışkanlıklarının Madenciliği, Oturum Kümelemesi ve
Sonraki Şarkı Önerisi
Öğrenci: Hasan Kaplan (256066007)

Danışman Görevi (3. Hafta Geri Bildirimi):
- "Veri kalite kontrolü yapılacak."

Bu betik, `data/processed/listening_history.parquet` ve
`data/processed/sessions_features.parquet`
dosyaları üzerinde 8 kapsamlı veri kalite testi uygular:
1. Şema ve zorunlu sütun bütünlüğü
2. Eksik değer (null / boş metin) oranı kontrolü
3. Mükerrer kayıt (duplicate) kontrolü
4. Zaman damgası bütünlüğü (kronolojik sıra, gelecek tarih, tarih aralığı)
5. Süre ve aykırı değer kontrolü (`ms_played` alt/üst sınırları ve IQR)
6. Kullanıcı kapsama ve denge kontrolü (25 kullanıcının tamamı, kişi başı kayıt
sayısı)
7. Müzik türü (`primary_genre`) zenginleştirme kapsama oranı
8. Oturum (session) bütünlüğü (boş oturum, negatif boşluk süresi kontrolü)

Çıktılar:
- `outputs/findings/data_quality_report.json` (Makine tarafından okunabilir
rapor)
- `outputs/findings/data_quality_report.md`   (Danışmana sunulacak okunabilir
rapor)
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


def run_quality_checks(
    df: pd.DataFrame, sessions: pd.DataFrame
) -> dict[str, Any]:
  """Dinleme geçmişi ve oturum tabloları üzerinde 8 kalite kontrolü çalıştırır."""
  checks: list[dict[str, Any]] = []

  # 1. Şema ve zorunlu sütun kontrolü
  required_cols = [
      "user_id",
      "played_at",
      "artist_name",
      "track_name",
      "ms_played",
      "minutes_played",
      "session_id",
      "hour",
      "day_of_week",
  ]
  missing_cols = [c for c in required_cols if c not in df.columns]
  checks.append({
      "id": "QC-01",
      "name": "Şema ve Zorunlu Sütun Bütünlüğü",
      "status": "PASS" if not missing_cols else "FAIL",
      "metric": f"{len(required_cols) - len(missing_cols)}/{len(required_cols)} sütun mevcut",
      "detail": (
          "Tüm zorunlu sütunlar eksiksiz."
          if not missing_cols
          else f"Eksik sütunlar: {missing_cols}"
      ),
  })

  # 2. Eksik değer (null / boş string) kontrolü
  null_counts = {
      col: int(df[col].isna().sum()) for col in required_cols if col in df.columns
  }
  empty_artist = int((df["artist_name"].astype(str).str.strip() == "").sum())
  empty_track = int((df["track_name"].astype(str).str.strip() == "").sum())
  total_missing = sum(null_counts.values()) + empty_artist + empty_track
  missing_pct = (total_missing / max(len(df) * len(required_cols), 1)) * 100.0
  checks.append({
      "id": "QC-02",
      "name": "Eksik Değer (Null / Boş Metin) Kontrolü",
      "status": "PASS" if total_missing == 0 else ("WARN" if missing_pct < 1.0 else "FAIL"),
      "metric": f"{total_missing} eksik hücre (%{missing_pct:.3f})",
      "detail": (
          "Temel sütunlarda hiç eksik veya boş metin kaydı yok."
          if total_missing == 0
          else f"Sütun bazlı eksikler: {null_counts}, boş sanatçı: {empty_artist}, boş şarkı: {empty_track}"
      ),
  })

  # 3. Mükerrer kayıt kontrolü
  dup_cols = ["user_id", "played_at", "artist_name", "track_name"]
  dup_count = int(df.duplicated(subset=dup_cols).sum())
  checks.append({
      "id": "QC-03",
      "name": "Mükerrer Kayıt (Duplicate) Kontrolü",
      "status": "PASS" if dup_count == 0 else "WARN",
      "metric": f"{dup_count} mükerrer satır",
      "detail": (
          "Kullanıcı + zaman + sanatçı + şarkı kombinasyonunda tekrar yok."
          if dup_count == 0
          else f"{dup_count} adet tekrarlı kayıt tespit edildi."
      ),
  })

  # 4. Zaman damgası bütünlüğü
  played_dt = pd.to_datetime(df["played_at"], utc=True, errors="coerce")
  now_utc = pd.Timestamp.now(tz="UTC")
  future_count = int((played_dt > now_utc + pd.Timedelta(days=1)).sum())
  is_sorted = bool(
      df.groupby("user_id")["played_at"]
      .apply(lambda s: s.is_monotonic_increasing)
      .all()
  )
  min_date = str(played_dt.min().date()) if not played_dt.isna().all() else "-"
  max_date = str(played_dt.max().date()) if not played_dt.isna().all() else "-"
  checks.append({
      "id": "QC-04",
      "name": "Zaman Damgası ve Kronolojik Sıra Kontrolü",
      "status": "PASS" if (future_count == 0 and is_sorted) else "WARN",
      "metric": f"{min_date} → {max_date}",
      "detail": (
          f"Gelecek tarihli kayıt: {future_count}. Kullanıcı içi kronolojik sıralama: "
          + ("Doğru" if is_sorted else "Bozuk")
      ),
  })

  # 5. Süre aralığı ve IQR aykırı değer kontrolü
  neg_or_short = int((df["ms_played"] < 1_000).sum())
  too_long = int((df["ms_played"] > 3_600_000).sum())
  q25, q75 = np.percentile(df["minutes_played"], [25, 75])
  iqr = q75 - q25
  iqr_upper = float(q75 + 1.5 * iqr)
  iqr_outliers = int((df["minutes_played"] > iqr_upper).sum())
  checks.append({
      "id": "QC-05",
      "name": "Dinleme Süresi ve Aykırı Değer (Outlier) Kontrolü",
      "status": "PASS" if (neg_or_short == 0 and too_long == 0) else "WARN",
      "metric": f"IQR üst sınırı: {iqr_upper:.2f} dk ({iqr_outliers} kayıt üstünde)",
      "detail": (
          f"<1 sn hatalı kayıt: {neg_or_short}, >60 dk anomali: {too_long}. "
          f"Medyan parça süresi: {df['minutes_played'].median():.2f} dk."
      ),
  })

  # 6. Kullanıcı kapsama ve asgari veri büyüklüğü kontrolü
  user_counts = df.groupby("user_id").size()
  n_users = int(len(user_counts))
  min_u, max_u, med_u = (
      int(user_counts.min()),
      int(user_counts.max()),
      int(user_counts.median()),
  )
  meets_volume = len(df) >= 5_000 and n_users >= 25
  checks.append({
      "id": "QC-06",
      "name": "Kullanıcı Kapsama ve Asgari Veri Büyüklüğü (≥5.000 Satır)",
      "status": "PASS" if meets_volume else "WARN",
      "metric": f"{n_users} kullanıcı, {len(df):,} satır",
      "detail": f"Kişi başı kayıt — En az: {min_u}, Medyan: {med_u}, En çok: {max_u}.",
  })

  # 7. Tür (primary_genre) zenginleştirme kontrolü
  if "primary_genre" in df.columns:
    unknown_mask = (
        df["primary_genre"]
        .astype(str)
        .str.lower()
        .isin(["unknown", "other", "none", ""])
    )
    known_pct = float((~unknown_mask).mean() * 100.0)
    unique_genres = int(df.loc[~unknown_mask, "primary_genre"].nunique())
  else:
    known_pct = 0.0
    unique_genres = 0
  checks.append({
      "id": "QC-07",
      "name": "Müzik Türü (Last.fm Etiket) Zenginleştirme Kapsamı",
      "status": "PASS" if known_pct >= 50.0 else "WARN",
      "metric": f"%{known_pct:.1f} etiketli ({unique_genres} benzersiz tür)",
      "detail": (
          "Last.fm artist.getTopTags API önbelleği üzerinden tür eşleştirmesi değerlendirildi."
      ),
  })

  # 8. Oturum (Session) bütünlüğü kontrolü
  neg_gaps = int((df["gap_minutes"] < 0).sum()) if "gap_minutes" in df.columns else 0
  empty_sessions = int((sessions["track_count"] <= 0).sum())
  checks.append({
      "id": "QC-08",
      "name": "Dinleme Oturumu (Session) Bütünlüğü",
      "status": "PASS" if (neg_gaps == 0 and empty_sessions == 0) else "FAIL",
      "metric": f"{len(sessions):,} oturum (ort. {sessions['track_count'].mean():.1f} şarkı/oturum)",
      "detail": (
          f"Negatif boşluk süresi: {neg_gaps}, boş oturum: {empty_sessions}. "
          f"Medyan oturum süresi: {sessions['total_minutes'].median():.1f} dk."
      ),
  })

  pass_count = sum(1 for c in checks if c["status"] == "PASS")
  warn_count = sum(1 for c in checks if c["status"] == "WARN")
  fail_count = sum(1 for c in checks if c["status"] == "FAIL")
  quality_score = round((pass_count * 100 + warn_count * 70) / len(checks), 1)

  # Sütun profili özeti
  column_profiles = []
  for col in df.columns:
    column_profiles.append({
        "column": col,
        "dtype": str(df[col].dtype),
        "null_count": int(df[col].isna().sum()),
        "null_pct": round(float(df[col].isna().mean() * 100.0), 2),
        "unique_count": int(df[col].nunique()),
    })

  return {
      "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
      "overall_score": quality_score,
      "summary_counts": {
          "total_checks": len(checks),
          "pass": pass_count,
          "warn": warn_count,
          "fail": fail_count,
      },
      "dataset_overview": {
          "total_rows": int(len(df)),
          "unique_users": n_users,
          "unique_artists": int(df["artist_name"].nunique()),
          "unique_tracks": int(df["track_name"].nunique()),
          "total_sessions": int(len(sessions)),
          "date_range": [min_date, max_date],
          "total_hours_played": round(float(df["minutes_played"].sum() / 60.0), 2),
      },
      "checks": checks,
      "column_profiles": column_profiles,
  }


def write_markdown_report(report: dict[str, Any], out_path: Path) -> None:
  """Veri kalite raporunu okunabilir Markdown tablosu olarak kaydeder."""
  ov = report["dataset_overview"]
  sc = report["summary_counts"]
  lines = [
      "# Veri Kalite Kontrol Raporu",
      "",
      f"**Oluşturma Zamanı (UTC):** `{report['generated_at_utc']}`  ",
      f"**Genel Veri Kalite Skoru:** **{report['overall_score']} / 100** "
      f"(`PASS: {sc['pass']}`, `WARN: {sc['warn']}`, `FAIL: {sc['fail']}`)",
      "",
      "## 1. Veri Seti Genel Özeti",
      "",
      f"- **Toplam Dinleme Kaydı:** {ov['total_rows']:,} satır",
      f"- **Kullanıcı Sayısı:** {ov['unique_users']} kişi (`user_01` – `user_{ov['unique_users']:02d}`)",
      f"- **Tekil Sanatçı / Şarkı:** {ov['unique_artists']:,} sanatçı / {ov['unique_tracks']:,} şarkı",
      f"- **Toplam Dinleme Oturumu:** {ov['total_sessions']:,} oturum",
      f"- **Tarih Aralığı:** `{ov['date_range'][0]}` → `{ov['date_range'][1]}`",
      "",
      "## 2. Kalite Kontrol Test Sonuçları",
      "",
      "| Kod | Kontrol Adı | Durum | Ölçülen Değer | Açıklama |",
      "| :--- | :--- | :---: | :--- | :--- |",
  ]
  for c in report["checks"]:
    lines.append(
        f"| `{c['id']}` | {c['name']} | **{c['status']}** | {c['metric']} | {c['detail']} |"
    )

  lines.extend([
      "",
      "## 3. Sütun Profil Özeti",
      "",
      "| Sütun | Veri Tipi | Eksik Sayısı | Eksik (%) | Tekil Değer |",
      "| :--- | :--- | ---: | ---: | ---: |",
  ])
  for p in report["column_profiles"]:
    lines.append(
        f"| `{p['column']}` | `{p['dtype']}` | {p['null_count']} | %{p['null_pct']} | {p['unique_count']:,} |"
    )

  out_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
  parser = argparse.ArgumentParser(description="Veri Kalite Kontrolü Betiği")
  parser.add_argument(
      "--history",
      type=Path,
      default=Path("data/processed/listening_history.parquet"),
  )
  parser.add_argument(
      "--sessions",
      type=Path,
      default=Path("data/processed/sessions_features.parquet"),
  )
  parser.add_argument(
      "--findings-dir",
      type=Path,
      default=Path("outputs/findings"),
  )
  args = parser.parse_args()

  if not args.history.exists() or not args.sessions.exists():
    raise FileNotFoundError(
        "Gerekli Parquet dosyaları bulunamadı. Önce 'python src/features/clean_and_eda.py' çalıştırın."
    )

  args.findings_dir.mkdir(parents=True, exist_ok=True)
  df = pd.read_parquet(args.history)
  sessions = pd.read_parquet(args.sessions)

  report = run_quality_checks(df, sessions)
  json_path = args.findings_dir / "data_quality_report.json"
  md_path = args.findings_dir / "data_quality_report.md"

  with open(json_path, "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=2)
  write_markdown_report(report, md_path)

  sc = report["summary_counts"]
  print(
      f"[OK] Veri Kalite Skoru : {report['overall_score']}/100 "
      f"(PASS={sc['pass']}, WARN={sc['warn']}, FAIL={sc['fail']})"
  )
  print(f"[OK] JSON Raporu       : {json_path}")
  print(f"[OK] Markdown Raporu   : {md_path}")


if __name__ == "__main__":
  main()