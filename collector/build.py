"""把 data/ 下的原始榜单数据整合领域、简介，并渲染出 site/index.html。"""
from __future__ import annotations

import json
from pathlib import Path

from .render import render_site

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DAILY_DIR = DATA_DIR / "daily"
SITE_DIR = ROOT / "site"

BOARD_META = {
    "daily": {"label": "今日热门", "subtitle": "按 Rolling 24 小时新增 star 排序"},
    "weekly": {"label": "本周热门", "subtitle": "按近 7 天新增 star 排序"},
}


def _load(path: Path, default=None):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def load_context():
    domains = _load(DATA_DIR / "domains.json", []) or []
    summaries = _load(DATA_DIR / "summaries.json", {}) or {}
    return domains, summaries


def enrich_item(item: dict, summaries: dict) -> dict:
    """给一条榜单条目补上中文简介、领域、标签（缺失时优雅降级）。"""
    meta = summaries.get(item["repo"], {})
    return {
        "repo": item["repo"],
        "url": item.get("url") or f"https://github.com/{item['repo']}",
        "stars_added": item.get("stars_added"),
        "stars": item.get("stars"),
        "forks": item.get("forks"),
        "lang": item.get("lang") or "",
        "desc": item.get("desc") or "",
        "domain": meta.get("domain", "other"),
        "summary": meta.get("summary") or item.get("desc") or "",
        "tags": meta.get("tags", []),
    }


def load_editions() -> list[dict]:
    domains, summaries = load_context()
    files = sorted(DAILY_DIR.glob("*.json"), reverse=True)
    editions = []
    for f in files:
        ed = _load(f, {})
        boards = {}
        for key, meta in BOARD_META.items():
            b = (ed.get("boards") or {}).get(key) or {}
            boards[key] = {
                "label": meta["label"],
                "subtitle": meta["subtitle"],
                "items": [enrich_item(it, summaries) for it in b.get("items", [])],
            }
        editions.append({"date": ed.get("date", f.stem), "generated_at": ed.get("generated_at", ""), "boards": boards})
    return editions


def build_site() -> Path:
    domains, _ = load_context()
    editions = load_editions()
    if not editions:
        raise SystemExit("data/daily/ 下没有任何榜单数据，请先运行 python -m collector.run")

    title = f"GitHub 每日热榜 · {editions[0]['date']}"
    html = render_site(editions, domains, title=title)

    SITE_DIR.mkdir(parents=True, exist_ok=True)
    out = SITE_DIR / "index.html"
    tmp = out.with_suffix(".html.tmp")
    tmp.write_text(html, encoding="utf-8")
    tmp.replace(out)

    # 给以后做图表 / 小程序留的机器可读接口
    api = SITE_DIR / "api"
    api.mkdir(exist_ok=True)
    (api / "latest.json").write_text(
        json.dumps({"date": editions[0]["date"], "boards": editions[0]["boards"]}, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    return out


if __name__ == "__main__":
    p = build_site()
    print("built:", p, p.stat().st_size, "bytes")
