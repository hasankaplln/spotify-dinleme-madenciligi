#!/usr/bin/env python3
"""Gemini API ile 100 Anonim Dinleyici İçin 'Bir Bakışta Dinleme Profili' Üreticisi
(src/features/generate_ai_profiles.py)

Özellikler:
- Yalnızca Python standart kütüphanesi (urllib, json, os, time) + pandas kullanır;
  ekstra pip paketi gerektirmez.
- API anahtarını yalnızca ortam değişkeninden (`GEMINI_API_KEY`) okur; hiçbir
  çıktı dosyasına veya koda anahtar yazmaz.
- Kişisel veri (PII) göndermez; yalnızca anonim katalog kodlarını (`LP-01`..)
  ve toplu dinleme istatistiklerini Gemini API'ye iletir.
- Akıllı toplu işleme (varsayılan 10 kullanıcı / istek): 100 kullanıcıyı yalnızca
  10 ücretsiz Gemini API çağrısında (~30 sn) tamamlar, kota dostudur.
- Kaldığı yerden devam eden JSON önbelleği (`outputs/findings/ai_listener_profiles.json`).
- Sandbox / çevrimdışı testler için `--demo` modu içerir.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

DAY_ORDER = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
]
DAY_FULL_TR = [
    "Pazartesi",
    "Salı",
    "Çarşamba",
    "Perşembe",
    "Cuma",
    "Cumartesi",
    "Pazar",
]

STUDIO_CODENAMES = [
    "Nocturne",
    "Velvet",
    "Solstice",
    "Vesper",
    "Cadence",
    "Reverb",
    "Aurelia",
    "Fermata",
    "Sonata",
    "Sable",
    "Lyra",
    "Coda",
    "Overture",
    "Prelude",
    "Resonance",
    "Mirage",
    "Sustain",
    "Chroma",
    "Largo",
    "Etude",
    "Timbre",
    "Ballad",
    "Harmonic",
    "Drift",
    "Aria",
    "Tempo",
    "Adagio",
    "Rhapsody",
    "Serenade",
    "Baritone",
    "Tremolo",
    "Crescendo",
]
ROMAN_TIERS = ["", " II", " III", " IV", " V", " VI", " VII", " VIII"]

GEMINI_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-3-flash-preview",
    "gemini-2.5-flash",
]


def discover_available_flash_models(api_key: str) -> list[str]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"
    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        found = []
        for m in data.get("models") or []:
            methods = m.get("supportedGenerationMethods") or []
            name = str(m.get("name", "")).replace("models/", "")
            if "generateContent" in methods and "gemini" in name and "flash" in name:
                found.append(name)
        # Prefer newer versions first
        found.sort(reverse=True)
        return found
    except Exception:
        return []


def generate_studio_alias(index_1based: int) -> tuple[str, str]:
    n_words = len(STUDIO_CODENAMES)
    tier = (index_1based - 1) // n_words
    word_idx = (index_1based - 1) % n_words
    suffix = ROMAN_TIERS[tier] if tier < len(ROMAN_TIERS) else f" {tier + 1}"
    return f"LP-{index_1based:02d}", f"{STUDIO_CODENAMES[word_idx]}{suffix}"


def extract_listener_summaries(
    history_path: Path, sessions_path: Path
) -> list[dict[str, Any]]:
    df = pd.read_parquet(history_path)
    sessions_df = pd.read_parquet(sessions_path)

    if "played_at" in df.columns:
        df["played_at"] = pd.to_datetime(
            df["played_at"], format="ISO8601", utc=True, errors="coerce"
        )
        if "hour" not in df.columns:
            df["hour"] = df["played_at"].dt.hour
        if "day_of_week" not in df.columns:
            df["day_of_week"] = df["played_at"].dt.day_name()
        if "is_weekend" not in df.columns:
            df["is_weekend"] = df["played_at"].dt.day_of_week >= 5

    if "user_id" not in df.columns:
        df["user_id"] = "listener_01"
    if "user_id" not in sessions_df.columns:
        sessions_df["user_id"] = "listener_01"

    sorted_uids = sorted(df["user_id"].astype(str).unique().tolist())
    summaries: list[dict[str, Any]] = []

    for idx, uid in enumerate(sorted_uids, start=1):
        catalog, alias = generate_studio_alias(idx)
        u_df = df[df["user_id"].astype(str) == uid]
        u_sf = sessions_df[sessions_df["user_id"].astype(str) == uid]

        total_plays = int(len(u_df))
        unique_artists = int(u_df["artist_name"].nunique()) if total_plays else 0
        total_sessions = int(len(u_sf))
        mean_tracks = (
            round(float(u_sf["track_count"].mean()), 1)
            if total_sessions and "track_count" in u_sf.columns
            else 0.0
        )
        dur_col = (
            "total_minutes"
            if "total_minutes" in u_sf.columns
            else ("duration_min" if "duration_min" in u_sf.columns else None)
        )
        median_duration = (
            round(float(u_sf[dur_col].median()), 1)
            if total_sessions and dur_col is not None
            else 0.0
        )

        hourly = (
            u_df["hour"].value_counts().reindex(range(24), fill_value=0).astype(int).tolist()
            if total_plays and "hour" in u_df.columns
            else [0] * 24
        )
        peak_hour = int(pd.Series(hourly).idxmax()) if total_plays else 0
        night_pct = round(
            sum(hourly[h] for h in [22, 23, 0, 1, 2, 3, 4]) / max(1, total_plays) * 100, 1
        )
        weekend_pct = (
            round(float(u_df["is_weekend"].mean()) * 100, 1)
            if total_plays and "is_weekend" in u_df.columns
            else 0.0
        )

        if total_plays and "day_of_week" in u_df.columns:
            day_vc = u_df["day_of_week"].value_counts().reindex(DAY_ORDER, fill_value=0)
            peak_day = DAY_FULL_TR[int(day_vc.values.argmax())]
        else:
            peak_day = "Cumartesi"

        top_artists_vc = u_df["artist_name"].value_counts().head(5)
        top_artists = [
            f"{name} ({cnt} çalma, %{round(cnt / max(1, total_plays) * 100, 1)})"
            for name, cnt in top_artists_vc.items()
        ]
        top_artist_share = (
            round(int(top_artists_vc.iloc[0]) / max(1, total_plays) * 100, 1)
            if len(top_artists_vc)
            else 0.0
        )

        dominant_genre = "Alternatif"
        if total_plays and "primary_genre" in u_df.columns:
            gs = u_df["primary_genre"].dropna().astype(str)
            gs = gs[~gs.str.lower().isin(["unknown", "bilinmiyor", ""])]
            if not gs.empty:
                dominant_genre = str(gs.mode().iloc[0])

        diversity_pct = round(unique_artists / max(1, total_plays) * 100, 1)

        summaries.append(
            {
                "catalog": catalog,
                "alias": alias,
                "plays": total_plays,
                "unique_artists": unique_artists,
                "diversity_pct": diversity_pct,
                "sessions": total_sessions,
                "mean_tracks_per_session": mean_tracks,
                "median_session_min": median_duration,
                "peak_hour": f"{peak_hour:02d}:00",
                "peak_day": peak_day,
                "night_pct": night_pct,
                "weekend_pct": weekend_pct,
                "top_artist_share_pct": top_artist_share,
                "dominant_genre": dominant_genre,
                "top_artists": top_artists,
            }
        )

    return summaries


def build_batch_prompt(batch: list[dict[str, Any]]) -> str:
    compact_input = json.dumps(batch, ensure_ascii=False)
    return (
        "Sen bir müzik küratörü ve veri hikâyeleştiricisisin. "
        "Aşağıdaki anonim dinleyici istatistiklerinin HER BİRİ için Spotify Wrapped ile "
        "rafine bir müzik dergisi tadında, kısa, akıcı ve tamamen verilen gerçek sayılara "
        "dayanan Türkçe bir 'Bir Bakışta Dinleme Profili' üret.\n\n"
        "Kurallar:\n"
        "1. Yalnızca geçerli bir JSON dizisi (array) döndür; markdown veya ek açıklama yazma.\n"
        "2. Dizideki her öğe tam olarak şu alanları içermeli:\n"
        "   - catalog: Girdideki 'catalog' değeri (örn. 'LP-01')\n"
        "   - persona_title: 2-4 kelimelik akılda kalıcı Türkçe dinleyici arketipi (örn. 'Geceyarısı Riff Kaşifi')\n"
        "   - vibe_tag: 2-3 kelimelik atmosfer etiketi (örn. 'Derin & Odaklı')\n"
        "   - summary: En fazla 2 cümlelik, akıcı ve kişisel tonda Türkçe profil özeti "
        "(zirve saati, favori sanatçı ve oturum alışkanlığına doğal biçimde değin).\n"
        "   - highlights: Tam 3 adet kısa, vurucu Türkçe içgörü maddesi (her biri 6-12 kelime).\n"
        "   - recommended_mood: Bu dinleyiciye yakışacak 2-4 kelimelik hayali bir plak/çalma listesi başlığı.\n"
        "3. Veride olmayan sanatçı, tür veya sayı uydurma.\n\n"
        f"VERİLER:\n{compact_input}"
    )


def call_gemini_batch(
    batch: list[dict[str, Any]], api_key: str, preferred_model: str
) -> tuple[list[dict[str, Any]], str]:
    discovered = discover_available_flash_models(api_key)
    models_to_try = []
    for m in [preferred_model, *GEMINI_MODELS, *discovered]:
        if m and m not in models_to_try:
            models_to_try.append(m)
    prompt = build_batch_prompt(batch)

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.7,
            "responseMimeType": "application/json",
        },
    }
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    last_err = ""
    for model in models_to_try:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent?key={api_key}"
        )
        for attempt in range(1, 4):
            req = urllib.request.Request(
                url,
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=60) as resp:
                    raw = json.loads(resp.read().decode("utf-8"))
                candidates = raw.get("candidates") or []
                if not candidates:
                    raise ValueError("Gemini boş yanıt döndürdü.")
                text = candidates[0]["content"]["parts"][0]["text"].strip()
                # Strip markdown fences if any
                if text.startswith("```"):
                    text = text.split("\n", 1)[-1]
                    if text.endswith("```"):
                        text = text[:-3].strip()
                parsed = json.loads(text)
                if isinstance(parsed, dict):
                    parsed = parsed.get("profiles") or list(parsed.values())[0]
                if not isinstance(parsed, list):
                    raise ValueError("Beklenen JSON dizisi formatı dönmedi.")
                return parsed, model
            except urllib.error.HTTPError as e:
                err_body = ""
                try:
                    err_body = e.read().decode("utf-8", errors="ignore")[:240]
                except Exception:
                    pass
                last_err = f"{model} HTTP {e.code}: {err_body}"
                if e.code == 429:
                    wait_s = 12 * attempt
                    print(f"  [WAIT] Kota sınırı (429), {wait_s} sn bekleniyor...")
                    time.sleep(wait_s)
                    continue
                if e.code in (404, 400):
                    # Try next model
                    break
                if e.code in (401, 403):
                    raise RuntimeError(
                        f"Gemini API anahtarı geçersiz veya yetkisiz (HTTP {e.code}). "
                        "Lütfen $env:GEMINI_API_KEY değerini kontrol et."
                    ) from e
                time.sleep(3 * attempt)
            except Exception as e:
                last_err = f"{model}: {e}"
                time.sleep(2 * attempt)

    raise RuntimeError(f"Gemini API çağrısı başarısız oldu. Son hata: {last_err}")


def generate_demo_profile(item: dict[str, Any]) -> dict[str, Any]:
    hour_int = int(item["peak_hour"].split(":")[0])
    if hour_int >= 22 or hour_int <= 4:
        time_persona = "Geceyarısı"
        vibe = "Loş & Derin"
        mood = "Gece Yarısı Vinil Seansı"
    elif 5 <= hour_int <= 11:
        time_persona = "Sabah Ritmi"
        vibe = "Taze & Enerjik"
        mood = "Kahve ve İlk Plak"
    elif 12 <= hour_int <= 17:
        time_persona = "Gün Ortası"
        vibe = "Akıcı & Odaklı"
        mood = "Stüdyo Akış Listesi"
    else:
        time_persona = "Akşamüstü"
        vibe = "Sıcak & Dengeli"
        mood = "Gün Batımı Analog"

    if item["diversity_pct"] >= 35:
        style_persona = "Tür Kaşifi"
        explore_note = f"{item['unique_artists']} farklı sanatçıyla yüksek keşif iştahı sergiliyor."
    elif item["diversity_pct"] >= 18:
        style_persona = "Koleksiyoner"
        explore_note = f"Favoriler ile yeni keşifler arasında %{item['diversity_pct']} çeşitlilikle denge kuruyor."
    else:
        style_persona = "Sadık Dinleyici"
        explore_note = f"En sevdiği sanatçılara sıkı sıkıya bağlı, tekrar dinleme oranı yüksek."

    top_artist_name = (
        item["top_artists"][0].split(" (")[0] if item["top_artists"] else "çeşitli sanatçılar"
    )
    return {
        "catalog": item["catalog"],
        "persona_title": f"{time_persona} {style_persona}",
        "vibe_tag": vibe,
        "summary": (
            f"{item['alias']} profili en çok {item['peak_hour']} sularında ve {item['peak_day']} günleri "
            f"canlanıyor; {top_artist_name} ekseninde ortalama {item['mean_tracks_per_session']} parçalık "
            f"akıcı dinleme oturumları kuruyor."
        ),
        "highlights": [
            f"Zirve dinleme saati {item['peak_hour']}, gece kuşağı payı %{item['night_pct']}.",
            explore_note,
            f"Toplam {item['sessions']} oturumda medyan {item['median_session_min']} dk kesintisiz akış.",
        ],
        "recommended_mood": mood,
        "source": "offline-demo",
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Gemini API ile 100 Anonim Dinleyici Profili Üreticisi"
    )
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
        "--output",
        type=Path,
        default=Path("outputs/findings/ai_listener_profiles.json"),
    )
    parser.add_argument(
        "--model",
        type=str,
        default="gemini-3.5-flash-lite",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=10,
        help="Tek API isteğinde özetlenecek kullanıcı sayısı (varsayılan: 10)",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=2.0,
        help="İstekler arası bekleme süresi (saniye)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Mevcut önbelleği yoksayıp tüm profilleri yeniden üret",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="API çağrısı yapmadan çevrimdışı demo profilleri üret",
    )
    args = parser.parse_args()

    if not args.history.exists() or not args.sessions.exists():
        print(
            f"[HATA] Girdi dosyaları bulunamadı: {args.history} / {args.sessions}",
            file=sys.stderr,
        )
        sys.exit(1)

    summaries = extract_listener_summaries(args.history, args.sessions)
    print(f"[INFO] Toplam {len(summaries)} anonim dinleyici profili hazırlandı.")

    # Load existing cache
    profiles_by_catalog: dict[str, dict[str, Any]] = {}
    if args.output.exists() and not args.force:
        try:
            existing = json.loads(args.output.read_text(encoding="utf-8"))
            for cat, prof in (existing.get("profiles") or {}).items():
                # Skip demo entries if running live
                if not args.demo and prof.get("source") == "offline-demo":
                    continue
                profiles_by_catalog[cat] = prof
            if profiles_by_catalog:
                print(
                    f"[INFO] Önbellekten {len(profiles_by_catalog)} profil yüklendi, "
                    "kalanlar üretilecek."
                )
        except Exception:
            pass

    pending = [s for s in summaries if s["catalog"] not in profiles_by_catalog]

    if args.demo:
        for item in pending:
            profiles_by_catalog[item["catalog"]] = generate_demo_profile(item)
        used_model = "offline-demo"
    else:
        api_key = os.environ.get("GEMINI_API_KEY", "").strip()
        if not api_key and pending:
            print(
                "[HATA] GEMINI_API_KEY ortam değişkeni tanımlı değil!\n"
                "PowerShell'de önce şu komutu çalıştır:\n"
                '  $env:GEMINI_API_KEY="AIza...senin_anahtarin..."',
                file=sys.stderr,
            )
            sys.exit(1)

        used_model = args.model
        total_batches = (len(pending) + args.batch_size - 1) // args.batch_size
        for b_idx in range(total_batches):
            chunk = pending[b_idx * args.batch_size : (b_idx + 1) * args.batch_size]
            codes = f"{chunk[0]['catalog']}..{chunk[-1]['catalog']}"
            print(
                f"[GEMINI] Grup {b_idx + 1}/{total_batches} ({codes}, {len(chunk)} profil)..."
            )
            generated, used_model = call_gemini_batch(chunk, api_key, used_model)

            # Map results cleanly back by catalog
            by_cat = {str(g.get("catalog", "")).strip(): g for g in generated if isinstance(g, dict)}
            for item in chunk:
                cat = item["catalog"]
                g = by_cat.get(cat)
                if g and g.get("summary"):
                    highlights = g.get("highlights") or []
                    if not isinstance(highlights, list):
                        highlights = [str(highlights)]
                    profiles_by_catalog[cat] = {
                        "catalog": cat,
                        "persona_title": str(g.get("persona_title", item["alias"])).strip(),
                        "vibe_tag": str(g.get("vibe_tag", item["dominant_genre"])).strip(),
                        "summary": str(g.get("summary", "")).strip(),
                        "highlights": [str(h).strip() for h in highlights[:3] if str(h).strip()],
                        "recommended_mood": str(g.get("recommended_mood", "")).strip(),
                        "source": used_model,
                    }
                else:
                    # Graceful fallback if a single item was skipped by LLM
                    fb = generate_demo_profile(item)
                    fb["source"] = f"{used_model}-fallback"
                    profiles_by_catalog[cat] = fb

            # Checkpoint save after every batch
            args.output.parent.mkdir(parents=True, exist_ok=True)
            out_doc = {
                "generated_at_utc": datetime.now(timezone.utc).isoformat(),
                "model": used_model,
                "total_profiles": len(profiles_by_catalog),
                "profiles": profiles_by_catalog,
            }
            args.output.write_text(
                json.dumps(out_doc, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            if b_idx < total_batches - 1:
                time.sleep(args.delay)

    # Final save
    args.output.parent.mkdir(parents=True, exist_ok=True)
    out_doc = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "model": used_model if pending else "cached",
        "total_profiles": len(profiles_by_catalog),
        "profiles": profiles_by_catalog,
    }
    args.output.write_text(
        json.dumps(out_doc, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        f"[OK] {len(profiles_by_catalog)} adet 'Bir Bakışta Dinleme Profili' kaydedildi -> {args.output}"
    )


if __name__ == "__main__":
    main()