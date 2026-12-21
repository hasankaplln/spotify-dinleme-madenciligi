#!/usr/bin/env python3
"""SOUNDPULSE — 3B Stüdyo Plak Karuseli & Scrollytelling Müzik Deneyimi
(src/features/build_web_viz.py)

Ciko Energy tarzı koyu stüdyo 3B ürün vitrini estetiğinde, her anonim
dinleyiciyi kendi özel tasarım 3B plak kapağı ve dönen vinil diskiyle
sunan etkileşimli müzik keşif uygulaması üretir (`web/index.html`).

Özellikler:
- Tam ekran Three.js r128 WebGL 3B Stüdyo Sahnesi: ortada ışık altındaki
  kaidede yüzen aktif 3B plak kapağı + yanlarda perspektifle kavislenen
  komşu plaklar (`<` `>` okları, klavye veya tıklamayla geçiş).
- Her dinleyiciye özel 1024×1024 prosedürel albüm kapağı dokusu (dinleyici
  kod adı, katalog numarası, favori sanatçısı ve gerçek 24 saatlik ses
  dalgası kapağa işlenir) + sağdan çıkan dönen siyah 3B plak diski.
- Her dinleyicide dinamik olarak renk değiştiren stüdyo arka plan ışığı.
- GSAP ScrollTrigger ile aşağı kaydırdıkça yan plakların sahneden çekilip
  seçili 3B plağın dönerek büyümesi; solda 4 temiz hikâye adımı (Özet,
  24 Saatlik Ritim, Favori Sanatçılar/Parçalar, Ses DNA'sı) ve finalde
  dev hayalet tipografi sahnesi.
- Sağ üstte tam ekran `MENU` çekmecesi ile 25+ anonim dinleyici arasında
  arama, filtreleme ve anında geçiş.
"""

from __future__ import annotations

import argparse
import hashlib
import json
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

# Her dinleyiciye Ciko Energy tarzı zengin stüdyo atmosfer rengi
MOOD_PALETTES = [
    {"name": "Emerald", "hex": "#10b981", "dark": "#063b2a", "light": "#6ee7b7"},
    {"name": "Cobalt", "hex": "#3b82f6", "dark": "#0d2654", "light": "#93c5fd"},
    {"name": "Flame", "hex": "#f97316", "dark": "#4d1d06", "light": "#fdba74"},
    {"name": "Magenta", "hex": "#ec4899", "dark": "#4c0e2f", "light": "#f9a8d4"},
    {"name": "Amber", "hex": "#eab308", "dark": "#423005", "light": "#fde047"},
    {"name": "Violet", "hex": "#8b5cf6", "dark": "#271454", "light": "#c4b5fd"},
    {"name": "Cyan", "hex": "#06b6d4", "dark": "#063742", "light": "#67e8f9"},
    {"name": "Crimson", "hex": "#ef4444", "dark": "#4a0e0e", "light": "#fca5a5"},
]


def generate_studio_alias(user_id: str, index_1based: int) -> dict[str, Any]:
    n_words = len(STUDIO_CODENAMES)
    tier = (index_1based - 1) // n_words
    word_idx = (index_1based - 1) % n_words
    suffix = ROMAN_TIERS[tier] if tier < len(ROMAN_TIERS) else f" {tier + 1}"
    base_name = f"{STUDIO_CODENAMES[word_idx]}{suffix}"
    palette = MOOD_PALETTES[(index_1based - 1) % len(MOOD_PALETTES)]
    return {
        "alias": base_name,
        "catalog_code": f"LP-{index_1based:02d}",
        "palette": palette,
        "anon_hash": hashlib.sha256(str(user_id).encode("utf-8")).hexdigest()[:6].upper(),
    }


def classify_archetype(peak_hour: int, diversity_ratio: float) -> dict[str, str]:
    if peak_hour >= 22 or peak_hour <= 4:
        t_trait, t_group, ghost = "Gece Dinleyicisi", "gece", "GECE AKIŞI"
    elif 5 <= peak_hour <= 11:
        t_trait, t_group, ghost = "Sabah Ritmi", "gunduz", "SABAH RİTMİ"
    elif 12 <= peak_hour <= 17:
        t_trait, t_group, ghost = "Gündüz Akışı", "gunduz", "GÜN ORTASI"
    else:
        t_trait, t_group, ghost = "Akşam Seansı", "aksam", "AKŞAM SEANSI"

    if diversity_ratio >= 0.35:
        e_trait, e_group = "Tür Kaşifi", "kasif"
    elif diversity_ratio >= 0.18:
        e_trait, e_group = "Dengeli Koleksiyoner", "dengeli"
    else:
        e_trait, e_group = "Sadık Dinleyici", "sadik"

    return {
        "time_trait": t_trait,
        "time_group": t_group,
        "explore_trait": e_trait,
        "explore_group": e_group,
        "label": f"{t_trait} · {e_trait}",
        "ghost_phrase": ghost,
    }


def build_listener_profile(
    df: pd.DataFrame, sessions_df: pd.DataFrame
) -> dict[str, Any]:
    total_plays = int(len(df))
    unique_artists = int(df["artist_name"].nunique()) if total_plays else 0
    total_sessions = int(len(sessions_df))
    mean_tracks = (
        round(float(sessions_df["track_count"].mean()), 1)
        if total_sessions and "track_count" in sessions_df.columns
        else 0.0
    )
    diversity_ratio = round(unique_artists / max(1, total_plays), 3)

    hourly = (
        df["hour"].value_counts().reindex(range(24), fill_value=0).astype(int).tolist()
        if total_plays and "hour" in df.columns
        else [0] * 24
    )
    peak_hour = int(pd.Series(hourly).idxmax()) if total_plays else 0
    night_plays = sum(hourly[h] for h in [22, 23, 0, 1, 2, 3, 4])
    night_ratio = round(night_plays / max(1, total_plays), 3)
    weekend_ratio = (
        round(float(df["is_weekend"].mean()), 3)
        if total_plays and "is_weekend" in df.columns
        else 0.0
    )

    if total_plays and "day_of_week" in df.columns:
        day_vc = df["day_of_week"].value_counts().reindex(DAY_ORDER, fill_value=0)
        peak_day_idx = int(day_vc.values.argmax())
    else:
        peak_day_idx = 0

    top_artists_vc = (
        df["artist_name"].value_counts().head(6)
        if total_plays
        else pd.Series(dtype=int)
    )
    top_artists = [
        {
            "name": str(name),
            "plays": int(cnt),
            "pct": round(int(cnt) / max(1, total_plays) * 100.0, 1),
        }
        for name, cnt in top_artists_vc.items()
    ]

    top_tracks: list[dict[str, Any]] = []
    if total_plays and {"track_name", "artist_name"}.issubset(df.columns):
        t_vc = (
            df.groupby(["track_name", "artist_name"])
            .size()
            .sort_values(ascending=False)
            .head(5)
        )
        for (trk, art), cnt in t_vc.items():
            top_tracks.append({"track": str(trk), "artist": str(art), "plays": int(cnt)})

    dominant_genre = "Alternatif"
    if total_plays and "primary_genre" in df.columns:
        gs = df["primary_genre"].dropna().astype(str)
        gs = gs[~gs.str.lower().isin(["unknown", "bilinmiyor", ""])]
        if not gs.empty:
            dominant_genre = str(gs.mode().iloc[0])

    return {
        "plays": total_plays,
        "sessions": total_sessions,
        "unique_artists": unique_artists,
        "mean_tracks": mean_tracks,
        "diversity_ratio": diversity_ratio,
        "night_ratio": night_ratio,
        "weekend_ratio": weekend_ratio,
        "peak_hour": peak_hour,
        "peak_day": DAY_FULL_TR[peak_day_idx],
        "hourly": hourly,
        "top_artists": top_artists,
        "top_tracks": top_tracks,
        "dominant_genre": dominant_genre,
    }


def load_ai_profiles(ai_profiles_path: Path | None) -> dict[str, dict[str, Any]]:
    if ai_profiles_path is None or not ai_profiles_path.exists():
        return {}
    try:
        raw = json.loads(ai_profiles_path.read_text(encoding="utf-8"))
        profs = raw.get("profiles")
        if isinstance(profs, dict):
            return profs
    except Exception:
        pass
    return {}


def build_fallback_ai_profile(
    alias: str, arch: dict[str, str], prof: dict[str, Any], top_artist: str
) -> dict[str, Any]:
    peak_str = f"{int(prof['peak_hour']):02d}:00"
    night_pct = round(float(prof["night_ratio"]) * 100, 1)
    div_pct = round(float(prof["diversity_ratio"]) * 100, 1)
    return {
        "persona_title": arch["label"],
        "vibe_tag": prof["dominant_genre"],
        "summary": (
            f"{alias} en çok {peak_str} sularında ve {prof['peak_day']} günleri dinliyor; "
            f"{top_artist} ekseninde oturum başına ortalama {prof['mean_tracks']} parça akışıyla "
            f"kendine özgü bir ritim kuruyor."
        ),
        "highlights": [
            f"Zirve dinleme saati {peak_str}, gece kuşağı payı %{night_pct}.",
            f"{prof['unique_artists']} farklı sanatçıyla %{div_pct} keşif çeşitliliği.",
            f"Toplam {prof['sessions']} oturumda {prof['plays']} kayıtlı dinleme.",
        ],
        "recommended_mood": f"{arch['time_trait']} Seçkisi",
        "source": "yerel-ozet",
    }


