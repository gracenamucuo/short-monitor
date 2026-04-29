# YouTube Shorts Catcher

一个自用的 YouTube Shorts 对标视频抓取与管理工具。

## 当前能力

- 关键词管理
- 对标账号管理
- 统一视频库与来源关系
- `/videos` 视频工作台
- `/fetch` 手动抓取控制台
- `mock` 与 `youtube_api` 双 provider
- 抓取规则与前置过滤
- 每个关键词 / 每个账号的永久默认抓取规则
- 本地自动定时抓取

## 本地启动

建议使用虚拟环境：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

复制环境变量示例：

```powershell
Copy-Item .env.example .env
```

启动服务：

```powershell
uvicorn app.main:app --reload
```

浏览器打开：

```text
http://127.0.0.1:8000
```

## 环境变量

当前支持：

- `APP_NAME`
- `APP_DEBUG`
- `APP_DATABASE_PATH`
- `YOUTUBE_API_KEY`
- `YOUTUBE_KEYWORD_MAX_RESULTS`
- `YOUTUBE_ACCOUNT_MAX_RESULTS`
- `AUTO_FETCH_ENABLED`
- `AUTO_FETCH_KEYWORD_INTERVAL_MINUTES`
- `AUTO_FETCH_ACCOUNT_INTERVAL_MINUTES`

## 数据库

应用启动后会自动创建：

```text
data/app.db
```

如果已有旧库结构，启动时会自动补齐新增列，不需要手动删库。

## 手动抓取

打开 `/fetch` 后可以：

- 选择抓取对象：关键词 / 对标账号
- 选择抓取范围：单个 / 全部启用
- 选择数据源：`mock` / `youtube_api`
- 配置本次抓取规则
- 执行抓取并在页面下方查看 `fetch_runs` 记录

说明：

- `mock` 适合测试流程
- `youtube_api` 适合抓真实数据
- 抓取结果会继续写入现有的 `videos / video_sources / user_video_states / fetch_runs`

## 真实 YouTube API

如需抓取真实数据，请先在 `.env` 中配置：

```text
YOUTUBE_API_KEY=your_api_key_here
YOUTUBE_KEYWORD_MAX_RESULTS=5
YOUTUBE_ACCOUNT_MAX_RESULTS=10
```

建议本地联调最小流程：

1. 在 `/keywords` 只启用 1 个关键词
2. 在 `/accounts` 只启用 1 个账号
3. 打开 `/fetch`
4. 先用 `单个 + youtube_api`
5. 到 `/videos` 检查是否成功入库
6. 重复抓一次，确认相同 `youtube_video_id` 不会重复入库

## 抓取规则

当前支持这些规则：

- `recent_days`
- `min_views`
- `min_like_rate`
- `min_comment_rate`
- `shorts_only`
- `short_confidence_threshold`
- `max_results`

规则优先级：

```text
系统默认
-> 来源默认（关键词 / 账号自己的默认规则）
-> 本次临时修改
```

不符合规则的视频不会写入主 `videos` 表，过滤过程会写入 `fetch_runs.debug_info`。

## 自动定时抓取

项目内置基于 APScheduler 的本地调度器，运行在当前 FastAPI 进程内，不需要 Redis、Celery 或额外服务。

自动抓取行为：

- 自动抓取所有启用关键词
- 自动抓取所有启用账号
- provider 固定为 `youtube_api`
- 每个来源优先使用自己的默认抓取规则
- 没有单独规则的来源回退到系统默认规则

最小验证流程：

1. 在 `.env` 中配置 `YOUTUBE_API_KEY`
2. 重启应用
3. 打开 `/settings`
4. 启用“自动抓取”
5. 把关键词和账号抓取间隔先调成较短分钟数做本地验证
6. 等待到时间后，到 `/fetch` 查看是否新增 `youtube_api` 抓取记录
7. 再到 `/videos` 检查视频是否继续入库

## 评分

当前包含 `hot_score v1`，基于：

- 播放量
- 点赞率
- 评论率
- 发布时间新鲜度
- 是否 Shorts

如需对已有视频重算分数，可运行：

```powershell
python scripts/recalculate_hot_scores.py
```
