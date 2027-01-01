# GitHub 每日热榜（github-star-daily）

一个每天自动更新的静态网页：抓取 GitHub Trending 日榜 / 周榜，聚合去重后按「领域」归类，每个仓库配一句中文简介，点击标题直达 GitHub 原仓库。

**页面完全静态、单文件、零外部依赖**（无 CDN、无外链字体、无后端），双击 `site/index.html` 就能看，也可以原样丢到 Cloudflare Pages / GitHub Pages。

## 一、目录结构

```
github-star-daily/
├─ collector/
│  ├─ trending.py   # 抓取并解析 github.com/trending（全站 + 19 个语言分区，daily/weekly）
│  ├─ run.py        # 采集入口：抓取 → 去重排序 → 写 data/daily/<date>.json → 重建页面
│  ├─ build.py      # 把榜单数据与简介/领域合并，产出 site/index.html 与 site/api/latest.json
│  └─ render.py     # 单文件 HTML 模板（内联 CSS + 原生 JS，hash 路由：今日/本周 + 领域筛选）
├─ data/
│  ├─ daily/2027-01-01.json   # 每日一期，一天一个文件，可直接 git diff
│  ├─ summaries.json          # 仓库 → 中文简介 / 领域 / 标签（人工或 AI 维护的缓存）
│  ├─ domains.json            # 领域定义（id、名称、颜色、emoji）
│  └─ blocklist.json          # 不收录的仓库（如已停更、刷榜），key 为 owner/name
├─ site/
│  ├─ index.html              # 生成物：单文件页面（含全部历史期数据）
│  └─ api/latest.json         # 最新一期机器可读数据（留给以后做图表/小程序）
└─ .github/workflows/daily.yml  # 每天 UTC 01:00（北京 09:00）自动采集 + 部署
```

## 二、本地运行

只依赖 Python 标准库（3.10+）：

```bash
cd github-star-daily
python -m collector.run                 # 抓今天这一期并重建页面
python -m collector.run --force         # 同一天强制重抓
python -m collector.run --date 2027-01-01 --top 24   # 指定期号 / 每榜收录数量
```

- **幂等**：`data/daily/<date>.json` 已存在时默认跳过抓取，只重建页面；要重抓加 `--force`。
- 抓取是全站榜 + 19 个语言分区 × daily/weekly 共 40 个页面，并发 8 路，约 20–40 秒。
- 全站榜全部失败会直接抛异常，不会静默产出空榜；单个语言分区失败只打印警告。

## 三、数据和「简介」怎么来的

1. `trending.py` 解析 trending 页面，拿到每个仓库的：`stars`（总星）、`stars_added`（今日/本周新增）、`lang`、`desc`（英文描述）。
2. `run.py` 把所有语言分区合并、按 `full_name` 去重（同一仓库多次出现取最大增量），剔除 `blocklist.json` 里的仓库，按 `stars_added` 降序取前 24。
3. `build.py` 用 `summaries.json` 给每个仓库补上：**中文简介**、**领域**、**标签**；简介缺失时自动降级为仓库英文描述，所以漏写的仓库不会开天窗。
4. `render.py` 把全部期次的数据内联进一个 HTML：JS 根据 hash（`#daily` / `#weekly` / `#daily/security`）切换榜单与领域筛选，纯前端过滤，无请求。

**每天出现新仓库怎么办？** 榜单每天都会冒出新面孔，`summaries.json` 里没有的就先显示英文描述。有两种补法：
- 人工：把新仓库加进 `summaries.json`（`domain` 取 `domains.json` 里的 id），重跑 `python -m collector.build` 即可；
- 自动：给 `summaries.json` 接一个 LLM（任意 OpenAI 兼容接口）批量生成中文简介与领域，再落盘——这是下一步可以加的 `collector/summarize.py`。

## 四、部署（GitHub Actions 采集 + GitHub Pages 发布，Cloudflare 备用）

**主站：GitHub Pages**（国内一般可直连，需要仓库为 Public）

1. 把本目录推到 GitHub 仓库，仓库 Settings → General → 最下方把 Visibility 改为 Public（仓库内没有任何密钥）。
2. Settings → Pages → Build and deployment → Source 选 **GitHub Actions**（只需点一次）。
3. 之后 `daily.yml` 每次运行：`collect` 作业抓数据、重建 `site/`、提交并推送；`deploy` 作业用 `actions/upload-pages-artifact` + `actions/deploy-pages` 把 `site/` 发布到 Pages。
4. 访问 `https://<用户名>.github.io/<仓库名>/`。要把站点放到自定义域名，可在 Settings → Pages → Custom domain 里填。

**备用：Cloudflare Workers（Git 集成）**——`https://github-star-daily.<子域>.workers.dev`，仓库根目录 `wrangler.jsonc` 已声明 `assets.directory = ./site`，Cloudflare 连上 GitHub 仓库后每次 push 自动 `npx wrangler deploy`，无需手填密钥。`*.workers.dev` 在国内常被 DNS 污染，一般需代理访问，所以仅作备用。想绑定自己的域名：Cloudflare 里 Add a domain → 改 NS → 该 Worker 的 Domains & Routes 里加 Custom Domain 即可。

## 五、已知限制

- GitHub Trending 没有官方 API，是解析 HTML 得到的；页面结构变化时会抛 `TrendingParseError` 并让任务失败（会有邮件提醒），需要按新结构修 `parse_page()`。
- Trending 的「stars today / this week」是 GitHub 自己的统计口径（rolling 窗口），不是精确的 UTC 自然日；如需精确全站日增，可另加 GH Archive 的 `WatchEvent` 聚合作为独立数据源（见会话中的方案讨论）。
- 榜单数字随抓取时刻变化，同一天重抓可能略有出入。
