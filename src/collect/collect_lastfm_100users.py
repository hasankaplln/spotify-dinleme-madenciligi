#!/usr/bin/env python3
"""Last.fm API 100 Kullanıcılı (Ölçeklenebilir & Kaldığı Yerden Devam Eden)
Dinleme Verisi Toplama Betiği (src/collect/collect_lastfm_100users.py)

Proje: Kişisel Dinleme Alışkanlıklarının Madenciliği, Oturum Kümelemesi ve
Sonraki Şarkı Önerisi
Öğrenci: Hasan Kaplan (256066007) — Aydın Adnan Menderes Üniversitesi

Özellikler:
- `--target-users 100` (varsayılan) ile Last.fm açık arkadaş grafı (BFS)
  üzerinden 100 aktif kullanıcıyı otomatik keşfeder.
- Her kullanıcının çekilen verisini `data/raw/lastfm_100_cache/` altında
  önbelleğe alır; bağlantı koparsa aynı komutla kaldığı kullanıcıdan devam eder.
- Gerçek kullanıcı adlarını SHA-256 ile maskeler, `user_001 .. user_100`
  biçiminde sıralı anonim kimlikler üretir.
- En sık dinlenen ilk 250 sanatçı için Last.fm `artist.getTopTags` tür
  etiketlerini SQLite önbelleği (`artist_tags_cache.sqlite`) ile çeker.
- Mevcut `clean_and_eda.py` ve `data_quality_check.py` boru hattıyla %100
  uyumlu `data/processed/raw_combined_history.parquet` dosyasını yazar.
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
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd

SEED = 42
SESSION_GAP_MINUTES = 30.0
RATE_LIMIT_SECONDS = 0.28

DEFAULT_SEED_USERS = [
    "rj",
    "Mischa",
    "babs_05",
    "eartle",
    "massdosage",
    "s0nicfreak",
    "kerem",
    "deniz",
    "emre",
    "can",
    "jonas",
    "hannah",
    "lucas",
    "maya",
    "alex",
    "mert",
    "selin",
    "berk",
]


def lastfm_api_request(params: dict[str, Any], api_key: str) -> dict[str, Any]:
    """Hız sınırına uyarak Last.fm 2.0 API çağrısı yapar."""
    query = {**params, "api_key": api_key, "format": "json"}
    url = f"https://ws.audioscrobbler.com/2.0/?{urlencode(query)}"
    req = Request(
        url,
        headers={
            "User-Agent": "SpotifyLastfmMiningProject/2.0 (AduStudentProject)"
        },
    )
    time.sleep(RATE_LIMIT_SECONDS)
    with urlopen(req, timeout=18) as resp:
        return json.loads(resp.read().decode("utf-8"))


def init_tag_cache(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS artist_tags (
            artist_name TEXT PRIMARY KEY,
            primary_genre TEXT,
            fetched_at TEXT
        )
        """
    )
    conn.commit()
    return conn


def fetch_artist_genre_lastfm(
    artist_name: str, api_key: str, conn: sqlite3.Connection
) -> str:
    cur = conn.execute(
        "SELECT primary_genre FROM artist_tags WHERE artist_name = ?",
        (artist_name,),
    )
    row = cur.fetchone()
    if row and row[0]:
        return str(row[0])

    genre = "Unknown"
    try:
        data = lastfm_api_request(
            {"method": "artist.gettoptags", "artist": artist_name, "autocorrect": 1},
            api_key=api_key,
        )
        tags = data.get("toptags", {}).get("tag", [])
        if isinstance(tags, dict):
            tags = [tags]
        skip_words = {"seen live", "favorites", "favourite", "awesome", "albums i own"}
        for tag in tags:
            name = str(tag.get("name", "")).strip()
            if name and name.lower() not in skip_words:
                genre = name.title()
                break
    except Exception:
        genre = "Unknown"

    conn.execute(
        "INSERT OR REPLACE INTO artist_tags (artist_name, primary_genre, fetched_at) VALUES (?, ?, ?)",
        (artist_name, genre, datetime.now(timezone.utc).isoformat()),
    )
    conn.commit()
    return genre


