"""GitHub Trending 抓取与解析。

GitHub 没有官方的 Trending API，这里直接抓取 https://github.com/trending 页面。
页面结构变动时本模块会抛异常并由调用方告警，绝不静默返回空榜。
"""
from __future__ import annotations

import html
import json
import random
import re
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = "https://github.com/trending"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)

# slug -> 页面显示的语言名；空串表示全站榜
LANGUAGES: dict[str, str] = {
    "": "all",
    "python": "Python",
    "typescript": "TypeScript",
    "javascript": "JavaScript",
    "go": "Go",
    "rust": "Rust",
    "c++": "C++",
    "java": "Java",
    "c#": "C#",
    "jupyter-notebook": "Jupyter Notebook",
    "shell": "Shell",
    "dart": "Dart",
    "swift": "Swift",
    "kotlin": "Kotlin",
    "html": "HTML",
    "php": "PHP",
    "ruby": "Ruby",
    "zig": "Zig",
    "lua": "Lua",
    "vue": "Vue",
}

_ARTICLE_RE = re.compile(r'<article class="Box-row">.*?</article>', re.S)


class TrendingParseError(RuntimeError):
    """页面结构变化导致解析失败时抛出。"""


def _get(url: str, timeout: int = 25, retries: int = 3) -> str:
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", "ignore")
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(1.5 * (attempt + 1) + random.random())
    raise RuntimeError(f"fetch failed: {url}: {last!r}")


def _num(text: str | None) -> int | None:
    if not text:
        return None
    digits = text.replace(",", "").strip()
    return int(digits) if digits.isdigit() else None


def parse_page(page: str) -> list[dict]:
    """解析一个 trending 页面，返回仓库条目列表。"""
    articles = _ARTICLE_RE.findall(page)
    if not articles:
        # 正常的 trending 页面至少有一个 Box-row；一个都没有说明页面变了或被拦了
        if "Box-row" not in page:
            raise TrendingParseError("页面里找不到 Box-row，可能是结构变化或被反爬拦截")
        return []

    items: list[dict] = []
    for block in articles:
        head = re.search(r'<h2[^>]*>\s*<a[^>]*href="/([^"/]+)/([^"/]+)"', block)
        if not head:
            continue
        owner, name = head.group(1), head.group(2)

        desc_m = re.search(r'<p class="col-9[^"]*">\s*(.*?)\s*</p>', block, re.S)
        desc = html.unescape(re.sub(r"<[^>]+>", "", desc_m.group(1))).strip() if desc_m else ""

        lang_m = re.search(r'itemprop="programmingLanguage">([^<]+)<', block)
        lang = lang_m.group(1).strip() if lang_m else ""

        stars_m = re.search(r'href="/[^"]+/stargazers"[^>]*>.*?</svg>\s*([\d,]+)', block, re.S)
        forks_m = re.search(r'href="/[^"]+/forks"[^>]*>.*?</svg>\s*([\d,]+)', block, re.S)
        period_m = re.search(r"([\d,]+)\s*stars?\s*(today|this week)", block)

        items.append(
            {
                "full_name": f"{owner}/{name}",
                "url": f"https://github.com/{owner}/{name}",
                "desc": desc,
                "lang": lang,
                "stars": _num(stars_m.group(1)) if stars_m else None,
                "forks": _num(forks_m.group(1)) if forks_m else None,
                "stars_added": _num(period_m.group(1)) if period_m else None,
                "period": period_m.group(2) if period_m else None,
            }
        )
    return items


def fetch_trending(slug: str = "", since: str = "daily", languages: dict | None = None) -> list[dict]:
    url = f"{BASE}/{slug}?since={since}" if slug else f"{BASE}?since={since}"
    page = _get(url)
    items = parse_page(page)
    label = (languages or LANGUAGES).get(slug, slug or "all")
    for it in items:
        it["trending_lang"] = label
    return items


def collect(
    since_list: tuple[str, ...] = ("daily", "weekly"),
    languages: dict | None = None,
    workers: int = 8,
) -> dict[str, list[dict]]:
    """并发抓取 全站榜 + 各语言榜，返回 {"daily": [...], "weekly": [...]}（未去重）。"""
    langs = languages or LANGUAGES
    jobs = [(slug, since) for slug in langs for since in since_list]
    out: dict[str, list[dict]] = {s: [] for s in since_list}
    errors: list[str] = []

    def work(job):
        slug, since = job
        try:
            return since, fetch_trending(slug, since, langs)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{since}/{slug or 'all'}: {exc!r}")
            return since, []

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for since, items in pool.map(work, jobs):
            out[since].extend(items)

    # 全站榜都没抓到才算失败；局部语言页失败只记录
    for since in since_list:
        if not out[since]:
            raise RuntimeError(f"Trending {since} 全部抓取失败: {errors[:3]}")
    out["_errors"] = errors  # type: ignore[assignment]
    return out


def merge_rank(items: list[dict], top: int = 24, min_gain: int = 1, exclude: set[str] | None = None) -> list[dict]:
    """跨语言去重合并，按周期内新增 star 降序，取前 top 个。exclude 里的仓库会被跳过（黑名单）。"""
    skip = exclude or set()
    pool: dict[str, dict] = {}
    for it in items:
        fn = it["full_name"]
        gain = it.get("stars_added") or 0
        if gain < min_gain or fn in skip:
            continue
        if fn not in pool:
            pool[fn] = dict(it, sources=[it.get("trending_lang", "all")])
        else:
            cur = pool[fn]
            cur["sources"].append(it.get("trending_lang", "all"))
            if gain > (cur.get("stars_added") or 0):
                cur["stars_added"] = gain
    ranked = sorted(pool.values(), key=lambda x: (-(x.get("stars_added") or 0), x["full_name"]))
    return ranked[:top]


if __name__ == "__main__":  # 手动调试：python -m collector.trending
    data = collect()
    for s in ("daily", "weekly"):
        for i, it in enumerate(merge_rank(data[s]), 1):
            print(i, it["full_name"], it["stars_added"], it["stars"], it["lang"])
    print("errors:", data.get("_errors"))
    print(json.dumps(data["daily"][0], ensure_ascii=False))
