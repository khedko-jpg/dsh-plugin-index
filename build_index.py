# -*- coding: utf-8 -*-
"""build_index.py — собирает индекс плагинов DSH (format 1) из npm.

Источник списка имён: публичный каталог awesome-dsh-plugin.com.
Проверка: у пакета в манифесте должно быть поле dsh.bundle — только такие
пакеты DSH умеет устанавливать как бандл.

    python build_index.py --limit 1200
"""
from __future__ import annotations

import argparse
import json
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
OUT = BASE / "index.json"
SOURCE_LIST = "https://awesome-dsh-plugin.com/plugins.json"
REGISTRY = "https://registry.npmjs.org/"


def get_json(url: str, timeout: int = 20, attempts: int = 2):
    for _ in range(attempts):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "dsh-index-builder"})
            return json.loads(urllib.request.urlopen(req, timeout=timeout).read())
        except Exception:
            continue
    return None


def manifest(name: str):
    return get_json(REGISTRY + urllib.parse.quote(name, safe="@") + "/latest")


def epoch(iso: str | None) -> int:
    if not iso:
        return 0
    try:
        dt = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
        return int(dt.timestamp())
    except Exception:
        return 0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=1200)
    ap.add_argument("--workers", type=int, default=16)
    a = ap.parse_args()

    catalog = get_json(SOURCE_LIST, timeout=60) or {}
    rows = catalog.get("plugins") or []
    print("записей в каталоге:", len(rows))

    uniq: dict[str, dict] = {}
    for row in rows:
        npm = row.get("npm")
        if npm and row.get("version"):
            uniq.setdefault(npm, row)
    pool = sorted(uniq.values(), key=lambda r: -(r.get("downloads") or 0))[: a.limit]
    print("проверяю пакетов:", len(pool))

    def probe(row: dict):
        name = row["npm"]
        m = manifest(name)
        if not m or "__error__" in m:
            return None
        dsh = m.get("dsh") or {}
        if not dsh.get("bundle"):
            return None  # не бандл DSH
        engines = m.get("engines") or {}
        repo = m.get("repository")
        repo_url = repo.get("url") if isinstance(repo, dict) else repo
        if isinstance(repo_url, str):
            repo_url = repo_url.replace("git+", "").replace(".git", "")
        desc = m.get("description") or ""
        if isinstance(desc, dict):
            desc = desc.get("en") or ""
        entry = {
            "name": name,
            "title": row.get("name") or name,
            "description": {"en": desc[:400]} if desc else None,
            "author": row.get("owner") or "",
            "homepage": row.get("url") or None,
            "repository": {"url": repo_url} if repo_url else None,
            "versions": [{
                "version": m.get("version"),
                "publishTimestamp": epoch(row.get("added")) or 0,
                "source": {"type": "npm"},
            }],
            "metadata": {
                "category": "tools",
                "sortKeys": {
                    "npm_weekly_downloads": row.get("downloads"),
                    "github_stars": row.get("stars"),
                },
            },
        }
        if engines.get("dsh"):
            entry["versions"][0]["engines"] = {"dsh": engines["dsh"]}
        if row.get("icon"):
            entry["icon"] = row["icon"]
        return entry

    found = []
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        for i, res in enumerate(ex.map(probe, pool), 1):
            if res:
                found.append(res)
            if i % 200 == 0:
                print(f"  проверено {i}, найдено {len(found)}", flush=True)

    index = {
        "format": 1,
        "title": {"en": "DSH plugin catalog", "zh": "DSH 插件目录"},
        "description": {"en": "Installable DeepSeek Harness bundles collected from the public awesome-dsh-plugin catalog."},
        "metadata": {
            "sortKeys": {
                "npm_weekly_downloads": {"title": {"en": "Weekly downloads", "zh": "周下载量"}, "order": "desc"},
                "github_stars": {"title": {"en": "GitHub stars", "zh": "GitHub 星标"}, "order": "desc"},
            }
        },
        "plugins": found,
    }
    OUT.write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nготово: плагинов {len(found)} | файл {OUT} ({OUT.stat().st_size/1024:.0f} КБ)")


if __name__ == "__main__":
    main()
