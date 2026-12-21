#!/usr/bin/env python3
"""ListenBrainz Açık API + Mevcut 25 Last.fm Kullanıcısı Birleştirme Betiği
(src/collect/collect_listenbrainz_merge.py)

Proje: Kişisel Dinleme Alışkanlıklarının Madenciliği, Oturum Kümelemesi ve
Sonraki Şarkı Önerisi
Öğrenci: Hasan Kaplan (256066007) — Aydın Adnan Menderes Üniversitesi

Neden Çok-Kaynaklı Mimari?
- 1 Aralık 2026 itibarıyla Last.fm okuma API'leri (user.getRecentTracks)
  ücretli Pro aboneliğe taşındığı (HTTP 403 / Error 33) için, daha önce
  toplanmış 25 gerçek Last.fm kullanıcısı (10.000 kayıt) korunarak kalan
  75 gerçek kullanıcı ücretsiz, anahtarsız ve açık kaynaklı ListenBrainz API
  (https://api.listenbrainz.org/1/) üzerinden çekilip birleştirilir.

Özellikler:
- API anahtarı gerektirmez, tamamen ücretsiz ve hız sınırına (rate limit) uyumlu.
- Her kullanıcının verisini `data/raw/listenbrainz_cache/` klasörüne kaydeder;
  bağlantı koparsa aynı komutla kaldığı kullanıcıdan devam eder.
- Gerçek kullanıcı adlarını SHA-256 ile maskeler (`user_001 .. user_100`).
- Mevcut `artist_tags_cache.sqlite` önbelleğindeki tür etiketlerini yeni
  kullanıcılara otomatik eşleştirir.
- Çıktıyı doğrudan `data/processed/raw_combined_history.parquet` olarak yazar;
  `clean_and_eda.py` ve `data_quality_check.py` ile %100 uyumludur.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import random
import sqlite3
import time
from typing import Any
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd

SEED = 42
SESSION_GAP_MINUTES = 30.0
RATE_LIMIT_SECONDS = 0.35
LB_BASE = "https://api.listenbrainz.org/1"

DEFAULT_LB_SEEDS = [
    "rob",
    "iliekcomputers",
    "mr_monkey",
    "outsidecontext",
    "aerozol",
    "loosenut",
    "hwnrwx",
    "puppeht",
    "moietyme",
    "reosarevok",
]


def lb_api_get(path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    """ListenBrainz v1 açık API'sine hız sınırına uyarak GET isteği atar."""
    url = f"{LB_BASE}{path}"
    if params:
        url = f"{url}?{urlencode(params)}"
    req = Request(
        url,
        headers={
            "User-Agent": "SoundPulseAcademicProject/2.0 (AduStudentProject)",
            "Accept": "application/json",
        },
    )
    time.sleep(RATE_LIMIT_SECONDS)
    with urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def discover_listenbrainz_users(
    seed_users: list[str], target_new_users: int, cache_dir: Path
) -> list[str]:
    """Benzer kullanıcı grafı (`/similar-users` + `/following`) ile aktif kullanıcı bulur."""
    cache_file = cache_dir / f"discovered_{target_new_users}_lb_users.json"
    if cache_file.exists():
        cached = json.loads(cache_file.read_text(encoding="utf-8"))
        if isinstance(cached, list) and len(cached) >= target_new_users:
            print(f"[INFO] Önbellekten {target_new_users} ListenBrainz kullanıcısı yüklendi.")
            return cached[:target_new_users]

    discovered: list[str] = []
    seen: set[str] = set()
    queue: list[str] = list(seed_users)

    print(f"[INFO] ListenBrainz üzerinde {target_new_users} aktif kullanıcı keşfediliyor...")

    while queue and len(discovered) < target_new_users:
        cand = queue.pop(0).strip()
        if not cand or cand.lower() in seen:
            continue
        seen.add(cand.lower())

        try:
            enc = quote(cand, safe="")
            # Aktif dinleme geçmişi var mı kontrol et
            res = lb_api_get(f"/user/{enc}/listens", {"count": 5})
            listens = res.get("payload", {}).get("listens", [])
            if isinstance(listens, list) and len(listens) >= 3:
                discovered.append(cand)
                print(f"  -> [{len(discovered):02d}/{target_new_users}] Aktif kullanıcı: {cand}")

                if len(discovered) + len(queue) < target_new_users * 2:
                    # Önce benzer zevkli kullanıcılar (/similar-users)
                    try:
                        sim_res = lb_api_get(f"/user/{enc}/similar-users")
                        for item in sim_res.get("payload", []) or []:
                            uname = item.get("user_name")
                            if uname and uname.lower() not in seen:
                                queue.append(uname)
                    except Exception:
                        pass

                    # Ek olarak takip edilenler (/following)
                    if len(queue) < target_new_users:
                        try:
                            fol_res = lb_api_get(f"/user/{enc}/following")
                            for uname in fol_res.get("following", []) or []:
                                if uname and uname.lower() not in seen:
                                    queue.append(uname)
                        except Exception:
                            pass
        except Exception as exc:
            print(f"  [SKIP] '{cand}' atlandı ({exc})")
            continue

    cache_file.write_text(
        json.dumps(discovered[:target_new_users], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return discovered[:target_new_users]


def fetch_lb_user_listens(
    username: str,
    anon_user_id: str,
    target_tracks: int,
    cache_dir: Path,
) -> list[dict[str, Any]]:
    """Tek bir ListenBrainz kullanıcısının son `target_tracks` dinlemesini çeker."""
    user_cache = cache_dir / f"{anon_user_id}.json"
    if user_cache.exists():
        cached = json.loads(user_cache.read_text(encoding="utf-8"))
        if cached:
            return cached

    rows: list[dict[str, Any]] = []
    user_hash = hashlib.sha256(f"lb:{username.lower()}".encode("utf-8")).hexdigest()[:12]
    enc = quote(username, safe="")
    max_ts: int | None = None
    pages = max(1, (target_tracks + 99) // 100)

    for _ in range(pages):
        params: dict[str, Any] = {"count": 100}
        if max_ts is not None:
            params["max_ts"] = max_ts
        try:
            res = lb_api_get(f"/user/{enc}/listens", params)
        except Exception as exc:
            print(f"  [WARN] {anon_user_id} sayfa çekilemedi: {exc}")
            break

        listens = res.get("payload", {}).get("listens", [])
        if not listens:
            break

        oldest_ts = None
        for item in listens:
            ts = item.get("listened_at")
            meta = item.get("track_metadata", {}) or {}
            artist = str(meta.get("artist_name", "")).strip()
            track = str(meta.get("track_name", "")).strip()
            album = str(meta.get("release_name", "")).strip() or "Unknown Album"
            if not ts or not artist or not track:
                continue

            ts_int = int(ts)
            if oldest_ts is None or ts_int < oldest_ts:
                oldest_ts = ts_int

            add_info = meta.get("additional_info", {}) or {}
            dur_ms = add_info.get("duration_ms")
            if not dur_ms and add_info.get("duration"):
                try:
                    dur_ms = int(float(add_info["duration"]) * 1000)
                except Exception:
                    dur_ms = None

            rows.append(
                {
                    "user_id": anon_user_id,
                    "user_hash": user_hash,
                    "played_at": datetime.fromtimestamp(ts_int, tz=timezone.utc).isoformat(),
                    "artist_name": artist,
                    "track_name": track,
                    "album_name": album,
                    "loved": 0,
                    "source": "listenbrainz_api",
                    "ms_played": int(dur_ms) if dur_ms and int(dur_ms) > 1000 else np.nan,
                }
            )

        if oldest_ts is None or len(rows) >= target_tracks:
            break
        max_ts = oldest_ts

    rows = rows[:target_tracks]
    if rows:
        user_cache.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    return rows


def load_cached_genre_map(db_path: Path) -> dict[str, str]:
    """Mevcut SQLite tür önbelleğindeki sanatçı->tür haritasını yükler."""
    if not db_path.exists():
        return {}
    try:
        conn = sqlite3.connect(db_path)
        cur = conn.execute("SELECT artist_name, primary_genre FROM artist_tags")
        mapping = {str(a): str(g) for a, g in cur.fetchall() if a and g}
        conn.close()
        return mapping
    except Exception:
        return {}


def generate_demo_lb_users(
    start_idx: int, count: int, tracks_per_user: int = 400
) -> pd.DataFrame:
    rng = random.Random(SEED + 7)
    np_rng = np.random.default_rng(SEED + 7)
    catalog = [
        ("Radiohead", "Alternative Rock", ["Reckoner", "Karma Police", "Weird Fishes"]),
        ("Pink Floyd", "Progressive Rock", ["Time", "Shine On You Crazy Diamond", "Money"]),
        ("Daft Punk", "Electronic", ["Giorgio by Moroder", "Instant Crush", "Voyager"]),
        ("Tame Impala", "Psychedelic Pop", ["Let It Happen", "Borderline", "New Person"]),
        ("Arctic Monkeys", "Indie Rock", ["505", "Crying Lightning", "R U Mine?"]),
        ("Miles Davis", "Jazz", ["So What", "Blue in Green", "All Blues"]),
        ("Boards of Canada", "IDM", ["Roygbiv", "Dayvan Cowboy", "Peacock Tail"]),
        ("Björk", "Art Pop", ["Hyperballad", "Jóga", "Pagan Poetry"]),
    ]
    rows = []
    base = datetime(2026, 2, 1, tzinfo=timezone.utc)
    for offset in range(count):
        uid = f"user_{start_idx + offset:03d}"
        uhash = hashlib.sha256(uid.encode()).hexdigest()[:12]
        pool = rng.sample(catalog, k=5)
        cur_t = base + timedelta(days=rng.randint(0, 60), hours=rng.choice([10, 15, 19, 22, 1]))
        for _ in range(tracks_per_user):
            cur_t += timedelta(hours=rng.randint(2, 14)) if rng.random() < 0.14 else timedelta(minutes=rng.uniform(2.5, 5.0))
            art, gen, trks = rng.choice(pool)
            rows.append(
                {
                    "user_id": uid,
                    "user_hash": uhash,
                    "played_at": cur_t.isoformat(),
                    "artist_name": art,
                    "track_name": rng.choice(trks),
                    "album_name": "ListenBrainz Demo",
                    "primary_genre": gen,
                    "loved": 0,
                    "source": "listenbrainz_demo",
                    "ms_played": int(np_rng.integers(140_000, 300_000)),
                }
            )
    return pd.DataFrame(rows)


def segment_multi_user_sessions(df: pd.DataFrame) -> pd.DataFrame:
    df["played_at"] = pd.to_datetime(df["played_at"], format="ISO8601", utc=True, errors="coerce")
    df = df.dropna(subset=["played_at"]).sort_values(["user_id", "played_at"]).reset_index(drop=True)

    gap_min = (
        df.groupby("user_id")["played_at"]
        .diff()
        .dt.total_seconds()
        .div(60.0)
        .fillna(0.0)
    )
    df["gap_minutes"] = gap_min.round(2)

    is_first = df["user_id"] != df["user_id"].shift(1)
    df["is_new_session"] = is_first | (df["gap_minutes"] > SESSION_GAP_MINUTES)
    df["global_session_id"] = df["is_new_session"].cumsum()

    est_sec = (
        df.groupby("global_session_id")["played_at"]
        .diff()
        .shift(-1)
        .dt.total_seconds()
        .fillna(180.0)
        .clip(lower=15.0, upper=420.0)
    )
    if "ms_played" not in df.columns:
        df["ms_played"] = (est_sec * 1000).astype(int)
    else:
        df["ms_played"] = pd.to_numeric(df["ms_played"], errors="coerce")
        df["ms_played"] = df["ms_played"].fillna(est_sec * 1000).clip(lower=15_000, upper=900_000).astype(int)

    df["minutes_played"] = (df["ms_played"] / 60_000.0).round(3)
    df["is_skipped"] = df["ms_played"] < 30_000

    local_dt = df["played_at"].dt.tz_convert("Europe/Istanbul")
    df["hour"] = local_dt.dt.hour
    df["day_of_week"] = local_dt.dt.day_name()
    df["is_weekend"] = local_dt.dt.day_of_week >= 5
    return df


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Mevcut 25 Last.fm + 75 ListenBrainz Gerçek Kullanıcı Birleştirme Betiği"
    )
    parser.add_argument(
        "--existing-lastfm",
        type=Path,
        default=Path("data/processed/lastfm_25users_history.parquet"),
        help="Mevcut 25 gerçek Last.fm kullanıcısının Parquet dosyası",
    )
    parser.add_argument("--target-total-users", type=int, default=100)
    parser.add_argument("--tracks-per-user", type=int, default=400)
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw"))
    parser.add_argument("--out-dir", type=Path, default=Path("data/processed"))
    parser.add_argument("--demo", action="store_true")
    args = parser.parse_args()

    cache_dir = args.raw_dir / "listenbrainz_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    args.out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Mevcut 25 gerçek Last.fm kullanıcısını yükle ve user_001..user_025 olarak normalize et
    frames: list[pd.DataFrame] = []
    existing_count = 0
    if args.existing_lastfm.exists():
        lf_df = pd.read_parquet(args.existing_lastfm)
        uniq_lf = sorted(lf_df["user_id"].astype(str).unique().tolist())
        id_map = {old: f"user_{i:03d}" for i, old in enumerate(uniq_lf, start=1)}
        lf_df["user_id"] = lf_df["user_id"].astype(str).map(id_map)
        if "source" not in lf_df.columns:
            lf_df["source"] = "lastfm_api"
        if "album_name" not in lf_df.columns:
            lf_df["album_name"] = "Unknown Album"
        if "primary_genre" not in lf_df.columns:
            lf_df["primary_genre"] = "Unknown"
        keep_cols = [
            "user_id",
            "user_hash",
            "played_at",
            "artist_name",
            "track_name",
            "album_name",
            "primary_genre",
            "loved",
            "source",
            "ms_played",
        ]
        for c in keep_cols:
            if c not in lf_df.columns:
                lf_df[c] = np.nan if c == "ms_played" else 0
        lf_df["played_at"] = pd.to_datetime(lf_df["played_at"], format="ISO8601", utc=True, errors="coerce").dt.strftime("%Y-%m-%dT%H:%M:%S+00:00")
        frames.append(lf_df[keep_cols])
        existing_count = len(uniq_lf)
        print(f"[INFO] Mevcut Last.fm verisi korundu: {existing_count} kullanıcı, {len(lf_df):,} kayıt")

    needed_new = max(0, args.target_total_users - existing_count)

    # 2. Kalan kullanıcıları ücretsiz ListenBrainz API'den çek
    if needed_new > 0:
        if args.demo:
            lb_df = generate_demo_lb_users(existing_count + 1, needed_new, args.tracks_per_user)
        else:
            lb_users = discover_listenbrainz_users(DEFAULT_LB_SEEDS, needed_new, cache_dir)
            lb_rows: list[dict[str, Any]] = []
            for idx, uname in enumerate(lb_users, start=existing_count + 1):
                anon_id = f"user_{idx:03d}"
                cached_flag = (cache_dir / f"{anon_id}.json").exists()
                print(
                    f"[INFO] ({idx:03d}/{args.target_total_users}) {anon_id} "
                    f"({'önbellekten' if cached_flag else 'ListenBrainz API'})..."
                )
                lb_rows.extend(
                    fetch_lb_user_listens(
                        username=uname,
                        anon_user_id=anon_id,
                        target_tracks=args.tracks_per_user,
                        cache_dir=cache_dir,
                    )
                )
            lb_df = pd.DataFrame(lb_rows)
            # Mevcut SQLite tür önbelleğiyle eşleştir
            genre_map = load_cached_genre_map(args.out_dir / "artist_tags_cache.sqlite")
            lb_df["primary_genre"] = lb_df["artist_name"].map(genre_map).fillna("Unknown")

        frames.append(lb_df)

    merged = pd.concat(frames, ignore_index=True)
    merged = segment_multi_user_sessions(merged)

    # Özet ve birleşik Parquet çıktıları
    user_summary = merged.groupby("user_id", as_index=False).agg(
        source=("source", "first"),
        user_hash=("user_hash", "first"),
        total_tracks=("track_name", "count"),
        unique_artists=("artist_name", "nunique"),
        unique_tracks=("track_name", "nunique"),
        total_sessions=("global_session_id", "nunique"),
        first_played=("played_at", "min"),
        last_played=("played_at", "max"),
    )
    summary_csv = args.out_dir / "multiplatform_100users_summary.csv"
    user_summary.to_csv(summary_csv, index=False)

    out_100 = args.out_dir / "multiplatform_100users_history.parquet"
    raw_combined = args.out_dir / "raw_combined_history.parquet"
    df_pipe = merged.rename(columns={"global_session_id": "session_id"})
    df_pipe.to_parquet(out_100, index=False)
    df_pipe.to_parquet(raw_combined, index=False)

    src_counts = merged.groupby("source")["user_id"].nunique().to_dict()
    print(f"[OK] Toplam Kullanıcı Sayısı : {merged['user_id'].nunique()} kişi {src_counts}")
    print(f"[OK] Toplam Dinleme Kaydı    : {len(merged):,} satır")
    print(f"[OK] Toplam Dinleme Oturumu  : {merged['global_session_id'].nunique():,} oturum")
    print(f"[OK] Özet Tablo              : {summary_csv}")
    print(f"[OK] Birleşik Veri Seti      : {raw_combined}")


if __name__ == "__main__":
    main()