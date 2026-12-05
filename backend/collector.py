import os
import re
import json
import unicodedata
import requests
import isodate
from datetime import datetime, timedelta, timezone
from googleapiclient.discovery import build

YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY", "TA_CLE_YOUTUBE")
SUPABASE_URL = os.getenv("SUPABASE_URL", "https://TON-PROJET.supabase.co")
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "TA_CLE_SERVICE_ROLE")

youtube = build("youtube", "v3", developerKey=YOUTUBE_API_KEY)

# 1. Chaînes YouTube officielles par ordre de priorité (prio=1 FR, prio=2 International)
CHANNELS = [
    # --- FOOTBALL ---
    {"id": "UCQsH5XtIc9hONE1BQjucM0g", "handle": "@Ligue1", "name": "Ligue 1 McDonald's", "sport": "Football", "comp": "Ligue 1", "prio": 1, "min_sec": 135},
    {"id": "UC8ggH3zU61XO0nMskSQwZdA", "handle": "@CanalplusSport", "name": "CANAL+ Sport", "sport": "Football", "comp": "Coupes d'Europe", "prio": 1, "min_sec": 180},
    {"id": None, "handle": "@beINSPORTSFrance", "name": "beIN SPORTS France", "sport": "Football", "comp": "Coupes & Liga FR", "prio": 1, "min_sec": 150},
    {"id": None, "handle": "@realmadrid", "name": "Real Madrid", "sport": "Football", "comp": "Real Madrid", "prio": 2, "min_sec": 180},
    {"id": "UCS7BAYpqOSaYy-pZp6oO4PA", "handle": "@WxmAFCofficial", "name": "Wrexham AFC", "sport": "Football", "comp": "Wrexham AFC", "prio": 2, "min_sec": 180},
    {"id": None, "handle": "@UEFA", "name": "UEFA", "sport": "Football", "comp": "Coupes d'Europe INT", "prio": 2, "min_sec": 180},

    # --- RUGBY ---
    {"id": None, "handle": "@top14rugby", "name": "TOP 14 - Officiel", "sport": "Rugby", "comp": "Top 14", "prio": 1, "min_sec": 150},
    {"id": None, "handle": "@stadetoulousain", "name": "Stade Toulousain", "sport": "Rugby", "comp": "Stade Toulousain", "prio": 1, "min_sec": 150},
    {"id": None, "handle": "@InvestecChampionsCup", "name": "Investec Champions Cup", "sport": "Rugby", "comp": "Champions Cup", "prio": 2, "min_sec": 180},
    {"id": None, "handle": "@FranceRugby", "name": "France Rugby", "sport": "Rugby", "comp": "Équipe de France Rugby", "prio": 1, "min_sec": 150},

    # --- HANDBALL ---
    {"id": "UCyUFNfWWyfJgnG6j0rWbxMQ", "handle": "@LNHTV_handball", "name": "LNH / StarLigue", "sport": "Handball", "comp": "StarLigue", "prio": 1, "min_sec": 140},
    {"id": None, "handle": "@FFHandball", "name": "FFHandball", "sport": "Handball", "comp": "Sélections Handball FR", "prio": 1, "min_sec": 140},
    {"id": None, "handle": "@HomeofHandball", "name": "EHF / Home of Handball", "sport": "Handball", "comp": "EHF / Sélections INT", "prio": 2, "min_sec": 140},

    # --- SPORTS US ---
    {"id": "UCoLrcjPV5PbUrUyXq5mjc_A", "handle": "@MLB", "name": "MLB", "sport": "Baseball", "comp": "MLB", "prio": 2, "min_sec": 300},
    {"id": None, "handle": "@NFL", "name": "NFL", "sport": "Foot US", "comp": "NFL", "prio": 2, "min_sec": 420},

    # --- FORMULE 1 ---
    {"id": None, "handle": "@Formula1", "name": "Formula 1", "sport": "Formule 1", "comp": "Formule 1", "prio": 2, "min_sec": 240},
]

# 2. Filtres d'inclusion par compétition/chaîne
FILTERS = {
    "Real Madrid": ["real madrid"],
    "Wrexham AFC": ["wrexham"],
    "Coupes & Liga FR": ["real madrid", "wrexham", "france", "coupe de france", "montpellier", "toulouse", "psg", "marseille", "monaco", "lille", "lyon", "brest"],
    "Coupes d'Europe INT": ["psg", "paris", "marseille", "monaco", "lyon", "lille", "lens", "rennes", "nice", "brest", "real madrid", "champions league"],
    "Top 14": ["toulouse", "stade toulousain"],
    "Stade Toulousain": ["toulouse", "stade toulousain"],
    "Champions Cup": ["toulouse", "bordeaux", "la rochelle", "toulon", "clermont", "racing", "lyon", "castres", "paris", "bayonne"],
    "Équipe de France Rugby": ["france", "xv de france"],
    "StarLigue": ["montpellier"],
    "Sélections Handball FR": ["france", "bleus", "bleues"],
    "EHF / Sélections INT": ["montpellier", "france"],
    "MLB": ["phillies", "philadelphia", "wild card", "division series", "championship series", "world series"],
    "NFL": ["eagles", "philadelphia", "wild card", "divisional", "championship", "super bowl"],
    "Formule 1": ["qualifying", "race highlights", "sprint highlights"],
}

