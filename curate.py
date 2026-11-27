# -*- coding: utf-8 -*-
"""curate.py — отбор лучших плагинов из собранного индекса.

Критерии (в порядке важности):
  1. безопасность: записи с «красными линиями» каталога отбрасываются;
  2. популярность: недельные загрузки npm и звёзды GitHub (лог-шкала);
  3. свежесть: недавно добавленные получают бонус;
  4. полнота карточки: иконка, описание, ссылка на исходники.

    python curate.py --limit 449
"""
from __future__ import annotations

import argparse
import json
import math
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
INDEX = BASE / "index.json"
SOURCE_LIST = "https://awesome-dsh-plugin.com/plugins.json"

MIN_DOWNLOADS = 500
MIN_STARS = 3
MAX_AGE_DAYS = 400


def get_json(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": "dsh-index-builder"})
    return json.loads(urllib.request.urlopen(req, timeout=60).read())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=449)
    a = ap.parse_args()

    index = json.loads(INDEX.read_text(encoding="utf-8"))
    catalog = get_json(SOURCE_LIST)
    by_npm = {}
    for row in catalog.get("plugins") or []:
        if row.get("npm"):
            by_npm.setdefault(row["npm"], row)

    now = datetime.now(timezone.utc)
    scored = []
    stats = {"no_catalog": 0, "red_lines": 0, "low_popularity": 0, "no_repo": 0, "kept": 0}

    for pl in index["plugins"]:
        row = by_npm.get(pl["name"])
        if not row:
            stats["no_catalog"] += 1
            continue
        if row.get("capabilityRedLines"):
            stats["red_lines"] += 1
            continue
        downloads = row.get("downloads") or 0
        stars = row.get("stars") or 0
        if downloads < MIN_DOWNLOADS and stars < MIN_STARS:
            stats["low_popularity"] += 1
            continue
        repo = (pl.get("repository") or {}).get("url")
        if not repo:
            stats["no_repo"] += 1
            continue
        age_days = MAX_AGE_DAYS
        try:
            added = datetime.fromisoformat(str(row.get("added")).replace("Z", "+00:00"))
            age_days = (now - added).days
        except Exception:
            pass
        if age_days > MAX_AGE_DAYS:
            continue

        score = (
            math.log10(downloads + 1) * 1.0
            + math.log10(stars + 1) * 1.3
            + max(0.0, (180 - age_days) / 180) * 0.8
            + (0.4 if pl.get("icon") else 0.0)
            + (0.3 if (pl.get("description") or {}).get("en") else 0.0)
            + (0.3 if row.get("capabilities") else 0.0)
        )
        pl["_score"] = round(score, 3)
        scored.append(pl)

    scored.sort(key=lambda p: -p["_score"])
    kept = scored[: a.limit]
    for pl in kept:
        pl.pop("_score", None)

    index["plugins"] = kept
    index["title"] = {"en": "DSH plugin catalog — curated", "zh": "DSH 插件目录（精选）"}
    index["description"] = {
        "en": "Curated DeepSeek Harness bundles: popular, recently updated, complete cards, "
              "no entries flagged by the catalog's capability warnings.",
    }
    INDEX.write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    print("отброшено:", stats)
    print(f"оставлено: {len(kept)} | файл {INDEX.stat().st_size/1024:.0f} КБ")
    print("\nтоп-10:")
    for pl in kept[:10]:
        print(f"  {pl['name']:<40} {pl.get('title','')[:30]}")


if __name__ == "__main__":
    main()
