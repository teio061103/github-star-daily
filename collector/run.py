"""采集入口：python -m collector.run [--date 2027-01-01] [--top 24] [--force]

流程：抓 GitHub Trending（全站 + 各语言）→ 合并去重取 Top N → 写 data/daily/<date>.json
     → 调 build 生成 site/index.html。
同一个日期已存在时默认跳过抓取（幂等），--force 可强制重抓。
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone

from .build import DAILY_DIR, DATA_DIR, BOARD_META, build_site
from .trending import collect, merge_rank

# 用固定 UTC+8 偏移，避免 Windows 上缺少 IANA 时区库（tzdata）
CST = timezone(timedelta(hours=8))


def load_blocklist() -> set[str]:
    p = DATA_DIR / "blocklist.json"
    if not p.exists():
        return set()
    return set(json.loads(p.read_text(encoding="utf-8")).keys())


def build_edition(fetched: dict, date_str: str, top: int, exclude: set[str] | None = None) -> dict:
    boards = {}
    for key in ("daily", "weekly"):
        ranked = merge_rank(fetched.get(key, []), top=top, exclude=exclude)
        items = [
            {
                "repo": it["full_name"],
                "url": it["url"],
                "stars_added": it["stars_added"],
                "stars": it.get("stars"),
                "forks": it.get("forks"),
                "lang": it.get("lang") or "",
                "desc": it.get("desc") or "",
                "sources": it.get("sources", []),
            }
            for it in ranked
        ]
        boards[key] = {"label": BOARD_META[key]["label"], "items": items}
    return {
        "date": date_str,
        "generated_at": datetime.now(CST).isoformat(timespec="seconds"),
        "source": "github-trending",
        "boards": boards,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="GitHub 每日热榜采集")
    ap.add_argument("--date", default=None, help="期号日期，默认今天（UTC+8），如 2027-01-01")
    ap.add_argument("--top", type=int, default=24, help="每个榜单收录多少个仓库，默认 24")
    ap.add_argument("--force", action="store_true", help="即使当天数据已存在也重新抓取")
    args = ap.parse_args(argv)

    date_str = args.date or datetime.now(CST).strftime("%Y-%m-%d")
    DAILY_DIR.mkdir(parents=True, exist_ok=True)
    out = DAILY_DIR / f"{date_str}.json"

    if out.exists() and not args.force:
        print(f"[skip] {out.name} 已存在，直接重新生成页面（--force 可重抓）")
    else:
        print("[fetch] 抓取 GitHub Trending ...")
        fetched = collect()
        errs = fetched.get("_errors") or []
        if errs:
            print(f"[warn] {len(errs)} 个分区抓取失败：{errs[:3]}")
        edition = build_edition(fetched, date_str, args.top, exclude=load_blocklist())
        for key in ("daily", "weekly"):
            n = len(edition["boards"][key]["items"])
            print(f"[ok] {key}: {n} 个仓库，Top1 = {edition['boards'][key]['items'][0]['repo']}")
            if n < 20:
                print(f"[warn] {key} 不足 20 个仓库，建议补抓或降低门槛")
        out.write_text(json.dumps(edition, ensure_ascii=False, indent=1), encoding="utf-8")
        print("[ok] 写入", out.relative_to(DAILY_DIR.parent.parent))

    site = build_site()
    print(f"[ok] 页面已生成: {site} ({site.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