def discover_active_users(
    api_key: str,
    seed_users: list[str],
    target_count: int,
    cache_dir: Path,
) -> list[str]:
    """Başlangıç hesapları ve arkadaş grafı (BFS) üzerinden N aktif kullanıcı bulur."""
    users_cache_file = cache_dir / f"discovered_{target_count}_users.json"
    if users_cache_file.exists():
        cached = json.loads(users_cache_file.read_text(encoding="utf-8"))
        if isinstance(cached, list) and len(cached) >= target_count:
            print(
                f"[INFO] Önbellekten {target_count} aktif kullanıcı yüklendi: {users_cache_file}"
            )
            return cached[:target_count]

    discovered: list[str] = []
    seen: set[str] = set()
    queue: list[str] = list(seed_users)

    print(f"[INFO] Last.fm üzerinde {target_count} aktif kullanıcı keşfediliyor...")

    while queue and len(discovered) < target_count:
        candidate = queue.pop(0).strip()
        if not candidate or candidate.lower() in seen:
            continue
        seen.add(candidate.lower())

        try:
            res = lastfm_api_request(
                {"method": "user.getrecenttracks", "user": candidate, "limit": 5},
                api_key=api_key,
            )
            tracks = res.get("recenttracks", {}).get("track", [])
            if isinstance(tracks, dict):
                tracks = [tracks]
            if isinstance(tracks, list) and len(tracks) >= 3:
                discovered.append(candidate)
                print(
                    f"  -> [{len(discovered):03d}/{target_count}] Aktif kullanıcı: {candidate}"
                )

                # Kuyrukta yeterince aday yoksa arkadaş listesini genişlet
                if len(discovered) + len(queue) < target_count * 2:
                    friends_res = lastfm_api_request(
                        {"method": "user.getfriends", "user": candidate, "limit": 50},
                        api_key=api_key,
                    )
                    friends = friends_res.get("friends", {}).get("user", [])
                    if isinstance(friends, dict):
                        friends = [friends]
                    if isinstance(friends, list):
                        for fr in friends:
                            fname = fr.get("name")
                            if fname and fname.lower() not in seen:
                                queue.append(fname)
        except Exception as exc:
            print(f"  [SKIP] '{candidate}' atlandı ({exc})")
            continue

    users_cache_file.write_text(
        json.dumps(discovered[:target_count], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return discovered[:target_count]


def fetch_user_tracks_lastfm(
    username: str,
    anon_user_id: str,
    api_key: str,
    pages_per_user: int,
    cache_dir: Path,
) -> list[dict[str, Any]]:
    """Kullanıcının geçmişini çeker; önbellekte varsa doğrudan diskten okur."""
    user_cache = cache_dir / f"{anon_user_id}.json"
    if user_cache.exists():
        rows = json.loads(user_cache.read_text(encoding="utf-8"))
        if rows:
            return rows

    user_rows: list[dict[str, Any]] = []
    user_hash = hashlib.sha256(username.lower().encode("utf-8")).hexdigest()[:12]

    for page in range(1, pages_per_user + 1):
        try:
            payload = lastfm_api_request(
                {
                    "method": "user.getrecenttracks",
                    "user": username,
                    "limit": 200,
                    "page": page,
                    "extended": 1,
                },
                api_key=api_key,
            )
        except Exception as exc:
            print(f"  [WARN] {anon_user_id} sayfa {page} çekilemedi: {exc}")
            break

        tracks = payload.get("recenttracks", {}).get("track", [])
        if isinstance(tracks, dict):
            tracks = [tracks]
        if not tracks:
            break

        for item in tracks:
            if item.get("@attr", {}).get("nowplaying") == "true":
                continue
            uts = item.get("date", {}).get("uts")
            if not uts:
                continue

            artist_obj = item.get("artist", {})
            if isinstance(artist_obj, dict):
                artist_name = (
                    artist_obj.get("name") or artist_obj.get("#text") or ""
                ).strip()
            else:
                artist_name = str(artist_obj).strip()

            track_name = str(item.get("name", "")).strip()
            album_name = str(item.get("album", {}).get("#text", "")).strip()
            loved = int(item.get("loved", "0") == "1")

            if not artist_name or not track_name:
                continue

            played_dt = datetime.fromtimestamp(int(uts), tz=timezone.utc).isoformat()
            user_rows.append(
                {
                    "user_id": anon_user_id,
                    "user_hash": user_hash,
                    "played_at": played_dt,
                    "artist_name": artist_name,
                    "track_name": track_name,
                    "album_name": album_name if album_name else "Unknown Album",
                    "loved": loved,
                    "source": "lastfm_api",
                }
            )

    if user_rows:
        user_cache.write_text(
            json.dumps(user_rows, ensure_ascii=False), encoding="utf-8"
        )
    return user_rows


def generate_demo_dataset(
    num_users: int = 100, tracks_per_user: int = 400, seed: int = SEED
) -> pd.DataFrame:
    """Çevrimdışı test için N kullanıcılı sentetik veri seti üretir."""
    rng = random.Random(seed)
    np_rng = np.random.default_rng(seed)

    catalog = [
        ("Pink Floyd", "Progressive Rock", ["Time", "Comfortably Numb", "Money"]),
        ("Radiohead", "Alternative Rock", ["Creep", "Karma Police", "Paranoid Android"]),
        ("Arctic Monkeys", "Indie Rock", ["505", "Do I Wanna Know?", "R U Mine?"]),
        ("Linkin Park", "Nu Metal", ["Numb", "In the End", "Faint"]),
        ("Duman", "Turkish Rock", ["Her Şeyi Yak", "Senden Daha Güzel", "Kufi"]),
        ("Mor ve Ötesi", "Turkish Rock", ["Cambaz", "Bir Derdim Var", "Oyunbozan"]),
        ("The Weeknd", "Synthpop", ["Blinding Lights", "Starboy", "After Hours"]),
        ("Daft Punk", "Electronic", ["Instant Crush", "Get Lucky", "Around the World"]),
        ("Tame Impala", "Psychedelic Pop", ["The Less I Know The Better", "Let It Happen", "Borderline"]),
        ("Mogwai", "Post-Rock", ["Auto Rock", "Take Me Somewhere Nice", "Friend of the Night"]),
        ("Billie Eilish", "Pop", ["Bad Guy", "Happier Than Ever", "Birds of a Feather"]),
        ("Miles Davis", "Jazz", ["So What", "Blue in Green", "Freddie Freeloader"]),
    ]

    rows: list[dict[str, Any]] = []
    base_time = datetime(2026, 1, 1, tzinfo=timezone.utc)
    pad = 3 if num_users >= 100 else 2

    for u_idx in range(1, num_users + 1):
        uid = f"user_{u_idx:0{pad}d}"
        u_hash = hashlib.sha256(uid.encode("utf-8")).hexdigest()[:12]
        fav_pool = rng.sample(catalog, k=rng.randint(4, 8))
        peak_h = rng.choice([9, 14, 17, 20, 22, 23, 1])
        cur_t = base_time + timedelta(days=rng.randint(0, 60), hours=peak_h)

        for _ in range(tracks_per_user):
            if rng.random() < 0.14:
                cur_t += timedelta(hours=rng.randint(2, 18))
            else:
                cur_t += timedelta(minutes=rng.uniform(2.5, 5.2))
            art, genre, trks = rng.choice(fav_pool)
            rows.append(
                {
                    "user_id": uid,
                    "user_hash": u_hash,
                    "played_at": cur_t.isoformat(),
                    "artist_name": art,
                    "track_name": rng.choice(trks),
                    "album_name": "Demo Archive",
                    "primary_genre": genre,
                    "loved": int(rng.random() < 0.08),
                    "source": "demo_synthetic",
                    "ms_played": int(np_rng.integers(140_000, 290_000)),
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

    if "ms_played" not in df.columns:
        est_sec = (
            df.groupby("global_session_id")["played_at"]
            .diff()
            .shift(-1)
            .dt.total_seconds()
            .fillna(180.0)
            .clip(lower=15.0, upper=420.0)
        )
        df["ms_played"] = (est_sec * 1000).astype(int)

    df["minutes_played"] = (df["ms_played"] / 60_000.0).round(3)
    df["is_skipped"] = df["ms_played"] < 30_000

    local_dt = df["played_at"].dt.tz_convert("Europe/Istanbul")
    df["hour"] = local_dt.dt.hour
    df["day_of_week"] = local_dt.dt.day_name()
    df["is_weekend"] = local_dt.dt.day_of_week >= 5
    return df


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Last.fm 100 Kullanıcı Dinleme Verisi Toplama Betiği (Kaldığı Yerden Devam Eder)"
    )
    parser.add_argument("--api-key", type=str, default=None, help="Last.fm API Anahtarı")
    parser.add_argument("--target-users", type=int, default=100, help="Hedef kullanıcı sayısı (varsayılan: 100)")
    parser.add_argument("--pages-per-user", type=int, default=2, help="Kullanıcı başına sayfa (2 sayfa ≈ 400 şarkı)")
    parser.add_argument("--top-genre-artists", type=int, default=250, help="Tür etiketi çekilecek en popüler sanatçı sayısı")
    parser.add_argument("--seed-users", type=str, nargs="*", default=DEFAULT_SEED_USERS)
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw"))
    parser.add_argument("--out-dir", type=Path, default=Path("data/processed"))
    parser.add_argument("--demo", action="store_true", help="API olmadan hızlı test verisi üret")
    args = parser.parse_args()

    cache_dir = args.raw_dir / f"lastfm_{args.target_users}_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    args.out_dir.mkdir(parents=True, exist_ok=True)

    pad = 3 if args.target_users >= 100 else 2

    if args.api_key and not args.demo:
        users = discover_active_users(
            api_key=args.api_key,
            seed_users=args.seed_users,
            target_count=args.target_users,
            cache_dir=cache_dir,
        )
        all_rows: list[dict[str, Any]] = []
        for idx, uname in enumerate(users, start=1):
            anon_id = f"user_{idx:0{pad}d}"
            cached_flag = (cache_dir / f"{anon_id}.json").exists()
            status_lbl = "önbellekten" if cached_flag else "API'den"
            print(f"[INFO] ({idx:03d}/{len(users)}) {anon_id} ({status_lbl})...")
            u_rows = fetch_user_tracks_lastfm(
                username=uname,
                anon_user_id=anon_id,
                api_key=args.api_key,
                pages_per_user=args.pages_per_user,
                cache_dir=cache_dir,
            )
            all_rows.extend(u_rows)

        df = pd.DataFrame(all_rows)
        conn = init_tag_cache(args.out_dir / "artist_tags_cache.sqlite")
        top_artists = df["artist_name"].value_counts().head(args.top_genre_artists).index.tolist()
        print(f"[INFO] En popüler {len(top_artists)} sanatçı için Last.fm tür etiketleri güncelleniyor...")
        genre_map = {
            artist: fetch_artist_genre_lastfm(artist, args.api_key, conn)
            for artist in top_artists
        }
        df["primary_genre"] = df["artist_name"].map(genre_map).fillna("Unknown")
        conn.close()
    else:
        print(f"[INFO] Demo modunda {args.target_users} kullanıcı üretiliyor...")
        df = generate_demo_dataset(num_users=args.target_users, tracks_per_user=400, seed=SEED)

    df = segment_multi_user_sessions(df)

    user_summary = (
        df.groupby("user_id", as_index=False)
        .agg(
            user_hash=("user_hash", "first"),
            total_tracks=("track_name", "count"),
            unique_artists=("artist_name", "nunique"),
            unique_tracks=("track_name", "nunique"),
            total_sessions=("global_session_id", "nunique"),
            first_played=("played_at", "min"),
            last_played=("played_at", "max"),
        )
    )
    summary_csv = args.out_dir / f"lastfm_{args.target_users}users_summary.csv"
    user_summary.to_csv(summary_csv, index=False)

    parquet_n = args.out_dir / f"lastfm_{args.target_users}users_history.parquet"
    raw_combined = args.out_dir / "raw_combined_history.parquet"

    df_for_pipeline = df.rename(columns={"global_session_id": "session_id"})
    df_for_pipeline.to_parquet(parquet_n, index=False)
    df_for_pipeline.to_parquet(raw_combined, index=False)

    print(f"[OK] Toplanan Kullanıcı Sayısı : {df['user_id'].nunique()} kişi")
    print(f"[OK] Toplam Dinleme Kaydı      : {len(df):,} satır")
    print(f"[OK] Toplam Dinleme Oturumu    : {df['global_session_id'].nunique():,} oturum")
    print(f"[OK] Kullanıcı Özet Tablosu    : {summary_csv}")
    print(f"[OK] Birleştirilmiş Veri Seti  : {raw_combined}")


if __name__ == "__main__":
    main()