# Mots-clés obligatoires et interdits pour ne garder QUE des résumés de matchs/courses
REQUIRED_MATCH_KEYWORDS = [
    "résumé", "resume", "highlights", " vs ", " vs. ", " - ", " – ",
    "qualifying", "race highlights", "sprint highlights"
]

EXCLUDED_VIDEO_KEYWORDS = [
    "conférence", "conference", "press", "best goals", "best of", "top 10", "top 5",
    "skills", "training", "entraînement", "entrainement", "interview", "inside",
    "coulisses", "all goals", "every goal", "tous les buts", "compilation",
    "mic'd up", "reacts", "réaction", "reaction", "podcast", "avant-match", "preview",
    "match complet", "full match", "en direct", "live"
]

# 3. IDs TheSportsDB pour le calendrier glissant J-7 à J+21
LEAGUES_CALENDAR = [
    {"id": "4334", "sport": "Football", "comp": "Ligue 1", "all": True},
    {"id": "4480", "sport": "Football", "comp": "Ligue des Champions", "all": True},
    {"id": "4481", "sport": "Football", "comp": "Europa League", "fr_only": True},
    {"id": "5071", "sport": "Football", "comp": "Conference League", "fr_only": True},
    {"id": "4335", "sport": "Football", "comp": "Liga / Coupes", "team": "Real Madrid"},
    {"id": "4329", "sport": "Football", "comp": "EFL / Coupes", "team": "Wrexham"},
    {"id": "4414", "sport": "Rugby", "comp": "Top 14", "team": "Toulouse"},
    {"id": "4550", "sport": "Rugby", "comp": "Champions Cup", "fr_only": True},
    {"id": "4424", "sport": "Baseball", "comp": "MLB", "team": "Philadelphia Phillies"},
    {"id": "4391", "sport": "Foot US", "comp": "NFL", "team": "Philadelphia Eagles"},
    {"id": "4370", "sport": "Formule 1", "comp": "Formule 1", "all": True},
]

FRENCH_CLUBS = [
    "psg", "paris", "marseille", "olympique de marseille", "auxerre", "aj auxerre",
    "monaco", "lyon", "lille", "lens", "rennes", "nice", "brest", "toulouse",
    "bordeaux", "la rochelle", "toulon", "clermont", "racing", "castres",
    "bayonne", "montpellier", "nantes", "strasbourg", "reims", "angers", "le havre", "saint-etienne"
]

SCORE_PATTERN = re.compile(r"\(?\b(\d{1,3}\s*[-–:]\s*\d{1,3})\b\)?")


def strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")


def resolve_channel_id(cfg: dict) -> str | None:
    if cfg.get("id"):
        return cfg["id"]
    handle = (cfg.get("handle") or "").lstrip("@")
    if not handle:
        return None
    resp = youtube.channels().list(part="id", forHandle=handle).execute()
    items = resp.get("items", [])
    return items[0]["id"] if items else None


def extract_score_from_text(raw: str) -> str | None:
    match = SCORE_PATTERN.search(raw)
    if not match:
        return None
    return re.sub(r"\s+", "", match.group(1))


def format_api_score(home: str, away: str, h_score, a_score) -> str | None:
    if h_score is None or a_score is None:
        return None
    h_str = str(h_score).strip()
    a_str = str(a_score).strip()
    if not h_str or not a_str:
        return None
    if away:
        return f"{home} {h_str} - {a_str} {away}"
    return f"{h_str} - {a_str}"


def clean_title(raw: str) -> str:
    text = SCORE_PATTERN.sub("", raw)
    spoilers = [
        r"extended highlights", r"game highlights", r"full highlights", r"highlights",
        r"résumé", r"resume", r"remontada", r"incroyable", r"thriller", r"comeback",
        r"overtime", r"prolongation", r"tirs au but", r"penalties",
        r"se termine en nul\s*!?", r"match nul", r"\bnul\b", r"\bdraw\b", r"égalité",
        r"\bwin\b", r"\bvictory\b", r"victoire", r"triomphe", r"écrasant"
    ]
    for s in spoilers:
        text = re.sub(s, "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*[\|\-:]\s*", " — ", text).strip(" —!|")
    return re.sub(r"\s{2,}", " ", text)


