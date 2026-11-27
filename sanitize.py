# -*- coding: utf-8 -*-
"""sanitize.py — приводит индекс к правилам format 1.

Валидатор DSH строг: пустые строки, неhttp-ссылки на репозиторий, ссылки с
query или fragment и т. п. отклоняют ВЕСЬ индекс. Этот скрипт чинит такие поля,
выбрасывая некорректные значения, а не весь плагин.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urlparse

BASE = Path(__file__).resolve().parent
INDEX = BASE / "index.json"
SEMVER = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$")


def clean_text(value):
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def clean_url(value, allow_fragment=False):
    text = clean_text(value)
    if not text:
        return None
    try:
        u = urlparse(text)
    except Exception:
        return None
    if u.scheme not in ("https", "http"):
        return None
    if u.username or u.password:
        return None
    if not allow_fragment and (u.query or u.fragment):
        return None
    return text


def clean_localized(value):
    if isinstance(value, str):
        return clean_text(value)
    if isinstance(value, dict):
        en = clean_text(value.get("en"))
        if not en:
            return None
        out = {"en": en}
        for lang, text in value.items():
            if lang == "en":
                continue
            cleaned = clean_text(text)
            if cleaned and re.fullmatch(r"[a-z]{2,8}(?:-[a-z0-9]{1,8})*", str(lang)):
                out[lang] = cleaned
        return out
    return None


def sanitize(index: dict) -> tuple[dict, dict]:
    stats = {"author_dropped": 0, "title_dropped": 0, "repo_dropped": 0,
             "icon_dropped": 0, "home_dropped": 0, "desc_dropped": 0, "plugins": 0}
    out = []
    for pl in index.get("plugins") or []:
        name = clean_text(pl.get("name"))
        if not name:
            continue
        item = {"name": name}

        title = clean_localized(pl.get("title"))
        if title:
            item["title"] = title
        else:
            stats["title_dropped"] += 1

        desc = clean_localized(pl.get("description"))
        if desc:
            item["description"] = desc
        else:
            stats["desc_dropped"] += 1

        author = clean_text(pl.get("author"))
        if author:
            item["author"] = author
        else:
            stats["author_dropped"] += 1

        home = clean_url(pl.get("homepage"), allow_fragment=True)
        if home:
            item["homepage"] = home
        else:
            stats["home_dropped"] += 1

        repo = pl.get("repository") or {}
        repo_url = clean_url(repo.get("url") if isinstance(repo, dict) else repo)
        if repo_url:
            item["repository"] = {"url": repo_url}
        else:
            stats["repo_dropped"] += 1

        icon = clean_text(pl.get("icon"))
        if icon and (icon.startswith("data:image/") or clean_url(icon, allow_fragment=True)):
            if icon.startswith("data:") and not icon.startswith("data:image/"):
                icon = None
            if icon:
                item["icon"] = icon
        if not icon:
            stats["icon_dropped"] += 1

        meta = pl.get("metadata") or {}
        sort_keys = {}
        for key, value in (meta.get("sortKeys") or {}).items():
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                sort_keys[key] = value
        if sort_keys:
            item["metadata"] = {"sortKeys": sort_keys}

        versions = []
        for v in pl.get("versions") or []:
            ver = clean_text(v.get("version"))
            if not ver or not SEMVER.match(ver):
                continue
            ts = v.get("publishTimestamp")
            if not isinstance(ts, int) or isinstance(ts, bool) or ts < 0:
                ts = 0
            entry = {"version": ver, "publishTimestamp": ts, "source": {"type": "npm"}}
            eng = ((v.get("engines") or {}).get("dsh"))
            if isinstance(eng, str) and eng.strip():
                entry["engines"] = {"dsh": eng.strip()}
            versions.append(entry)
        if not versions:
            continue
        item["versions"] = versions
        out.append(item)
        stats["plugins"] += 1

    index["plugins"] = out
    return index, stats


def main() -> None:
    index = json.loads(INDEX.read_text(encoding="utf-8"))
    index, stats = sanitize(index)
    INDEX.write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    print("почищено:", stats)


if __name__ == "__main__":
    main()