def build_payload(
    history_path: Path,
    sessions_path: Path,
    ai_profiles_path: Path | None = None,
) -> dict[str, Any]:
    df = pd.read_parquet(history_path)
    sessions_df = pd.read_parquet(sessions_path)
    ai_profiles_map = load_ai_profiles(ai_profiles_path)

    if "played_at" in df.columns:
        df["played_at"] = pd.to_datetime(df["played_at"], utc=True, errors="coerce")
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
    items: list[dict[str, Any]] = []

    for idx, uid in enumerate(sorted_uids, start=1):
        u_df = df[df["user_id"].astype(str) == uid]
        u_sf = sessions_df[sessions_df["user_id"].astype(str) == uid]
        prof = build_listener_profile(u_df, u_sf)
        alias_info = generate_studio_alias(uid, idx)
        arch = classify_archetype(prof["peak_hour"], prof["diversity_ratio"])
        top_artist = prof["top_artists"][0]["name"] if prof["top_artists"] else "—"
        cat_code = alias_info["catalog_code"]
        ai_prof = ai_profiles_map.get(cat_code) or build_fallback_ai_profile(
            alias_info["alias"], arch, prof, top_artist
        )
        items.append(
            {
                "index": idx - 1,
                "catalog": cat_code,
                "alias": alias_info["alias"],
                "palette": alias_info["palette"],
                "archetype": arch["label"],
                "time_trait": arch["time_trait"],
                "time_group": arch["time_group"],
                "explore_trait": arch["explore_trait"],
                "explore_group": arch["explore_group"],
                "ghost": arch["ghost_phrase"],
                "top_artist": top_artist,
                "ai_profile": ai_prof,
                **prof,
            }
        )

    # Normalize DNA scores (0-100) across listeners
    if items:
        max_night = max(0.35, max(x["night_ratio"] for x in items))
        max_div = max(0.35, max(x["diversity_ratio"] for x in items))
        max_depth = max(8.0, max(x["mean_tracks"] for x in items))
        max_wknd = max(0.35, max(x["weekend_ratio"] for x in items))
        max_plays = max(100, max(x["plays"] for x in items))
        for x in items:
            x["dna"] = {
                "night": min(100, round(x["night_ratio"] / max_night * 100)),
                "diversity": min(100, round(x["diversity_ratio"] / max_div * 100)),
                "depth": min(100, round(x["mean_tracks"] / max_depth * 100)),
                "weekend": min(100, round(x["weekend_ratio"] / max_wknd * 100)),
                "energy": min(100, round(x["plays"] / max_plays * 100)),
            }

    return {
        "total_listeners": len(items),
        "total_plays": int(len(df)),
        "total_sessions": int(len(sessions_df)),
        "listeners": items,
    }


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>SOUNDPULSE — 3B Müzik Koleksiyonu</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Anton&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500&family=Syne:wght@700;800&display=swap" rel="stylesheet" />

  <style>
    :root {
      --bg: #070709;
      --accent: #10b981;
      --accent-dark: #063b2a;
      --accent-light: #6ee7b7;
      --ink: #f8fafc;
      --muted: rgba(248, 250, 252, 0.64);
      --faint: rgba(248, 250, 252, 0.22);
      --display: 'Anton', Impact, sans-serif;
      --syne: 'Syne', sans-serif;
      --sans: 'Inter', -apple-system, sans-serif;
      --mono: 'JetBrains Mono', monospace;
      --ease: cubic-bezier(0.22, 1, 0.36, 1);
    }

    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
    html { background: var(--bg); color: var(--ink); font-family: var(--sans); -webkit-font-smoothing: antialiased; }
    body { background: var(--bg); color: var(--ink); overflow-x: hidden; }

    /* Dynamic Color-Shifting Studio Spotlight Background (Ciko Energy exact mood!) */
    #studio-bg {
      position: fixed;
      inset: 0;
      z-index: 0;
      pointer-events: none;
      background:
        radial-gradient(ellipse 68% 62% at 50% 48%, var(--accent-dark) 0%, #070709 72%);
      transition: background 0.7s var(--ease);
    }
    #studio-bg::after {
      content: "";
      position: absolute;
      inset: 0;
      background: radial-gradient(circle at 50% 52%, var(--accent) 0%, transparent 56%);
      opacity: 0.22;
      transition: background 0.7s var(--ease), opacity 0.5s ease;
    }
    body.finale-glow #studio-bg::after {
      opacity: 0.52;
    }

    /* Fullscreen Fixed 3D WebGL Stage */
    #webgl-stage {
      position: fixed;
      inset: 0;
      width: 100vw;
      height: 100vh;
      z-index: 2;
      pointer-events: none;
    }

    /* ---------------- MINIMAL TOP NAV (Ciko Energy layout) ---------------- */
    header.hud-nav {
      position: fixed;
      top: 0;
      left: 0;
      right: 0;
      z-index: 50;
      display: grid;
      grid-template-columns: 1fr auto 1fr;
      align-items: center;
      padding: 22px clamp(20px, 4vw, 48px);
      pointer-events: none;
    }
    header.hud-nav > * { pointer-events: auto; }

    .nav-counter {
      font-family: var(--mono);
      font-size: 11px;
      letter-spacing: 0.14em;
      color: var(--muted);
    }
    .nav-counter strong { color: var(--ink); }

    .brand-logo {
      font-family: var(--syne);
      font-weight: 800;
      font-size: 20px;
      letter-spacing: 0.06em;
      font-style: italic;
      color: var(--ink);
      text-decoration: none;
      text-align: center;
      text-shadow: 0 2px 16px rgba(0, 0, 0, 0.6);
    }

    .nav-right {
      display: flex;
      justify-content: flex-end;
      align-items: center;
      gap: 12px;
    }
    .menu-btn {
      display: inline-flex;
      align-items: center;
      gap: 9px;
      padding: 9px 16px;
      background: rgba(12, 12, 16, 0.56);
      backdrop-filter: blur(12px);
      border: 1px solid rgba(255, 255, 255, 0.16);
      border-radius: 6px;
      color: var(--ink);
      font-family: var(--mono);
      font-size: 11px;
      letter-spacing: 0.12em;
      cursor: pointer;
      transition: border-color 0.2s ease, background 0.2s ease;
    }
    .menu-btn:hover { border-color: var(--accent-light); background: rgba(20, 20, 26, 0.85); }

    /* ---------------- STAGE 1: 3D CAROUSEL HERO (00:00 - 00:03) ---------------- */
    section.hero-carousel {
      position: relative;
      z-index: 10;
      height: 100vh;
      display: flex;
      flex-direction: column;
      justify-content: flex-end;
      align-items: center;
      padding-bottom: 44px;
    }

    .carousel-arrow {
      position: absolute;
      top: 47%;
      transform: translateY(-50%);
      width: 52px;
      height: 52px;
      border-radius: 50%;
      background: rgba(10, 10, 14, 0.45);
      backdrop-filter: blur(10px);
      border: 1px solid rgba(255, 255, 255, 0.18);
      color: var(--ink);
      font-size: 20px;
      cursor: pointer;
      display: grid;
      place-items: center;
      transition: all 0.22s var(--ease);
      z-index: 20;
    }
    .carousel-arrow:hover {
      border-color: var(--accent-light);
      background: rgba(255, 255, 255, 0.1);
      transform: translateY(-50%) scale(1.08);
    }
    .carousel-arrow.prev { left: clamp(18px, 18vw, 240px); }
    .carousel-arrow.next { right: clamp(18px, 18vw, 240px); }

    .hero-caption {
      text-align: center;
      position: relative;
      z-index: 15;
    }
    .hero-name {
      font-family: var(--display);
      font-size: clamp(38px, 5vw, 66px);
      letter-spacing: 0.04em;
      line-height: 0.96;
      text-transform: uppercase;
      color: var(--ink);
      text-shadow: 0 8px 32px rgba(0, 0, 0, 0.65);
    }
    .hero-sub {
      font-family: var(--mono);
      font-size: 12px;
      letter-spacing: 0.16em;
      text-transform: uppercase;
      color: var(--accent-light);
      margin-top: 8px;
    }
    .scroll-cue {
      margin-top: 18px;
      font-family: var(--mono);
      font-size: 10px;
      letter-spacing: 0.14em;
      text-transform: uppercase;
      color: var(--muted);
      opacity: 0.78;
      animation: bob 2.2s ease-in-out infinite;
    }
    @keyframes bob {
      0%, 100% { transform: translateY(0); }
      50% { transform: translateY(5px); }
    }

    /* ---------------- STAGE 2: SCROLLYTELLING BEATS (00:04 - 00:07) ---------------- */
    .story-section {
      position: relative;
      z-index: 10;
      min-height: 92vh;
      display: flex;
      align-items: center;
      padding: 80px clamp(24px, 7vw, 110px);
    }

    .story-card {
      width: min(440px, 100%);
      pointer-events: auto;
    }
    .story-bar {
      width: 48px;
      height: 3px;
      background: var(--accent);
      margin-bottom: 18px;
    }
    .story-kicker {
      font-family: var(--mono);
      font-size: 11px;
      letter-spacing: 0.16em;
      text-transform: uppercase;
      color: var(--accent-light);
      margin-bottom: 10px;
    }
    .story-title {
      font-family: var(--display);
      font-size: clamp(40px, 4.8vw, 64px);
      line-height: 0.98;
      letter-spacing: 0.02em;
      text-transform: uppercase;
      margin-bottom: 16px;
    }
    .story-text {
      font-size: 15px;
      line-height: 1.65;
      color: var(--muted);
      margin-bottom: 24px;
    }

    /* Clean Studio KPI Strip inside Beat 1 */
    .stat-row {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 16px;
      padding-top: 18px;
      border-top: 1px solid rgba(255, 255, 255, 0.12);
    }
    .stat-val {
      font-family: var(--display);
      font-size: 32px;
      line-height: 1;
      color: var(--ink);
    }
    .stat-lbl {
      font-family: var(--mono);
      font-size: 10px;
      letter-spacing: 0.1em;
      text-transform: uppercase;
      color: var(--muted);
      margin-top: 6px;
    }

    /* Gemini AI 'Bir Bakışta Dinleme Profili' Studio Card + Embedded Radar/Pulse inside Beat 1 */
    .ai-glance-box {
      margin-top: 22px;
      padding: 18px 20px;
      background: linear-gradient(145deg, rgba(16, 18, 28, 0.82), rgba(9, 9, 14, 0.76));
      backdrop-filter: blur(16px);
      border: 1px solid rgba(255, 255, 255, 0.14);
      border-left: 3px solid var(--accent-light);
      border-radius: 14px;
      box-shadow: 0 18px 42px rgba(0, 0, 0, 0.42);
      position: relative;
      overflow: hidden;
    }
    .ai-glance-box::after {
      content: "";
      position: absolute;
      inset: 0;
      background: radial-gradient(circle at 90% 10%, color-mix(in srgb, var(--accent) 18%, transparent), transparent 55%);
      pointer-events: none;
    }
    .ai-glance-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      flex-wrap: wrap;
      margin-bottom: 10px;
      position: relative;
      z-index: 1;
    }
    .ai-badge {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-family: var(--mono);
      font-size: 10px;
      letter-spacing: 0.11em;
      text-transform: uppercase;
      color: var(--accent-light);
      padding: 4px 10px;
      border-radius: 99px;
      background: rgba(255, 255, 255, 0.06);
      border: 1px solid rgba(255, 255, 255, 0.13);
    }
    .ai-vibe {
      font-family: var(--mono);
      font-size: 10px;
      letter-spacing: 0.09em;
      text-transform: uppercase;
      color: var(--muted);
    }
    .ai-persona {
      font-family: var(--syne, var(--display));
      font-size: 20px;
      font-weight: 700;
      letter-spacing: 0.01em;
      color: var(--ink);
      margin-bottom: 7px;
      position: relative;
      z-index: 1;
    }
    .ai-summary {
      font-size: 13.5px;
      line-height: 1.62;
      color: rgba(255, 255, 255, 0.88);
      margin-bottom: 14px;
      position: relative;
      z-index: 1;
    }
    .ai-highlights {
      list-style: none;
      padding: 0;
      margin: 0 0 14px 0;
      display: flex;
      flex-direction: column;
      gap: 8px;
      position: relative;
      z-index: 1;
    }
    .ai-highlights li {
      position: relative;
      padding-left: 15px;
      font-size: 13px;
      line-height: 1.5;
      color: rgba(255, 255, 255, 0.8);
    }
    .ai-highlights li::before {
      content: "✦";
      position: absolute;
      left: 0;
      top: 0;
      color: var(--accent-light);
      font-size: 10px;
    }
    .ai-mood-bar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      padding-top: 11px;
      border-top: 1px solid rgba(255, 255, 255, 0.1);
      position: relative;
      z-index: 1;
    }
    .ai-mood-label {
      font-family: var(--mono);
      font-size: 11px;
      color: var(--accent-light);
      letter-spacing: 0.04em;
    }
    .ai-3d-tag {
      font-family: var(--mono);
      font-size: 10px;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: rgba(255, 255, 255, 0.48);
    }

    /* Clean 24-Hour Minimalist Waveform Bars inside Beat 2 */
    .hour-wave {
      display: grid;
      grid-template-columns: repeat(24, 1fr);
      gap: 4px;
      height: 96px;
      align-items: end;
      padding: 12px 14px;
      background: rgba(8, 8, 12, 0.56);
      backdrop-filter: blur(12px);
      border: 1px solid rgba(255, 255, 255, 0.1);
      border-radius: 10px;
    }
    .hw-bar {
      width: 100%;
      border-radius: 2px;
      background: rgba(255, 255, 255, 0.22);
      transition: height 0.4s var(--ease), background 0.3s ease;
    }
    .hw-bar.peak {
      background: var(--accent-light);
      box-shadow: 0 0 12px var(--accent);
    }
    .hour-ticks {
      display: flex;
      justify-content: space-between;
      font-family: var(--mono);
      font-size: 10px;
      color: var(--muted);
      margin-top: 8px;
    }

    /* Clean Artist & Track Rows inside Beat 3 */
    .rank-list {
      display: flex;
      flex-direction: column;
      gap: 10px;
    }
    .rank-row {
      display: flex;
      flex-direction: column;
      gap: 5px;
    }
    .rank-top {
      display: flex;
      justify-content: space-between;
      font-size: 14px;
      font-weight: 500;
    }
    .rank-top span {
      font-family: var(--mono);
      font-size: 12px;
      color: var(--accent-light);
    }
    .rank-track {
      height: 4px;
      width: 100%;
      background: rgba(255, 255, 255, 0.1);
      border-radius: 99px;
      overflow: hidden;
    }
    .rank-fill {
      height: 100%;
      background: var(--accent);
      border-radius: 99px;
    }

    /* Clean DNA Meters inside Beat 4 */
    .dna-grid {
      display: flex;
      flex-direction: column;
      gap: 13px;
    }
    .dna-row { display: flex; flex-direction: column; gap: 5px; }
    .dna-head {
      display: flex;
      justify-content: space-between;
      font-family: var(--mono);
      font-size: 11px;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--muted);
    }
    .dna-head strong { color: var(--ink); }
    .dna-bar {
      height: 5px;
      background: rgba(255, 255, 255, 0.1);
      border-radius: 99px;
      overflow: hidden;
    }
    .dna-fill {
      height: 100%;
      background: linear-gradient(90deg, var(--accent), var(--accent-light));
      border-radius: 99px;
    }

    /* Subtle clickable dock badge right beneath the shrunken 3D Cassette in bottom-right */
    #cassette-dock-btn {
      position: fixed;
      right: 26px;
      bottom: 22px;
      z-index: 35;
      display: inline-flex;
      align-items: center;
      gap: 7px;
      padding: 8px 14px;
      border-radius: 999px;
      border: 1px solid rgba(255, 255, 255, 0.22);
      background: rgba(10, 11, 16, 0.72);
      backdrop-filter: blur(12px);
      color: var(--accent-light);
      font-family: var(--mono);
      font-size: 10.5px;
      letter-spacing: 0.09em;
      text-transform: uppercase;
      cursor: pointer;
      opacity: 0;
      pointer-events: none;
      transform: translateY(14px) scale(0.92);
      transition: opacity 0.35s ease, transform 0.35s ease, background 0.2s ease, border-color 0.2s ease;
      box-shadow: 0 10px 28px rgba(0, 0, 0, 0.45);
    }
    #cassette-dock-btn.visible {
      opacity: 1;
      pointer-events: auto;
      transform: translateY(0) scale(1);
    }
    #cassette-dock-btn:hover {
      background: var(--accent);
      border-color: var(--accent);
      color: #050507;
    }

    /* ---------------- STAGE 3: GIANT GHOST TYPOGRAPHY FINALE (00:08) ---------------- */
    section.finale-section {
      position: relative;
      z-index: 10;
      min-height: 100vh;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      text-align: center;
      padding: 60px 24px;
      overflow: hidden;
    }
    .ghost-word {
      font-family: var(--display);
      font-size: clamp(72px, 16vw, 240px);
      line-height: 0.88;
      letter-spacing: 0.02em;
      text-transform: uppercase;
      color: rgba(255, 255, 255, 0.16);
      user-select: none;
      pointer-events: none;
      white-space: nowrap;
    }
    .finale-actions {
      position: relative;
      z-index: 15;
      margin-top: 34vh;
      display: flex;
      gap: 14px;
      flex-wrap: wrap;
      justify-content: center;
    }
    .cta-solid {
      padding: 14px 28px;
      background: var(--ink);
      color: #070709;
      border: none;
      border-radius: 999px;
      font-family: var(--mono);
      font-size: 12px;
      font-weight: 600;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      cursor: pointer;
      transition: transform 0.2s ease, background 0.2s ease;
    }
    .cta-solid:hover { background: var(--accent-light); transform: translateY(-2px); }
    .cta-outline {
      padding: 14px 26px;
      background: rgba(10, 10, 14, 0.5);
      backdrop-filter: blur(10px);
      color: var(--ink);
      border: 1px solid rgba(255, 255, 255, 0.28);
      border-radius: 999px;
      font-family: var(--mono);
      font-size: 12px;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      cursor: pointer;
      transition: border-color 0.2s ease;
    }
    .cta-outline:hover { border-color: var(--ink); }

    /* ---------------- FULLSCREEN MENU OVERLAY (Listener Directory) ---------------- */
    #menu-overlay {
      position: fixed;
      inset: 0;
      z-index: 100;
      background: rgba(7, 7, 10, 0.96);
      backdrop-filter: blur(24px);
      opacity: 0;
      pointer-events: none;
      transition: opacity 0.3s var(--ease);
      display: flex;
      flex-direction: column;
      padding: 28px clamp(20px, 5vw, 64px);
    }
    #menu-overlay.open { opacity: 1; pointer-events: auto; }

    .mo-head {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding-bottom: 20px;
      border-bottom: 1px solid rgba(255, 255, 255, 0.1);
    }
    .mo-title {
      font-family: var(--display);
      font-size: 32px;
      letter-spacing: 0.04em;
      text-transform: uppercase;
    }
    .mo-controls {
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
      align-items: center;
      padding: 18px 0;
    }
    .mo-search {
      flex: 1;
      min-width: 240px;
      padding: 12px 16px;
      background: rgba(255, 255, 255, 0.05);
      border: 1px solid rgba(255, 255, 255, 0.14);
      border-radius: 8px;
      color: var(--ink);
      font-size: 14px;
      outline: none;
    }
    .mo-search:focus { border-color: var(--accent-light); }

    .mo-grid {
      flex: 1;
      overflow-y: auto;
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(230px, 1fr));
      gap: 12px;
      padding: 6px 0 24px;
    }
    .mo-card {
      text-align: left;
      padding: 16px;
      background: rgba(255, 255, 255, 0.03);
      border: 1px solid rgba(255, 255, 255, 0.09);
      border-radius: 10px;
      color: var(--ink);
      cursor: pointer;
      transition: all 0.2s var(--ease);
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .mo-card:hover {
      background: rgba(255, 255, 255, 0.07);
      transform: translateY(-2px);
    }
    .mo-card.active { border-color: var(--accent-light); background: rgba(255, 255, 255, 0.09); }
    .mc-top { display: flex; justify-content: space-between; align-items: center; }
    .mc-code { font-family: var(--mono); font-size: 11px; color: var(--muted); }
    .mc-dot { width: 10px; height: 10px; border-radius: 50%; }
    .mc-name { font-family: var(--display); font-size: 24px; letter-spacing: 0.03em; text-transform: uppercase; line-height: 1.05; }
    .mc-sub { font-size: 12px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

    @media (max-width: 900px) {
      .carousel-arrow.prev { left: 14px; }
      .carousel-arrow.next { right: 14px; }
      .story-section { align-items: flex-end; padding-bottom: 48px; }
    }
  </style>
</head>
<body>
  <div id="studio-bg"></div>
  <canvas id="webgl-stage"></canvas>

  <!-- Minimal Studio Nav -->
  <header class="hud-nav">
    <div class="nav-counter"><strong id="nav-idx">01</strong> / <span id="nav-tot">25</span></div>
    <a href="#top" class="brand-logo">SOUNDPULSE</a>
    <div class="nav-right">
      <button class="menu-btn" id="open-menu-btn" type="button">≡ MENU</button>
    </div>
  </header>

  <!-- STAGE 1: 3D Floating Vinyl Carousel -->
  <section class="hero-carousel" id="top">
    <button class="carousel-arrow prev" id="btn-prev" type="button" aria-label="Önceki">‹</button>
    <button class="carousel-arrow next" id="btn-next" type="button" aria-label="Sonraki">›</button>

    <div class="hero-caption">
      <h1 class="hero-name" id="hero-name">NOCTURNE</h1>
      <div class="hero-sub" id="hero-sub">GECE DİNLEYİCİSİ · TÜR KAŞİFİ</div>
      <div class="scroll-cue">İNCELEMEK İÇİN AŞAĞI KAYDIR ↓</div>
    </div>
  </section>

  <!-- STAGE 2: Scrollytelling Beats -->
  <section class="story-section" id="beat-1">
    <div class="story-card">
      <div class="story-bar"></div>
      <div class="story-kicker" id="b1-kicker">LP-01 · PROFİL ÖZETİ</div>
      <h2 class="story-title" id="b1-title">NOCTURNE</h2>
      <p class="story-text" id="b1-text"></p>
      <div class="stat-row">
        <div>
          <div class="stat-val" id="b1-plays">—</div>
          <div class="stat-lbl">Çalma</div>
        </div>
        <div>
          <div class="stat-val" id="b1-artists">—</div>
          <div class="stat-lbl">Sanatçı</div>
        </div>
        <div>
          <div class="stat-val" id="b1-sessions">—</div>
          <div class="stat-lbl">Oturum</div>
        </div>
      </div>

      <div class="ai-glance-box" id="ai-glance-box">
        <div class="ai-glance-head">
          <span class="ai-badge" id="ai-source-badge">✦ GEMINI AI · BİR BAKIŞTA PROFİL</span>
          <span class="ai-vibe" id="ai-vibe-tag">—</span>
        </div>
        <div class="ai-persona" id="ai-persona-title">—</div>
        <p class="ai-summary" id="ai-summary-text"></p>
        <ul class="ai-highlights" id="ai-highlights-list"></ul>
        <div class="ai-mood-bar">
          <span class="ai-mood-label" id="ai-mood-text">✦ —</span>
          <span class="ai-3d-tag" id="ai-3d-tag">3B KRİSTAL HEYKEL AKTİF</span>
        </div>
      </div>
    </div>
  </section>

  <section class="story-section" id="beat-2">
    <div class="story-card">
      <div class="story-bar"></div>
      <div class="story-kicker" id="b2-kicker">24 SAATLİK DİNLEME RİTMİ</div>
      <h2 class="story-title" id="b2-title">ZİRVE 23:00</h2>
      <p class="story-text" id="b2-text"></p>
      <div class="hour-wave" id="b2-wave"></div>
      <div class="hour-ticks">
        <span>00:00</span><span>06:00</span><span>12:00</span><span>18:00</span><span>23:00</span>
      </div>
    </div>
  </section>

  <section class="story-section" id="beat-3">
    <div class="story-card">
      <div class="story-bar"></div>
      <div class="story-kicker">EN ÇOK DÖNEN SANATÇILAR</div>
      <h2 class="story-title" id="b3-title">FAVORİ SAHNE</h2>
      <p class="story-text" id="b3-text"></p>
      <div class="rank-list" id="b3-artists"></div>
    </div>
  </section>

  <section class="story-section" id="beat-4">
    <div class="story-card">
      <div class="story-bar"></div>
      <div class="story-kicker">SES DNA'SI</div>
      <h2 class="story-title">DİNLEME İMZASI</h2>
      <p class="story-text" id="b4-text"></p>
      <div class="dna-grid" id="b4-dna"></div>
    </div>
  </section>

  <!-- STAGE 3: Giant Ghost Typography Finale -->
  <section class="finale-section" id="finale">
    <div class="ghost-word" id="finale-ghost">GECE AKIŞI</div>
    <div class="finale-actions">
      <button class="cta-solid" id="btn-next-profile" type="button">Sonraki Dinleyiciye Geç →</button>
      <button class="cta-outline" id="btn-back-top" type="button">Vitrine Dön ↑</button>
    </div>
  </section>

  <!-- Clickable Mini 3D Cassette Dock trigger (jumps straight back to Gemini AI section) -->
  <button id="cassette-dock-btn" type="button" title="Gemini AI özetine dön">✦ AI KASET · ÖZETE DÖN ↑</button>

  <!-- Fullscreen MENU Overlay -->
  <div id="menu-overlay">
    <div class="mo-head">
      <div class="mo-title" id="mo-title">DİNLEYİCİ VİTRİNİ</div>
      <button class="menu-btn" id="close-menu-btn" type="button">✕ KAPAT</button>
    </div>
    <div class="mo-controls">
      <input class="mo-search" id="mo-search" type="text" placeholder="Kod adı, tarz veya favori sanatçı ara..." />
    </div>
    <div class="mo-grid" id="mo-grid"></div>
  </div>

  <!-- Verified UMD Libraries (100% file:// safe) -->
  <script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
  <script src="https://cdnjs.cloudflare.com/ajax/libs/gsap/3.12.5/gsap.min.js"></script>
  <script src="https://cdnjs.cloudflare.com/ajax/libs/gsap/3.12.5/ScrollTrigger.min.js"></script>

  <script>
    const DATA = __DASHBOARD_JSON__;
    const LISTENERS = DATA.listeners;
    let activeIdx = 0;
    let scrollProgress = 0; // 0 = carousel hero, 0.15..1 = focused scrollytelling

    const fmt = (n) => Number(n || 0).toLocaleString("tr-TR");
    const esc = (s) =>
      String(s ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");

    // =========================================================================
    // 1. PROCEDURAL HIGH-RES 1024x1024 STUDIO VINYL SLEEVE & DISC TEXTURES
    // =========================================================================
    const textureCache = {};

    function createSleeveTexture(listener) {
      if (textureCache[listener.catalog]) return textureCache[listener.catalog];
      const c = document.createElement("canvas");
      c.width = 512;
      c.height = 512;
      const ctx = c.getContext("2d");

      // Matte studio sleeve base with subtle accent gradient
      const bgGrad = ctx.createLinearGradient(0, 0, 512, 512);
      bgGrad.addColorStop(0, "#141418");
      bgGrad.addColorStop(0.65, "#0b0b0e");
      bgGrad.addColorStop(1, listener.palette.dark);
      ctx.fillStyle = bgGrad;
      ctx.fillRect(0, 0, 512, 512);

      // Bold accent diagonal glow
      const rad = ctx.createRadialGradient(360, 140, 20, 360, 140, 340);
      rad.addColorStop(0, listener.palette.hex);
      rad.addColorStop(1, "rgba(0,0,0,0)");
      ctx.globalAlpha = 0.42;
      ctx.fillStyle = rad;
      ctx.fillRect(0, 0, 512, 512);
      ctx.globalAlpha = 1.0;

      // Swiss-style hairline frame
      ctx.strokeStyle = "rgba(255,255,255,0.16)";
      ctx.lineWidth = 2;
      ctx.strokeRect(24, 24, 464, 464);

      // Top metadata
      ctx.fillStyle = listener.palette.light;
      ctx.font = "600 18px monospace";
      ctx.fillText(`SOUNDPULSE // ${listener.catalog}`, 44, 64);

      ctx.fillStyle = "rgba(255,255,255,0.55)";
      ctx.font = "500 15px monospace";
      ctx.fillText(listener.dominant_genre.toUpperCase().slice(0, 18), 44, 92);

      // Giant vertical/bold graphic emblem
      ctx.fillStyle = "#ffffff";
      ctx.font = "900 72px Impact, sans-serif";
      ctx.fillText(listener.alias.toUpperCase(), 42, 236);

      // Accent rule
      ctx.fillStyle = listener.palette.hex;
      ctx.fillRect(44, 256, 120, 6);

      // Real 24-hour soundwave printed right on the album jacket!
      const maxH = Math.max(1, ...listener.hourly);
      const barW = 14;
      const gap = 3.5;
      for (let h = 0; h < 24; h++) {
        const bh = Math.max(8, (listener.hourly[h] / maxH) * 92);
        ctx.fillStyle = h === listener.peak_hour ? listener.palette.light : "rgba(255,255,255,0.28)";
        ctx.fillRect(44 + h * (barW + gap), 392 - bh, barW, bh);
      }

      // Bottom artist signature
      ctx.fillStyle = "rgba(255,255,255,0.55)";
      ctx.font = "500 14px monospace";
      ctx.fillText("TOP ARTIST", 44, 434);
      ctx.fillStyle = "#ffffff";
      ctx.font = "700 22px sans-serif";
      ctx.fillText(listener.top_artist.slice(0, 24), 44, 464);

      const tex = new THREE.CanvasTexture(c);
      tex.anisotropy = 4;
      textureCache[listener.catalog] = tex;
      return tex;
    }

    function createVinylTexture(accentHex) {
      const c = document.createElement("canvas");
      c.width = 512;
      c.height = 512;
      const ctx = c.getContext("2d");
      const cx = 256, cy = 256;

      ctx.fillStyle = "#0a0a0c";
      ctx.beginPath();
      ctx.arc(cx, cy, 252, 0, Math.PI * 2);
      ctx.fill();

      // Concentric vinyl grooves
      for (let r = 92; r < 246; r += 4) {
        ctx.strokeStyle = r % 16 === 0 ? "rgba(255,255,255,0.12)" : "rgba(255,255,255,0.04)";
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.arc(cx, cy, r, 0, Math.PI * 2);
        ctx.stroke();
      }

      // Specular sheen wedges
      const sheen = ctx.createLinearGradient(0, 0, 512, 512);
      sheen.addColorStop(0, "rgba(255,255,255,0.16)");
      sheen.addColorStop(0.5, "rgba(255,255,255,0)");
      sheen.addColorStop(1, "rgba(255,255,255,0.14)");
      ctx.fillStyle = sheen;
      ctx.beginPath();
      ctx.arc(cx, cy, 246, 0, Math.PI * 2);
      ctx.fill();

      // Colored center record label
      ctx.fillStyle = accentHex;
      ctx.beginPath();
      ctx.arc(cx, cy, 78, 0, Math.PI * 2);
      ctx.fill();

      ctx.fillStyle = "#08080a";
      ctx.beginPath();
      ctx.arc(cx, cy, 12, 0, Math.PI * 2);
      ctx.fill();

      return new THREE.CanvasTexture(c);
    }

    // =========================================================================
    // 2. THREE.JS 3B FLOATING VINYL CAROUSEL + PEDESTAL (Ciko Energy Engine!)
    // =========================================================================
    const S = {
      scene: null,
      camera: null,
      renderer: null,
      slots: [], // 7 physical 3D vinyl units (offsets -3..+3)
      pedestal: null,
      pedestalRing: null,
      spotLight: null,
      rimLight: null,
      mouseX: 0,
      mouseY: 0,
      slideOffset: 0, // smooth spring offset when switching cards
    };

    function createCassetteLabelTexture(listener, side = "A") {
      const c = document.createElement("canvas");
      c.width = 1024;
      c.height = 640;
      const ctx = c.getContext("2d");
      const ai = listener.ai_profile || {};
      const persona = String(ai.persona_title || listener.archetype || listener.alias).toUpperCase();
      const vibe = String(ai.vibe_tag || listener.dominant_genre || "").toUpperCase();
      const mood = String(ai.recommended_mood || listener.dominant_genre || "");

      // Smoked matte studio cassette shell base
      ctx.fillStyle = "#121318";
      ctx.fillRect(0, 0, 1024, 640);

      // Printed paper/vinyl cassette sticker area
      const lx = 58, ly = 44, lw = 908, lh = 436;
      const grad = ctx.createLinearGradient(lx, ly, lx + lw, ly + lh);
      grad.addColorStop(0, "#1c1e26");
      grad.addColorStop(1, listener.palette.dark);
      ctx.fillStyle = grad;
      ctx.fillRect(lx, ly, lw, lh);

      // Top colored studio stripe (classic Maxell / TDK inspired)
      ctx.fillStyle = listener.palette.hex;
      ctx.fillRect(lx, ly, lw, 68);
      ctx.fillStyle = listener.palette.light;
      ctx.fillRect(lx, ly + 68, lw, 6);

      // Top header text on stripe
      ctx.fillStyle = "#06070a";
      ctx.font = "800 28px monospace";
      ctx.fillText(`SOUNDPULSE // ${listener.catalog}`, lx + 26, ly + 44);
      ctx.font = "700 22px monospace";
      const sideBadge = side === "A" ? "SIDE A · GEMINI AI MIXTAPE" : "SIDE B · TOP ARTISTS & DNA";
      ctx.fillText(sideBadge, lx + lw - 390, ly + 43);

      if (side === "A") {
        // Gemini AI Persona Title right on the cassette label!
        ctx.fillStyle = "#ffffff";
        ctx.font = "800 44px sans-serif";
        ctx.fillText(persona.slice(0, 28), lx + 28, ly + 132);

        // Vibe + Top Artist subtitle
        ctx.fillStyle = listener.palette.light;
        ctx.font = "600 21px monospace";
        ctx.fillText(`${vibe.slice(0, 24)}  //  TOP: ${listener.top_artist.slice(0, 22).toUpperCase()}`, lx + 28, ly + 168);

        // Dark recessed tape window frame in center (where real 3D reels spin!)
        ctx.fillStyle = "#07080c";
        ctx.fillRect(lx + 150, ly + 194, lw - 300, 134);
        ctx.strokeStyle = "rgba(255,255,255,0.22)";
        ctx.lineWidth = 3;
        ctx.strokeRect(lx + 150, ly + 194, lw - 300, 134);

        // Side A big letter on left of window
        ctx.fillStyle = "rgba(255,255,255,0.9)";
        ctx.font = "900 54px sans-serif";
        ctx.fillText("A", lx + 54, ly + 278);

        // Peak hour badge on right of window
        ctx.fillStyle = "rgba(255,255,255,0.65)";
        ctx.font = "600 18px monospace";
        ctx.fillText("ZİRVE", lx + lw - 118, ly + 245);
        ctx.fillStyle = listener.palette.light;
        ctx.font = "800 28px monospace";
        ctx.fillText(`${String(listener.peak_hour).padStart(2, "0")}:00`, lx + lw - 126, ly + 282);

        // Bottom strip: Mood + mini 24h waveform
        ctx.fillStyle = "rgba(255,255,255,0.82)";
        ctx.font = "600 20px sans-serif";
        ctx.fillText(`✦ ${mood.slice(0, 34)}`, lx + 28, ly + 392);

        // Mini 24-hour bars on bottom right of label
        const maxH = Math.max(1, ...listener.hourly);
        const bx0 = lx + lw - 270;
        for (let h = 0; h < 24; h++) {
          const bh = Math.max(5, (listener.hourly[h] / maxH) * 44);
          ctx.fillStyle = h === listener.peak_hour ? listener.palette.light : "rgba(255,255,255,0.34)";
          ctx.fillRect(bx0 + h * 10, ly + 404 - bh, 6, bh);
        }
      } else {
        // SIDE B: Flipped view with Gemini summary mood + top artists + real stats!
        ctx.fillStyle = "#ffffff";
        ctx.font = "800 34px sans-serif";
        ctx.fillText(`${listener.alias.toUpperCase()} — TRACKLIST`, lx + 28, ly + 126);

        ctx.fillStyle = listener.palette.light;
        ctx.font = "600 19px monospace";
        ctx.fillText(`${listener.plays} ÇALMA · ${listener.unique_artists} SANATÇI · ${listener.sessions} OTURUM`, lx + 28, ly + 160);

        // Top 4 artists printed like a real mixtape J-card
        const arts = (listener.top_artists || []).slice(0, 4);
        arts.forEach((a, i) => {
          const yy = ly + 214 + i * 44;
          ctx.fillStyle = "rgba(255,255,255,0.45)";
          ctx.font = "700 20px monospace";
          ctx.fillText(`0${i + 1}`, lx + 30, yy);
          ctx.fillStyle = "#ffffff";
          ctx.font = "600 24px sans-serif";
          ctx.fillText(String(a.name).slice(0, 28), lx + 74, yy);
          ctx.fillStyle = listener.palette.light;
          ctx.font = "600 20px monospace";
          ctx.fillText(`%${a.pct}`, lx + lw - 120, yy);
          ctx.fillStyle = "rgba(255,255,255,0.1)";
          ctx.fillRect(lx + 28, yy + 12, lw - 56, 1.5);
        });

        ctx.fillStyle = "rgba(255,255,255,0.72)";
        ctx.font = "600 19px monospace";
        ctx.fillText(`ATMOSFER: ${mood.slice(0, 42).toUpperCase()}`, lx + 28, ly + 410);
      }

      // Outer border of sticker
      ctx.strokeStyle = "rgba(255,255,255,0.22)";
      ctx.lineWidth = 2;
      ctx.strokeRect(lx, ly, lw, lh);

      // Subtle molded plastic texture lines at bottom
      ctx.fillStyle = "rgba(255,255,255,0.06)";
      ctx.fillRect(180, 515, 664, 96);

      const tex = new THREE.CanvasTexture(c);
      tex.anisotropy = 4;
      return tex;
    }

    function createVinylUnit() {
      const group = new THREE.Group();

      // 3D Album Jacket
      const jacketGeo = new THREE.BoxGeometry(2.05, 2.05, 0.08);
      const darkSide = new THREE.MeshStandardMaterial({ color: 0x111115, roughness: 0.6, metalness: 0.2 });
      const frontMat = new THREE.MeshStandardMaterial({ roughness: 0.35, metalness: 0.15 });
      const jacket = new THREE.Mesh(jacketGeo, [darkSide, darkSide, darkSide, darkSide, frontMat, frontMat]);
      group.add(jacket);

      // 3D Glossy Vinyl Disc peeking out to the right
      const discGeo = new THREE.CylinderGeometry(0.95, 0.95, 0.025, 48);
      const discMat = new THREE.MeshStandardMaterial({ roughness: 0.22, metalness: 0.55 });
      const disc = new THREE.Mesh(discGeo, discMat);
      disc.rotation.x = Math.PI / 2;
      disc.position.set(0.62, 0, -0.02);
      group.add(disc);

      group.userData = { jacket, frontMat, disc, discMat };
      return group;
    }

    function initThree() {
      if (typeof THREE === "undefined") return;
      const canvas = document.getElementById("webgl-stage");
      const w = window.innerWidth;
      const h = window.innerHeight;

      const scene = new THREE.Scene();
      const camera = new THREE.PerspectiveCamera(38, w / h, 0.1, 100);
      camera.position.set(0, 0.15, 7.6);

      const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
      renderer.setSize(w, h);
      renderer.outputEncoding = THREE.sRGBEncoding;

      // Studio lighting rig
      scene.add(new THREE.AmbientLight(0xffffff, 0.52));

      const keyLight = new THREE.DirectionalLight(0xffffff, 1.1);
      keyLight.position.set(2.5, 4.5, 6);
      scene.add(keyLight);

      const rimLight = new THREE.PointLight(0x10b981, 2.6, 18);
      rimLight.position.set(-3.2, 1.5, 3.5);
      scene.add(rimLight);

      const spotLight = new THREE.PointLight(0x10b981, 1.8, 16);
      spotLight.position.set(2.5, -2.5, 4.0);
      scene.add(spotLight);

      // Metallic Studio Pedestal under center sleeve (just like Ciko Energy!)
      const pedGroup = new THREE.Group();
      const pedBase = new THREE.Mesh(
        new THREE.CylinderGeometry(1.05, 1.22, 0.16, 48),
        new THREE.MeshStandardMaterial({ color: 0x16161b, roughness: 0.28, metalness: 0.85 })
      );
      pedGroup.add(pedBase);
      const pedRing = new THREE.Mesh(
        new THREE.TorusGeometry(1.08, 0.022, 12, 64),
        new THREE.MeshBasicMaterial({ color: 0x10b981, transparent: true, opacity: 0.75 })
      );
      pedRing.rotation.x = Math.PI / 2;
      pedRing.position.y = 0.08;
      pedGroup.add(pedRing);
      pedGroup.position.set(0, -1.58, 0.1);
      scene.add(pedGroup);

      // Create 7 carousel slots (offsets -3, -2, -1, 0, +1, +2, +3)
      for (let off = -3; off <= 3; off++) {
        const unit = createVinylUnit();
        unit.userData.slotOffset = off;
        scene.add(unit);
        S.slots.push(unit);
      }

      // 3D Interactive Retro Cassette Tape (Option 2 — Gemini AI Mixtape!)
      const cassetteGroup = new THREE.Group();

      // Main 3D cassette shell (realistic 100mm x 64mm x 12mm proportions -> 3.2 x 2.04 x 0.36)
      const shellEdgeMat = new THREE.MeshStandardMaterial({
        color: 0x161820,
        roughness: 0.34,
        metalness: 0.45,
      });
      const frontLabelMat = new THREE.MeshStandardMaterial({
        roughness: 0.42,
        metalness: 0.14,
      });
      const backLabelMat = new THREE.MeshStandardMaterial({
        roughness: 0.42,
        metalness: 0.14,
      });
      const shellBody = new THREE.Mesh(
        new THREE.BoxGeometry(3.2, 2.04, 0.34),
        [shellEdgeMat, shellEdgeMat, shellEdgeMat, shellEdgeMat, frontLabelMat, backLabelMat]
      );
      cassetteGroup.add(shellBody);

      // Raised trapezoidal bottom tape-head bridge (iconic cassette silhouette!)
      const bridgeMat = new THREE.MeshStandardMaterial({
        color: 0x1c1f28,
        roughness: 0.38,
        metalness: 0.52,
      });
      const bridge = new THREE.Mesh(new THREE.BoxGeometry(2.15, 0.44, 0.42), bridgeMat);
      bridge.position.set(0, -0.82, 0);
      cassetteGroup.add(bridge);

      // Exposed bronze magnetic tape strip along bottom edge
      const tapeStripMat = new THREE.MeshStandardMaterial({
        color: 0x3b2618,
        roughness: 0.2,
        metalness: 0.72,
      });
      const tapeStrip = new THREE.Mesh(new THREE.BoxGeometry(1.75, 0.08, 0.43), tapeStripMat);
      tapeStrip.position.set(0, -1.0, 0);
      cassetteGroup.add(tapeStrip);

      // 4 metallic corner screws (front & back)
      const screwMat = new THREE.MeshStandardMaterial({ color: 0xb8bec9, metalness: 0.92, roughness: 0.22 });
      const screwGeo = new THREE.CylinderGeometry(0.055, 0.055, 0.37, 16);
      [[-1.44, 0.86], [1.44, 0.86], [-1.44, -0.86], [1.44, -0.86], [0, -0.86]].forEach(([sx, sy]) => {
        const sc = new THREE.Mesh(screwGeo, screwMat);
        sc.rotation.x = Math.PI / 2;
        sc.position.set(sx, sy, 0);
        cassetteGroup.add(sc);
      });

      // Capstan alignment holes on bottom bridge
      const holeMat = new THREE.MeshBasicMaterial({ color: 0x050507 });
      [[-0.62, -0.84], [0.62, -0.84]].forEach(([hx, hy]) => {
        const hole = new THREE.Mesh(new THREE.CylinderGeometry(0.085, 0.085, 0.44, 20), holeMat);
        hole.rotation.x = Math.PI / 2;
        hole.position.set(hx, hy, 0);
        cassetteGroup.add(hole);
      });

      // Recessed center acrylic window frame
      const winFrameMat = new THREE.MeshStandardMaterial({
        color: 0x090a0f,
        roughness: 0.12,
        metalness: 0.8,
        transparent: true,
        opacity: 0.72,
      });
      const winGlass = new THREE.Mesh(new THREE.BoxGeometry(1.62, 0.54, 0.38), winFrameMat);
      winGlass.position.set(0, 0.04, 0);
      cassetteGroup.add(winGlass);

      // Build two realistic 3D toothed spinning tape reels (left & right!)
      function makeTapeReel(xPos, tapeRadius) {
        const rGroup = new THREE.Group();
        rGroup.position.set(xPos, 0.04, 0);

        // Dark magnetic tape pancake wound around hub
        const pancake = new THREE.Mesh(
          new THREE.CylinderGeometry(tapeRadius, tapeRadius, 0.39, 36),
          new THREE.MeshStandardMaterial({ color: 0x1b120e, roughness: 0.35, metalness: 0.45 })
        );
        pancake.rotation.x = Math.PI / 2;
        rGroup.add(pancake);

        // White plastic toothed reel hub
        const hubMat = new THREE.MeshStandardMaterial({ color: 0xf1f5f9, roughness: 0.32, metalness: 0.15 });
        const hub = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.22, 0.41, 24), hubMat);
        hub.rotation.x = Math.PI / 2;
        rGroup.add(hub);

        // Dark center spindle hole
        const spindle = new THREE.Mesh(
          new THREE.CylinderGeometry(0.11, 0.11, 0.43, 18),
          new THREE.MeshBasicMaterial({ color: 0x050608 })
        );
        spindle.rotation.x = Math.PI / 2;
        rGroup.add(spindle);

        // 6 visible white inner teeth so rotation is unmistakably clear!
        const toothMat = new THREE.MeshBasicMaterial({ color: 0x10b981 });
        for (let k = 0; k < 6; k++) {
          const ang = (k / 6) * Math.PI * 2;
          const tooth = new THREE.Mesh(new THREE.BoxGeometry(0.045, 0.075, 0.435), toothMat);
          tooth.position.set(Math.cos(ang) * 0.155, Math.sin(ang) * 0.155, 0);
          tooth.rotation.z = ang;
          rGroup.add(tooth);
        }
        rGroup.userData = { pancake, toothMat };
        return rGroup;
      }

      const reelLeft = makeTapeReel(-0.56, 0.34);
      const reelRight = makeTapeReel(0.56, 0.27);
      cassetteGroup.add(reelLeft);
      cassetteGroup.add(reelRight);

      // Subtle glowing accent rim outline hugging the cassette edge
      const accentEdgeMat = new THREE.MeshBasicMaterial({
        color: 0x10b981,
        transparent: true,
        opacity: 0.48,
      });
      const topGlowBar = new THREE.Mesh(new THREE.BoxGeometry(3.22, 0.028, 0.36), accentEdgeMat);
      topGlowBar.position.set(0, 1.03, 0);
      cassetteGroup.add(topGlowBar);

      // Dedicated warm-white specular light so the cassette bevels & screws shine in 3D
      const cassetteSpot = new THREE.PointLight(0xffffff, 1.4, 14);
      cassetteSpot.position.set(1.8, 2.2, 4.2);
      scene.add(cassetteSpot);

      cassetteGroup.scale.setScalar(0.001);
      cassetteGroup.visible = false;
      scene.add(cassetteGroup);

      S.scene = scene;
      S.camera = camera;
      S.renderer = renderer;
      S.pedestal = pedGroup;
      S.pedestalRing = pedRing;
      S.spotLight = spotLight;
      S.rimLight = rimLight;
      S.cassetteGroup = cassetteGroup;
      S.frontLabelMat = frontLabelMat;
      S.backLabelMat = backLabelMat;
      S.reelLeft = reelLeft;
      S.reelRight = reelRight;
      S.accentEdgeMat = accentEdgeMat;
      S.cassetteSpot = cassetteSpot;
      S.dragRotY = -0.22;
      S.dragRotX = 0.08;
      S.isDragging = false;
      S.dragMoved = 0;
      S.lastPtrX = 0;
      S.lastPtrY = 0;
      S.fastForward = false;

      // Interactive 360-degree drag-to-rotate + click-to-fast-forward on the 3D Cassette!
      // When docked small in bottom-right, clicking jumps smoothly back to the Gemini AI section (#beat-1).
      window.addEventListener("pointerdown", (e) => {
        if (e.target.closest("button, input, a, #menu-overlay")) return;
        if (!S.cassetteGroup || !S.cassetteGroup.visible) return;
        if (S.cassetteDocked) {
          if (e.clientX > window.innerWidth * 0.72 && e.clientY > window.innerHeight * 0.65) {
            const b1 = document.getElementById("beat-1");
            if (b1) b1.scrollIntoView({ behavior: "smooth", block: "center" });
          }
          return;
        }
        if (e.clientX < window.innerWidth * 0.42) return;
        S.isDragging = true;
        S.dragMoved = 0;
        S.lastPtrX = e.clientX;
        S.lastPtrY = e.clientY;
        document.body.style.cursor = "grabbing";
      });
      window.addEventListener("pointermove", (e) => {
        if (!S.isDragging) return;
        const dx = e.clientX - S.lastPtrX;
        const dy = e.clientY - S.lastPtrY;
        S.lastPtrX = e.clientX;
        S.lastPtrY = e.clientY;
        S.dragMoved += Math.abs(dx) + Math.abs(dy);
        S.dragRotY += dx * 0.011;
        S.dragRotX = Math.max(-1.1, Math.min(1.1, S.dragRotX + dy * 0.009));
      });
      window.addEventListener("pointerup", () => {
        if (!S.isDragging) return;
        S.isDragging = false;
        document.body.style.cursor = "";
        // Short click on the cassette toggles Fast-Forward!
        if (S.dragMoved < 8) {
          S.fastForward = !S.fastForward;
          const tagEl = document.getElementById("ai-3d-tag");
          if (tagEl) {
            tagEl.textContent = S.fastForward
              ? "⏩ HIZLI SARILIYOR · TIKLA: NORMAL"
              : "SÜRÜKLE: 360° ÇEVİR · TIKLA: HIZLI SAR ⏩";
          }
        }
      });

      window.addEventListener("pointermove", (e) => {
        S.mouseX = (e.clientX / window.innerWidth - 0.5) * 2;
        S.mouseY = (e.clientY / window.innerHeight - 0.5) * 2;
      });
      window.addEventListener("resize", () => {
        camera.aspect = window.innerWidth / window.innerHeight;
        camera.updateProjectionMatrix();
        renderer.setSize(window.innerWidth, window.innerHeight);
      });

      const clock = new THREE.Clock();
      function animate() {
        requestAnimationFrame(animate);
        const t = clock.getElapsedTime();
        S.slideOffset += (0 - S.slideOffset) * 0.1;

        const focusAmt = Math.min(1, scrollProgress * 4.5); // 0 in hero -> 1 in story beats
        const finaleAmt = Math.max(0, (scrollProgress - 0.76) / 0.24);

        // Pedestal glides away smoothly when scrolling into story
        pedGroup.position.y = -1.58 - focusAmt * 2.8;
        pedGroup.rotation.y = t * 0.25;

        S.slots.forEach((unit) => {
          const off = unit.userData.slotOffset + S.slideOffset;
          const isCenter = unit.userData.slotOffset === 0;
          const { disc } = unit.userData;

          if (isCenter) {
            // Original 3D Vinyl stays active in Hero AND Beats 2-4 + Finale!
            // It only glides smoothly aside while viewing the Gemini AI Cassette in Beat 1.
            const storyX = 1.55 * focusAmt * (1 - finaleAmt);
            const hideForCassette = S.cassetteFocus || 0;
            const targetX = off * 2.4 + storyX + hideForCassette * 2.2;
            const targetY = 0.28 + Math.sin(t * 1.4) * 0.05 - focusAmt * 0.22 + hideForCassette * 3.8;
            const targetZ = 0.45 + focusAmt * 0.95 - finaleAmt * 0.35 - hideForCassette * 3.2;

            unit.position.x += (targetX - unit.position.x) * 0.11;
            unit.position.y += (targetY - unit.position.y) * 0.11;
            unit.position.z += (targetZ - unit.position.z) * 0.11;

            const targetRotY = -0.18 + focusAmt * -0.32 + Math.sin(scrollProgress * Math.PI * 2.2) * 0.38 + S.mouseX * 0.16;
            const targetRotX = 0.06 + S.mouseY * 0.09 + Math.cos(scrollProgress * Math.PI * 2) * 0.08;
            const targetRotZ = -0.05 + Math.sin(t * 0.9) * 0.025;

            unit.rotation.y += (targetRotY - unit.rotation.y) * 0.09;
            unit.rotation.x += (targetRotX - unit.rotation.x) * 0.09;
            unit.rotation.z += (targetRotZ - unit.rotation.z) * 0.09;

            disc.position.x = 0.56 + focusAmt * 0.38;
            disc.rotation.y = t * (0.9 + focusAmt * 1.2);
            const vinylScale = Math.max(0.01, (1.0 + focusAmt * 0.12) * (1 - hideForCassette * 0.85));
            unit.scale.setScalar(vinylScale);
            unit.visible = hideForCassette < 0.96;
          } else {
            // Neighboring 3D sleeves fan out in a curved studio arc & fly out on scroll
            const absOff = Math.abs(off);
            const sign = Math.sign(off);
            const spreadX = sign * (2.35 + (absOff - 1) * 1.85) + sign * focusAmt * 7.5;
            const arcZ = -0.95 - absOff * 0.85 - focusAmt * 3.0;
            const arcY = 0.22 - absOff * 0.08 + Math.sin(t * 1.1 + off) * 0.04;

            unit.position.x += (spreadX - unit.position.x) * 0.12;
            unit.position.y += (arcY - unit.position.y) * 0.12;
            unit.position.z += (arcZ - unit.position.z) * 0.12;

            unit.rotation.y = -sign * (0.36 + absOff * 0.12);
            unit.rotation.z = -sign * 0.07;
            unit.rotation.x = 0.04;
            disc.position.x = 0.24;
            disc.rotation.y = t * 0.3;
            const sc = Math.max(0.55, 0.86 - absOff * 0.1);
            unit.scale.setScalar(sc);
          }
        });

        // Compute exact DOM-driven focus for Beat 1 (Gemini AI section)
        const b1El = document.getElementById("beat-1");
        let targetCassetteFocus = 0;
        let isPastBeat1 = false;
        if (b1El) {
          const rect = b1El.getBoundingClientRect();
          const vh = window.innerHeight || 800;
          const b1Center = rect.top + rect.height * 0.5;
          const normDist = Math.abs(b1Center - vh * 0.5) / (vh * 0.72);
          targetCassetteFocus = Math.max(0, Math.min(1, 1 - normDist));
          isPastBeat1 = b1Center < vh * 0.18;
        }
        S.cassetteFocus = (S.cassetteFocus || 0) + (targetCassetteFocus - (S.cassetteFocus || 0)) * 0.12;
        const cf = S.cassetteFocus;
        const dockedAmt = isPastBeat1 ? Math.max(0, 1 - cf) : 0;
        S.cassetteDocked = dockedAmt > 0.55;

        // Toggle subtle bottom-right dock pill when cassette is parked small in corner
        const dockBtn = document.getElementById("cassette-dock-btn");
        if (dockBtn) {
          dockBtn.classList.toggle("visible", S.cassetteDocked);
        }

        // Animate 3D Interactive Retro Cassette Tape:
        // - Hero: hidden
        // - Beat 1 (Gemini AI): full-size interactive 3D showcase on right
        // - Beats 2-4 & Finale: smoothly shrinks & parks in bottom-right corner while Vinyl returns!
        if (S.cassetteGroup) {
          const showAmt = Math.max(cf, dockedAmt);
          S.cassetteGroup.visible = showAmt > 0.02;
          if (S.cassetteGroup.visible) {
            // Interpolate cleanly between Full Showcase (Beat 1) and Mini Bottom-Right Dock (Beats 2-4)
            const fullX = 1.62, fullY = 0.02, fullZ = 1.35, fullS = 1.04;
            const dockX = 2.95, dockY = -1.32, dockZ = 1.35, dockS = 0.29;

            const mix = dockedAmt; // 0 = full Beat 1 showcase, 1 = mini bottom-right dock
            const enterLift = (1 - showAmt) * -1.8;
            const targetX = fullX * (1 - mix) + dockX * mix;
            const targetY = (fullY * (1 - mix) + dockY * mix) + Math.sin(t * 1.25) * (0.06 * (1 - mix * 0.6)) + enterLift;
            const targetZ = fullZ * (1 - mix) + dockZ * mix;
            const targetS = Math.max(0.001, (fullS * (1 - mix) + dockS * mix) * showAmt);

            S.cassetteGroup.position.x += (targetX - S.cassetteGroup.position.x) * 0.11;
            S.cassetteGroup.position.y += (targetY - S.cassetteGroup.position.y) * 0.11;
            S.cassetteGroup.position.z += (targetZ - S.cassetteGroup.position.z) * 0.11;

            S.cassetteGroup.scale.x += (targetS - S.cassetteGroup.scale.x) * 0.11;
            S.cassetteGroup.scale.y = S.cassetteGroup.scale.x;
            S.cassetteGroup.scale.z = S.cassetteGroup.scale.x;

            if (S.cassetteDocked) {
              // Gentle welcoming slow spin while docked in bottom-right corner
              S.cassetteGroup.rotation.y += (-0.28 + Math.sin(t * 0.9) * 0.22 - S.cassetteGroup.rotation.y) * 0.08;
              S.cassetteGroup.rotation.x += (0.12 - S.cassetteGroup.rotation.x) * 0.08;
              S.cassetteGroup.rotation.z = -0.05;
            } else {
              const idleY = S.isDragging ? 0 : Math.sin(t * 0.55) * 0.12 + S.mouseX * 0.18;
              const idleX = S.isDragging ? 0 : Math.cos(t * 0.45) * 0.05 + S.mouseY * 0.1;
              S.cassetteGroup.rotation.y += (S.dragRotY + idleY - S.cassetteGroup.rotation.y) * 0.12;
              S.cassetteGroup.rotation.x += (S.dragRotX + idleX - S.cassetteGroup.rotation.x) * 0.12;
              S.cassetteGroup.rotation.z = -0.04 + Math.sin(t * 0.7) * 0.02;
            }

            const reelSpeed = S.fastForward ? 0.24 : 0.032;
            if (S.reelLeft) S.reelLeft.rotation.z -= reelSpeed;
            if (S.reelRight) S.reelRight.rotation.z -= reelSpeed * 1.18;
          }
        }

        renderer.render(scene, camera);
      }
      animate();
    }

    function syncThreeTextures() {
      if (!S.slots.length) return;
      const n = LISTENERS.length;
      const cur = LISTENERS[activeIdx];
      const accentColor = new THREE.Color(cur.palette.hex);

      if (S.rimLight) S.rimLight.color.copy(accentColor);
      if (S.spotLight) S.spotLight.color.copy(accentColor);
      if (S.pedestalRing) S.pedestalRing.material.color.copy(accentColor);
      const lightColor = new THREE.Color(cur.palette.light);

      if (S.frontLabelMat && S.backLabelMat) {
        if (S.frontLabelMat.map) S.frontLabelMat.map.dispose();
        if (S.backLabelMat.map) S.backLabelMat.map.dispose();
        S.frontLabelMat.map = createCassetteLabelTexture(cur, "A");
        S.backLabelMat.map = createCassetteLabelTexture(cur, "B");
        S.frontLabelMat.needsUpdate = true;
        S.backLabelMat.needsUpdate = true;
      }
      if (S.accentEdgeMat) S.accentEdgeMat.color.copy(lightColor);
      if (S.reelLeft && S.reelLeft.userData.toothMat) {
        S.reelLeft.userData.toothMat.color.copy(accentColor);
      }
      if (S.reelRight && S.reelRight.userData.toothMat) {
        S.reelRight.userData.toothMat.color.copy(lightColor);
      }

      S.slots.forEach((unit) => {
        const off = unit.userData.slotOffset;
        const idx = ((activeIdx + off) % n + n) % n;
        const item = LISTENERS[idx];
        const { frontMat, discMat } = unit.userData;
        frontMat.map = createSleeveTexture(item);
        frontMat.color.setHex(off === 0 ? 0xffffff : 0x555560);
        frontMat.needsUpdate = true;

        discMat.map = createVinylTexture(item.palette.hex);
        discMat.needsUpdate = true;
      });
    }

    // =========================================================================
    // 3. SYNC UI CONTENT & COLOR MOOD TO ACTIVE LISTENER
    // =========================================================================
    function setActiveListener(idx, dir = 0) {
      const n = LISTENERS.length;
      activeIdx = ((idx % n) + n) % n;
      if (dir !== 0) S.slideOffset = dir * 0.9;

      const l = LISTENERS[activeIdx];
      const root = document.documentElement;
      root.style.setProperty("--accent", l.palette.hex);
      root.style.setProperty("--accent-dark", l.palette.dark);
      root.style.setProperty("--accent-light", l.palette.light);

      document.getElementById("nav-idx").textContent = String(activeIdx + 1).padStart(2, "0");
      document.getElementById("nav-tot").textContent = String(n).padStart(2, "0");

      // Hero caption
      document.getElementById("hero-name").textContent = l.alias;
      document.getElementById("hero-sub").textContent = `${l.catalog} · ${l.archetype}`;

      // Beat 1: Overview
      document.getElementById("b1-kicker").textContent = `${l.catalog} · ${l.dominant_genre.toUpperCase()}`;
      document.getElementById("b1-title").textContent = l.alias;
      document.getElementById("b1-text").textContent =
        `${l.archetype} karakterine sahip bu dinleyici, oturum başına ortalama ${l.mean_tracks} parça dinliyor. En sık döndüğü sanatçı: ${l.top_artist}.`;
      document.getElementById("b1-plays").textContent = fmt(l.plays);
      document.getElementById("b1-artists").textContent = fmt(l.unique_artists);
      document.getElementById("b1-sessions").textContent = fmt(l.sessions);
      renderAiGlance(l);

      // Beat 2: 24h Rhythm
      document.getElementById("b2-title").textContent = `ZİRVE ${String(l.peak_hour).padStart(2, "0")}:00`;
      document.getElementById("b2-text").textContent =
        `Haftanın en yoğun günü ${l.peak_day}. Dinlemelerin %${Math.round(l.night_ratio * 100)} kadarı gece kuşağında (22:00–04:00) gerçekleşiyor.`;
      const maxH = Math.max(1, ...l.hourly);
      document.getElementById("b2-wave").innerHTML = l.hourly
        .map(
          (val, h) =>
            `<div class="hw-bar ${h === l.peak_hour ? "peak" : ""}" style="height:${Math.max(8, Math.round((val / maxH) * 100))}%" title="${String(h).padStart(2, "0")}:00 — ${fmt(val)} çalma"></div>`
        )
        .join("");

      // Beat 3: Top Artists
      document.getElementById("b3-title").textContent = l.top_artist;
      document.getElementById("b3-text").textContent =
        l.top_tracks.length > 0
          ? `En çok tekrar edilen parça: "${l.top_tracks[0].track}" (${l.top_tracks[0].plays}×).`
          : "En çok dinlenen sanatçı dağılımı:";
      const maxArt = Math.max(1, ...(l.top_artists.map((a) => a.plays)));
      document.getElementById("b3-artists").innerHTML = l.top_artists
        .slice(0, 5)
        .map(
          (a) => `
          <div class="rank-row">
            <div class="rank-top">
              <div>${esc(a.name)}</div>
              <span>${fmt(a.plays)} çalma · %${a.pct}</span>
            </div>
            <div class="rank-track"><div class="rank-fill" style="width:${Math.round((a.plays / maxArt) * 100)}%"></div></div>
          </div>`
        )
        .join("");

      // Beat 4: Sonic DNA
      document.getElementById("b4-text").textContent =
        `Koleksiyondaki tüm dinleyicilerle kıyaslandığında ${l.alias} profilinin 5 temel dinleme eksenindeki konumu:`;
      const dnaItems = [
        ["Gece Yoğunluğu", l.dna.night],
        ["Sanatçı Çeşitliliği", l.dna.diversity],
        ["Oturum Derinliği", l.dna.depth],
        ["Hafta Sonu Eğilimi", l.dna.weekend],
        ["Dinleme Enerjisi", l.dna.energy],
      ];
      document.getElementById("b4-dna").innerHTML = dnaItems
        .map(
          ([lbl, val]) => `
          <div class="dna-row">
            <div class="dna-head"><span>${lbl}</span><strong>${val} / 100</strong></div>
            <div class="dna-bar"><div class="dna-fill" style="width:${val}%"></div></div>
          </div>`
        )
        .join("");

      // Stage 3: Giant Ghost Typography
      document.getElementById("finale-ghost").textContent = l.ghost;

      syncThreeTextures();
      renderMenuGrid();
    }

    // =========================================================================
    // 4. FULLSCREEN MENU & EVENTS
    // =========================================================================
    let menuQuery = "";
    function renderMenuGrid() {
      const q = menuQuery.trim().toLowerCase();
      document.getElementById("mo-title").textContent = `DİNLEYİCİ VİTRİNİ · ${LISTENERS.length} PROFİL`;
      const filtered = LISTENERS.filter((l) => {
        if (!q) return true;
        const aiTitle = l.ai_profile ? `${l.ai_profile.persona_title || ""} ${l.ai_profile.vibe_tag || ""}` : "";
        return `${l.alias} ${l.catalog} ${l.archetype} ${l.top_artist} ${l.dominant_genre} ${aiTitle}`.toLowerCase().includes(q);
      });
      const grid = document.getElementById("mo-grid");
      grid.innerHTML = filtered
        .map(
          (l) => `
          <button class="mo-card ${l.index === activeIdx ? "active" : ""}" data-idx="${l.index}" type="button">
            <div class="mc-top">
              <span class="mc-code">${l.catalog}</span>
              <span class="mc-dot" style="background:${l.palette.hex};"></span>
            </div>
            <div class="mc-name">${esc(l.alias)}</div>
            <div class="mc-sub">${esc(l.archetype)}</div>
            <div class="mc-sub" style="color:rgba(255,255,255,0.42);">${esc(l.top_artist)} · ${fmt(l.plays)} çalma</div>
          </button>`
        )
        .join("");

      grid.querySelectorAll(".mo-card").forEach((btn) => {
        btn.addEventListener("click", () => {
          setActiveListener(Number(btn.dataset.idx), 1);
          document.getElementById("menu-overlay").classList.remove("open");
          window.scrollTo({ top: 0, behavior: "smooth" });
        });
      });
    }

    document.getElementById("btn-prev").addEventListener("click", () => setActiveListener(activeIdx - 1, -1));
    document.getElementById("btn-next").addEventListener("click", () => setActiveListener(activeIdx + 1, 1));
    document.getElementById("btn-next-profile").addEventListener("click", () => {
      setActiveListener(activeIdx + 1, 1);
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
    document.getElementById("btn-back-top").addEventListener("click", () => {
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
    document.getElementById("cassette-dock-btn").addEventListener("click", () => {
      const b1 = document.getElementById("beat-1");
      if (b1) b1.scrollIntoView({ behavior: "smooth", block: "center" });
    });

    document.getElementById("open-menu-btn").addEventListener("click", () => {
      document.getElementById("menu-overlay").classList.add("open");
      setTimeout(() => document.getElementById("mo-search").focus(), 140);
    });
    document.getElementById("close-menu-btn").addEventListener("click", () => {
      document.getElementById("menu-overlay").classList.remove("open");
    });
    document.getElementById("mo-search").addEventListener("input", (e) => {
      menuQuery = e.target.value;
      renderMenuGrid();
    });

    window.addEventListener("keydown", (e) => {
      if (document.activeElement.tagName === "INPUT") return;
      if (e.key === "ArrowRight") setActiveListener(activeIdx + 1, 1);
      if (e.key === "ArrowLeft") setActiveListener(activeIdx - 1, -1);
      if (e.key === "Escape") document.getElementById("menu-overlay").classList.remove("open");
    });

    // Scroll tracking for 3D choreography + GSAP card reveals
    window.addEventListener(
      "scroll",
      () => {
        const maxS = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
        scrollProgress = Math.min(1, Math.max(0, window.scrollY / maxS));
        document.body.classList.toggle("finale-glow", scrollProgress > 0.78);
      },
      { passive: true }
    );

    if (typeof gsap !== "undefined" && typeof ScrollTrigger !== "undefined") {
      gsap.registerPlugin(ScrollTrigger);
      document.querySelectorAll(".story-card").forEach((card) => {
        gsap.from(card, {
          y: 36,
          opacity: 0,
          duration: 0.85,
          ease: "power3.out",
          scrollTrigger: { trigger: card, start: "top 80%", once: true },
        });
      });
    }

    // =========================================================================
    // 5. GEMINI AI 'BİR BAKIŞTA DİNLEME PROFİLİ' (OTOMATİK SCROLL AÇILIŞI)
    // =========================================================================
    function renderAiGlance(l) {
      const ai = l.ai_profile || {};
      const srcTag = String(ai.source || "gemini").toLowerCase();
      const isGemini = srcTag.includes("gemini");
      document.getElementById("ai-source-badge").textContent = isGemini
        ? "✦ GEMINI AI · BİR BAKIŞTA PROFİL"
        : "✦ BİR BAKIŞTA DİNLEME PROFİLİ";
      document.getElementById("ai-vibe-tag").textContent = ai.vibe_tag || l.dominant_genre || "—";
      document.getElementById("ai-persona-title").textContent = ai.persona_title || l.archetype;
      document.getElementById("ai-summary-text").textContent = ai.summary || "";
      const hl = Array.isArray(ai.highlights) ? ai.highlights : [];
      document.getElementById("ai-highlights-list").innerHTML = hl
        .slice(0, 3)
        .map((item) => `<li>${esc(item)}</li>`)
        .join("");
      document.getElementById("ai-mood-text").textContent = ai.recommended_mood
        ? `✦ Atmosfer: ${ai.recommended_mood}`
        : `✦ ${l.dominant_genre}`;
      const tagEl = document.getElementById("ai-3d-tag");
      if (tagEl && l.dna) {
        tagEl.textContent = S.fastForward ? "⏩ HIZLI SARILIYOR · TIKLA: NORMAL" : "SÜRÜKLE: 360° ÇEVİR · TIKLA: HIZLI SAR ⏩";
      }
    }

    if (typeof gsap !== "undefined" && typeof ScrollTrigger !== "undefined") {
      gsap.from("#ai-glance-box", {
        y: 30,
        opacity: 0,
        scale: 0.96,
        duration: 0.85,
        ease: "power3.out",
        scrollTrigger: {
          trigger: "#ai-glance-box",
          start: "top 82%",
          once: false,
          toggleActions: "play none none reverse",
        },
      });
    }

    initThree();
    setActiveListener(0, 0);
  </script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(
        description="SOUNDPULSE — 3B Stüdyo Plak Karuseli & Scrollytelling Üreticisi"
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
        "--ai-profiles",
        type=Path,
        default=Path("outputs/findings/ai_listener_profiles.json"),
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=Path("outputs/findings/web_dashboard_data.json"),
    )
    parser.add_argument(
        "--html-out",
        type=Path,
        default=Path("web/index.html"),
    )
    args = parser.parse_args()

    payload = build_payload(args.history, args.sessions, args.ai_profiles)

    args.json_out.parent.mkdir(parents=True, exist_ok=True)
    args.json_out.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    embedded_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    html_text = HTML_TEMPLATE.replace("__DASHBOARD_JSON__", embedded_json)

    args.html_out.parent.mkdir(parents=True, exist_ok=True)
    args.html_out.write_text(html_text, encoding="utf-8")

    print(f"[OK] Veri sözleşmesi yazıldı : {args.json_out}")
    print(f"[OK] 3B Vitrin üretildi      : {args.html_out} ({len(html_text) // 1024} KB)")
    print(f"[OK] 3B Plak sayısı          : {payload['total_listeners']} anonim profil")


if __name__ == "__main__":
    main()