def normalize_teams_signature(text: str) -> set[str]:
    clean = strip_accents(text.lower())
    clean = SCORE_PATTERN.sub(" ", clean)
    words = re.findall(r"[a-z0-9]{3,}", clean)
    stop = {
        "highlights", "resume", "match", "journee", "week", "round", "vs", "officiel",
        "ligue", "mcdonald", "top", "champions", "cup", "europa", "conference", "league",
        "stade", "olympique", "racing", "club", "football", "rugby", "handball", "les", "des"
    }
    return set(w for w in words if w not in stop)


def is_valid_match_video(raw_title: str, sport: str) -> bool:
    t = raw_title.lower()
    if any(bad in t for bad in EXCLUDED_VIDEO_KEYWORDS):
        return False
    if sport == "Formule 1":
        return any(k in t for k in ["qualifying", "race highlights", "sprint highlights"])
    return any(req in t for req in REQUIRED_MATCH_KEYWORDS)


def fetch_youtube_videos(days_back: int = 7) -> list:
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days_back)).isoformat()
    videos = []

    for ch in CHANNELS:
        channel_id = resolve_channel_id(ch)
        if not channel_id:
            continue

        resp = youtube.channels().list(part="contentDetails", id=channel_id).execute()
        if not resp.get("items"):
            continue
        uploads = resp["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
        items = youtube.playlistItems().list(part="snippet", playlistId=uploads, maxResults=40).execute().get("items", [])
        vid_ids = [i["snippet"]["resourceId"]["videoId"] for i in items if i["snippet"]["publishedAt"] >= cutoff]
        if not vid_ids:
            continue

        details = youtube.videos().list(part="snippet,contentDetails", id=",".join(vid_ids[:50])).execute().get("items", [])
        for v in details:
            sec = int(isodate.parse_duration(v["contentDetails"]["duration"]).total_seconds())
            if sec < ch["min_sec"]:
                continue

            raw_title = v["snippet"]["title"]
            if not is_valid_match_video(raw_title, ch["sport"]):
                continue

            allowed = FILTERS.get(ch["comp"])
            if allowed and not any(k in raw_title.lower() for k in allowed):
                continue

            pub_date = datetime.strptime(v["snippet"]["publishedAt"][:10], "%Y-%m-%d").date()
            sig = normalize_teams_signature(raw_title)

            # Déduplication entre chaînes (priorité au FR prio=1 sur l'international prio=2)
            duplicate_idx = None
            for idx, existing in enumerate(videos):
                if existing["sport"] == ch["sport"] and abs((existing["pub_date"] - pub_date).days) <= 1:
                    if len(sig & existing["sig"]) >= 2 or (sig and sig == existing["sig"]):
                        duplicate_idx = idx
                        break

            entry = {
                "youtube_id": v["id"],
                "channel": ch["name"],
                "lang": "FR" if ch["prio"] == 1 else "INT",
                "prio": ch["prio"],
                "clean_title": clean_title(raw_title),
                "score_label": extract_score_from_text(raw_title),
                "published_at": v["snippet"]["publishedAt"],
                "pub_date": pub_date,
                "sig": sig,
                "sport": ch["sport"],
                "comp": ch["comp"]
            }

            if duplicate_idx is None:
                videos.append(entry)
            elif ch["prio"] < videos[duplicate_idx]["prio"]:
                videos[duplicate_idx] = entry

    return videos


def fetch_calendar_window() -> list:
    today = datetime.now(timezone.utc).date()
    start_date = today - timedelta(days=7)
    end_date = today + timedelta(days=21)
    events = []
    seen_ids = set()
    headers = {"User-Agent": "Mozilla/5.0 (compatible; JeanjuSport/1.0)"}

    for lg in LEAGUES_CALENDAR:
        for endpoint in ["eventspastleague.php", "eventsnextleague.php"]:
            url = f"https://www.thesportsdb.com/api/v1/json/3/{endpoint}?id={lg['id']}"
            try:
                resp = requests.get(url, headers=headers, timeout=12)
                if resp.status_code != 200 or not resp.text.strip():
                    continue
                payload = resp.json()
            except Exception:
                continue

            data = payload.get("events") or []
            for ev in data:
                ev_id = str(ev.get("idEvent") or "")
                if not ev_id or ev_id in seen_ids:
                    continue

                ev_date_str = ev.get("dateEvent")
                if not ev_date_str:
                    continue
                ev_date = datetime.strptime(ev_date_str, "%Y-%m-%d").date()
                if not (start_date <= ev_date <= end_date):
                    continue

                home = ev.get("strHomeTeam") or ev.get("strEvent") or ""
                away = ev.get("strAwayTeam") or ""
                title_lower = f"{home} {away} {ev.get('strEvent', '')}".lower()

                if lg.get("team") and lg["team"].lower() not in title_lower:
                    continue
                if lg.get("fr_only") and not any(fc in title_lower for fc in FRENCH_CLUBS):
                    continue

                seen_ids.add(ev_id)
                is_past = ev_date <= today
                score_label = format_api_score(home, away, ev.get("intHomeScore"), ev.get("intAwayScore")) if is_past else None

                events.append({
                    "id": ev_id,
                    "date": ev_date_str,
                    "ev_date": ev_date,
                    "sig": normalize_teams_signature(f"{home} {away}"),
                    "time": (ev.get("strTime") or "20:00")[:5],
                    "sport": lg["sport"],
                    "comp": lg["comp"],
                    "home": home,
                    "away": away,
                    "status": "past" if is_past else "upcoming",
                    "match_key": f"{ev_date_str}_{'_'.join(sorted(normalize_teams_signature(f'{home} {away}')))}",
                    "youtube_id": None,
                    "video_lang": None,
                    "locked_by": None,
                    "score_label": score_label
                })
    return events


def build_and_sync():
    videos = fetch_youtube_videos(days_back=7)
    calendar = fetch_calendar_window()

    matched_yt_ids = set()
    for ev in calendar:
        for vid in videos:
            if vid["youtube_id"] in matched_yt_ids:
                continue
            if ev["sport"] == vid["sport"] and abs((vid["pub_date"] - ev["ev_date"]).days) <= 1:
                if len(ev["sig"] & vid["sig"]) >= 2 or (ev["sig"] and ev["sig"] == vid["sig"]):
                    ev["youtube_id"] = vid["youtube_id"]
                    ev["video_lang"] = vid["lang"]
                    if vid["score_label"]:
                        ev["score_label"] = vid["score_label"]
                    matched_yt_ids.add(vid["youtube_id"])
                    break

    for vid in videos:
        if vid["youtube_id"] not in matched_yt_ids:
            calendar.append({
                "id": vid["youtube_id"],
                "date": vid["published_at"][:10],
                "time": vid["published_at"][11:16],
                "sport": vid["sport"],
                "comp": vid["comp"],
                "home": vid["clean_title"],
                "away": "",
                "status": "past",
                "match_key": f"{vid['published_at'][:10]}_{'_'.join(sorted(vid['sig']))}",
                "youtube_id": vid["youtube_id"],
                "video_lang": vid["lang"],
                "locked_by": None,
                "score_label": vid["score_label"]
            })

    # Verrouillage chronologique F1 (Qualifs -> Course du même week-end)
    f1_events = [e for e in calendar if e["sport"] == "Formule 1"]
    f1_events.sort(key=lambda x: (x["date"], x["time"]))
    for i in range(1, len(f1_events)):
        prev_ev, curr_ev = f1_events[i - 1], f1_events[i]
        if (datetime.strptime(curr_ev["date"], "%Y-%m-%d") - datetime.strptime(prev_ev["date"], "%Y-%m-%d")).days <= 2:
            curr_ev["locked_by"] = prev_ev["id"]

    # Nettoyage des champs internes temporaires + déduplication stricte par id
    deduped = {}
    for item in calendar:
        item.pop("ev_date", None)
        item.pop("sig", None)
        deduped[item["id"]] = item
    calendar = list(deduped.values())

    calendar.sort(key=lambda x: (x["date"], x["time"]))

    # Fichier local public sans score_label
    output_dir = os.path.join(os.path.dirname(__file__), "..", "www")
    os.makedirs(output_dir, exist_ok=True)
    public_catalog = [{k: v for k, v in item.items() if k != "score_label"} for item in calendar]
    with open(os.path.join(output_dir, "catalog.json"), "w", encoding="utf-8") as f:
        json.dump(public_catalog, f, ensure_ascii=False, indent=2)

    # Envoi complet vers Supabase avec purge des anciennes entrées parasites et insertion propre
    if SUPABASE_URL.startswith("https://") and "TON-PROJET" not in SUPABASE_URL:
        headers = {
            "apikey": SUPABASE_KEY,
            "Authorization": f"Bearer {SUPABASE_KEY}",
            "Content-Type": "application/json",
            "Prefer": "resolution=merge-duplicates"
        }
        # Supprime les anciennes vidéos parasites qui ne sont plus dans le catalogue propre
        requests.delete(f"{SUPABASE_URL}/rest/v1/matches?id=not.is.null", headers=headers, timeout=15)
        resp = requests.post(f"{SUPABASE_URL}/rest/v1/matches", headers=headers, json=calendar, timeout=15)
        resp.raise_for_status()


if __name__ == "__main__":
    build_and_sync()
