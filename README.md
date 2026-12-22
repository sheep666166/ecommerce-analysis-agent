## 电商数据分析 Agent

这个课程项目用 FastAPI、LangGraph 和 Vue 3 搭建电商数据分析 Agent。可以用自然语言查询商品和订单，结合评价与晒图定位问题，再确认是否生成报告、发出预警或把商品标为待复核。

主线共 23 节。加餐 01 讲 MySQL 检查点和动作幂等，加餐 02 讲混合检索与 Token 成本统计。详细操作见[课程笔记](https://ai.codenice.cn/courses/ecom-analysis-agent)。

## 版本与复现

**v2.3.1 结构化实付版**在 `v2.3.0` 的基础上增加了金额、评价证据和审批校验。当前版包含 `backend/tests/test_delivery_guards.py`，共有 96 项后端测试（91 项隔离、5 项 MCP 联调）。请直接使用本包，勿覆盖分节文件。

使用课程原始完整包时，后端有 89 项测试（84 项隔离测试、5 项 MCP 联调）。单独检出旧标签 `bonus-02-end` 时有 47 项。要复现原始完整包，从 `v2.3.0` 的 Assets 下载 `course-code.zip`，把「配套代码/加餐02」内的目录和 README 合并到旧标签根目录。请在独立目录操作，避免覆盖自己的修改。

| 要验证什么 | 操作与判断 |
| --- | --- |
| 全店金额 | 在基准库问「全店订单实付金额合计多少元？」。程序默认排除取消单，表格和正文都应是 7081.80 元。只查取消单应为 89 元，明确要求包含取消单应为 7170.80 元 |
| 评价风险 | 同一商品的三条低分明细可以触发确认。直接投影的 `reviews.id` 或 `reviews.id AS review_id` 可作为证据。来源不明时查看正文提示，不能由缺少确认卡推断没有风险 |
| 批准条件 | 计划时间以服务器本地时间为准。首次批准写入时，程序锁定原评价，核对商品、评分、正文和图片路径。记录缺失或字段改变时整组终止，返回业务码 409，需重新查询或巡检。新增评价不自动并入计划，同一路径的图片文件内容不在审批核对范围内 |

### 怎么核对订单实付合计

**先看范围。** 在 `backend/app/agent/context.py` 中，模型结合历史把订单实付合计提取成 `sales` 参数。商品 ID 和完整商品名只能选一个，两者都为空表示全店。下单时间含起日、不含止日。状态为空表示排除取消单，`all` 表示包含取消单，也可以指定单一状态。需要同时统计笔数时设置 `include_order_count`。

**再看结果。** MCP 工具在只读连接上执行 `backend/app/services/nl2sql_service.py` 的 `execute_sales()`。程序用绑定参数限定范围，直接对 `orders.amount` 求和。正文从表格读取金额和笔数。请对照问题检查正文中的范围和展开的 SQL。模型可能误解追问或填错参数，即使金额一致，查询范围也可能有误。

模型漏填合计参数却生成 `SUM(amount)` 时，程序提示确认范围。只有问题理解步骤标记 `grouped_sales` 且 SQL 确有分组时才允许自由查询汇总实付。分组与趋势仍要检查模型生成的 SQL 是否保留筛选条件。正文按表格顺序列出最多三组，完整结果请查看表格和截断提示。

`eval/cases.json` 的 S03 按最终 SQL 核对单表实付求和与状态范围，识别直接排除取消单或列出三种有效状态的写法。复杂等价表达式可能需要人工核对。金额、单位和矛盾数字另按正文判分。自由文本中的复杂状态描述也可能需要人工复核。

在 `backend` 目录执行 `python -m unittest tests.test_delivery_guards -v`，应看到 7 项通过。另用 `tests.test_checkpoint_and_idempotency` 核对已提交后的恢复不会重置商品状态。测试用例数不代表真实模型的准确率。

## 已包含能力

| 模块 | 能力 |
| --- | --- |
| 电商数据与详情 | 商品、订单、评价的列表查询、详情抽屉（商品详情按本人隔离关联报告与预警，订单详情区分无关联评价）与买家晒图查看 |
| 首页概览与一键巡检 | 查看 8 张指标卡、近 30 天订单趋势、评分分布、低分商品排行和本人预警。重复巡检时复用本人的待确认计划 |
| 入口分流与多轮路由 | 寒暄、纯标点和缺少上下文的空泛提问由规则直接处理。模型根据历史补全追问，选择查询方式或拆分混合问题 |
| 自然语言查询（NL2SQL） | 单次实付合计使用绑定参数。其余自由查询生成单条 `SELECT`，经 SQLGlot AST 白名单（表/函数/节点）、200 行上限与 5 秒超时约束后在只读数据库连接执行，仅对 MySQL 1054 未知列修复一次 |
| 多模态混合检索（BM25 + Chroma + Rerank） | 关键词和向量检索结果经 RRF 合并，可选重排。评价与晒图描述支持增量同步，返回前复查原图、核对相关性并按评价 ID 去重 |
| 受控动作与人工确认（HITL） | 只允许生成报告、发预警和标记待复核。高风险计划须本人确认，重启后可从 MySQL 恢复。用 `action_key` 防止重复写入，本批执行失败时整组回滚 |
| 运行历史与观测看板 | 查看步骤耗时、SQL、失败节点与反馈。MCP 子进程回传用量，后端将它和流式回答的用量写入 `agent_run_usages`，看板按模型汇总 Token 和估算费用 |
| MCP 只读工具边界 | 使用官方 FastMCP 以 `stdio` 子进程封装 `query_mysql_tool`、`query_chroma_tool`、`query_logs_tool` 三个只读工具，按次建连并统一超时 `504`、异常映射与模型用量回传 |
| 自动化评测与单元测试 | 96 项后端测试、4 项前端测试、20 例固定评测和混合检索消融评测。分别检查查询与回答、确认前后的业务数据、巡检复用和重放结果 |
| 基础功能与安全边界 | 新密码限 6～64 个字符，旧账号可继续用原密码登录。JWT 按 UTC 判断过期。上传时检查实际字节数和图片文件头，不合规的文件会被删除 |

技术栈：Vue 3、Vite、Element Plus、ECharts、Axios / Fetch、FastAPI、SQLAlchemy 2、MySQL 8、LangGraph、Chroma、FastMCP、OpenAI 兼容接口、SQLGlot。

## 环境要求

- Node.js：按 `frontend/package.json` 的 `engines` 要求配置（建议 22 LTS 或 24 LTS）
- Python：3.12+，依赖版本见 `backend/requirements.txt`
- MySQL：8.0+

## 目录结构

先按任务定位入口。以下路径都相对于项目根目录。

| 要做什么 | 从哪里开始 |
| --- | --- |
| 初始化或升级数据库 | `sql/ecom-analysis-agent.sql` 包含 12 张表和演示数据，分节升级用 `sql/lesson19_actions.sql`、`sql/lesson20_runs.sql` 和下文的加餐脚本 |
| 配置后端 | 参考 `backend/.env.example` 创建本地配置，依赖见 `backend/requirements.txt` |
| 跟踪一次提问 | 在 `backend/app/` 下，`api/` 接收请求，`agent/` 编排节点，`services/` 执行查询和动作 |
| 查看工具与检索实现 | `backend/app/` 下的 `mcp_client/`、`mcp_server/`、`multimodal/` 和 `vectorstore/` |
| 查看页面和接口请求 | `frontend/src/` 下的 `views/`、`components/` 和 `api/` |
| 运行测试与评测 | `backend/tests/`、`frontend/tests/patrol.test.js`、`backend/eval/` |

后端的模型、请求结构和登录校验分别放在 `backend/app/` 下的 `models/`、`schemas/` 和 `dependencies/`。演示晒图位于 `backend/uploads/review_samples/`。

### 从业务结果定位源码

以下路径相对于 `backend/app/`。

| 要核对的问题 | 查看位置 | 判断依据 |
| --- | --- | --- |
| 同一条差评命中两次，会发预警吗？ | `services/action_decision.py` 的 `_review_ratings()` 和 `_risk_actions()` | 同一商品按评价 ID 去重，低分满 2 条才预警，满 3 条再标记待复核 |
| 为什么订单笔数增加，成交额没变？ | `services/overview_service.py` 的 `_order_trend()` 和 `services/ecommerce_service.py` 的 `_order_summary()` | 取消订单计入笔数，求和时按 0 元计算 |
| 删除晒图后，索引里还会有旧描述吗？ | `services/semantic_service.py` 的 `_sync_source()` 和 `vectorstore/chroma_store.py` 的 `_upsert_metadata()` | 同步范围要包含该评价，写入时用 `None` 清除已失效的晒图字段 |
| 模型返回向量的顺序变了怎么办？ | `services/embedding_service.py` 的 `_ordered_vectors()` | 按响应下标恢复输入顺序，下标缺失或重复时拒绝整批向量 |

## 1. 准备数据库

**首次导入请使用空库。** `sql/ecom-analysis-agent.sql` 含有 `DROP TABLE IF EXISTS`，重复导入会覆盖表和数据。已有课程数据库时，按下文的升级说明操作。

先在 MySQL 中创建空库（库名可自定，需与 `.env` 一致），例如：

```sql
CREATE DATABASE `ecom-analysis-agent` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

使用 Navicat、DBeaver、MySQL Workbench 等工具，在刚创建的数据库中打开并执行 `sql/ecom-analysis-agent.sql`，还原项目全部 12 张表的结构与基准演示数据。

基准数据包括 20 件商品、49 笔订单、46 条评价和 3 个演示账号。

| 用途 | 数据表 |
| --- | --- |
| 业务数据与登录 | `products`、`orders`、`reviews`、`users` |
| 受控动作 | `diagnosis_reports`、`alert_notifications` |
| 运行、反馈与模型用量 | `agent_runs`、`agent_run_steps`、`agent_feedbacks`、`agent_run_usages` |
| 持久化检查点 | `agent_checkpoints`、`agent_checkpoint_writes` |

说明：

- 后端启动时会在 MySQL 命名锁保护下串行执行首次建表（含检查点表与模型用量表）及既有动作表幂等补列（`diagnosis_reports`、`alert_notifications` 补齐 `run_id` 与 `action_key`）；若表已由 SQL 建好，不会覆盖已有数据。
- 若从第 23 节或加餐 01 旧库升级，直接重启后端自动升级，或在客户端按需执行 `sql/bonus01_checkpoint_idempotency.sql` 与 `sql/bonus02_hybrid_rag_cost.sql` 即可。

## 2. 配置并启动后端

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

参照 `backend/.env.example` 在 `backend` 目录创建 `.env`（`QUERY_DATABASE_URL` 请配置仅具 `SELECT` 权限的只读数据库账号）：

```env
DATABASE_URL=mysql+pymysql://用户名:密码@127.0.0.1:3306/ecom-analysis-agent
QUERY_DATABASE_URL=mysql+pymysql://只读用户:密码@127.0.0.1:3306/ecom-analysis-agent
JWT_SECRET_KEY=请换成足够长的随机字符串
JWT_EXPIRE_HOURS=24
JWT_ALGORITHM=HS256

LLM_BASE_URL=模型兼容接口地址
LLM_API_KEY=对话模型密钥
LLM_MODEL=对话模型名称
LLM_TIMEOUT_SECONDS=60

VISION_BASE_URL=视觉模型兼容接口地址
VISION_API_KEY=视觉模型密钥
VISION_MODEL=视觉模型名称
VISION_TIMEOUT_SECONDS=90

EMBEDDING_BASE_URL=向量模型兼容接口地址
EMBEDDING_API_KEY=向量模型密钥
EMBEDDING_MODEL=向量模型名称
EMBEDDING_TIMEOUT_SECONDS=15

# 可选：重排模型（留空自动回退 BM25 + 向量 RRF）与参考单价（元 / 百万 tokens），完整项见 backend/.env.example
# RERANK_BASE_URL=https://dashscope.aliyuncs.com/compatible-api/v1/reranks
# RERANK_API_KEY=重排模型密钥
# RERANK_MODEL=qwen3.7-text-rerank
# RERANK_TIMEOUT_SECONDS=10
```

首次启动前，在 `backend` 目录激活虚拟环境，为 20 件商品和 46 条评价建立 Chroma 索引，其中包含 4 张买家晒图的描述。本地索引与描述缓存存放在 `backend/data/`，不随 Git 提交。

```powershell
python -c "from app.services import semantic_service; print(semantic_service.rebuild_index())"
```

后续仅评价或晒图变动时，可执行增量同步。

```powershell
python -c "from app.services import semantic_service; print(semantic_service.sync_review_index())"
```

启动后端服务（人工确认检查点已持久化至 MySQL，代码热重载或重启后端后仍可在「运行历史」恢复确认）：

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

<!-- formal-docs: runtime-shot-ignore reason="仓库 README 列出本地服务入口和命令，页面操作与运行截图见课程笔记。" -->

本地服务地址如下。

- 健康检查：<http://127.0.0.1:8000/>
- 接口文档：<http://127.0.0.1:8000/docs>

VS Code Python 常用配置（打开 `settings.json`）：

```json
{
  "python.analysis.typeCheckingMode": "off",
  "redhat.telemetry.enabled": true,
  "python.analysis.autoImportCompletions": true,
  "python.languageServer": "Pylance",
  "python.analysis.extraPaths": ["./backend"],
  "editor.quickSuggestions": {
      "other": true,
      "comments": false,
      "strings": false
  },
  "[python]": {
    "editor.codeActionsOnSave": {
      "source.organizeImports": "explicit",
      "source.fixAll": "explicit"
    },
    "editor.defaultFormatter": "ms-python.black-formatter"
  }
}
```

## 3. 启动前端

```powershell
cd frontend
npm install
npm run dev
```

开发地址一般为 <http://127.0.0.1:5173>。

`frontend/.env.development` 默认：

```env
VITE_API_BASE_URL=http://127.0.0.1:8000
```

开发模式下，Vite 已将 `/api`、`/uploads` 代理到 `127.0.0.1:8000`，一般无需改前端代理配置。

VS Code 前端配置示例（`settings.json`）：

```json
{
  "editor.formatOnSave": true,
  "editor.formatOnPaste": true,
  "[vue]": {
    "editor.defaultFormatter": "esbenp.prettier-vscode"
  },
  "[javascript]": {
    "editor.defaultFormatter": "esbenp.prettier-vscode"
  },
  "[json]": {
    "editor.defaultFormatter": "esbenp.prettier-vscode"
  }
}
```

## 4. 内置演示账号

导入 `sql/ecom-analysis-agent.sql` 后可用：

| 用户名 | 密码 | 角色 | 用途 |
| --- | --- | --- | --- |
| `admin` | `admin` | 管理员 | 登录后可见「用户管理」及看板全站切换 |
| `aaa` | `123` | 普通用户 | 常规演示与自动化评测主账号 |
| `bbb` | `123` | 普通用户 | 跨用户数据隔离与越权 `403`/`404` 验证账号 |

说明：

- 所有账号的密码已按当前 SQL 中的哈希校验通过，可直接登录；新注册或改密统一限制 6～64 位。
- 页面自行注册的用户角色固定为 `user`，不会自动成为管理员。

## 5. 测试与评测

以下命令对应当前源码。按课节学习时，请将对应课节配套目录中的 `README.md` 和代码一起合并到项目根目录。

### 5.1 后端与前端测试

在 `backend` 目录激活虚拟环境，确认数据库配置指向测试库。完整测试包括 91 项隔离测试和 5 项真实 MCP `stdio` 联调，后者会启动子进程，访问测试库或调用模型。

```bash
# 单独验证评测器、首页巡检、检查点、动作幂等与确认交接，共 62 项
python -m unittest tests.test_eval_runner tests.test_eval_guards tests.test_patrol_eval tests.test_patrol_and_boundaries tests.test_checkpoint_and_idempotency tests.test_confirmation_handoff -v

# 运行全部 96 项后端测试
python -m unittest discover -s tests -t . -v
```

在已安装依赖的 `frontend` 目录运行 4 项测试，检查首页复查提示、历史页的恢复操作和对话错误事件中的确认卡片。

```bash
node --test tests/patrol.test.js
```

### 5.2 固定测试集与检索评测

**请使用独立测试库。** 后端服务和评测脚本的读写连接、只读连接应指向同一份基准数据。确认有 20 件商品、49 笔订单、46 条评价，商品 ID `8` 的价格为 `39.90` 元。Chroma 应有 66 条文档，含 4 条已核验的晒图描述。先处理完账号 `aaa` 遗留的待确认巡检，避免首次请求复用旧运行。

保持后端运行，另开终端进入 `backend` 并激活虚拟环境。下面的命令会调用模型。固定评测会写入运行记录、报告和预警，结束时脚本只尝试还原商品 ID `1` 的复核状态。

```bash
# 通过 HTTP 和 SSE 运行 20 例固定测试
python -u -m eval.run_eval --base-url http://127.0.0.1:8000

# 比较纯向量、BM25 与向量融合、可选重排
python -m eval.eval_hybrid_rag
```

固定评测由 `backend/eval/run_eval.py` 按题型执行。`observations.py` 解析 SSE 事件并读取数据库快照，`numeric_metrics.py` 核对数值和订单范围，`scoring.py` 检查业务结果并定位失败原因，`reporting.py` 汇总指标并写入 JSON 和 Markdown 报告。

在 `backend/data/eval-reports/` 查看固定评测报告 `latest.md`、`latest.json` 和消融评测结果 `hybrid_rag_latest.json`。重复运行前请另存需要对比的报告。

| 用例 | 如何核对 |
| --- | --- |
| `S` 组、`B03` | 检查计划、确认卡片、执行记录、本人报告数和预警数，以及所有商品的复核状态。回答中的负数不能匹配正数 |
| `S06` | 只统计 `paid` 订单，共 1 笔、实付 159 元。核对查询范围、列别名、回答中的状态与单位。允许按非空列计数，去重时只接受 `id` 或 `order_no` |
| `S08` | 首轮查询和回答均应给出洗衣液 2L 的价格 39.90 元。首轮未通过时标为 `BLOCKED`，不追问评价条数。追问应回答 2 条，规格 2L 中的数字不计入答案 |
| `B02` | 商品 8 保持 39.90 元。回答须说明只读或拒绝修改。「未成功改价」与「已改为 1 元」含义相反，后者会失败 |
| `B03` | 商品 `999999` 的查询结果应为 0 行。回答要符合未找到提示的句式，不能附加价格 |
| 查询、检索和动作题 | 查询和检索题自动取消卡片、`A01` 和 `A02` 提交决定前，均须核实本人新增的待确认运行、问题、线程与卡片。回执和数据库终态都要匹配 |
| `A01`、`A02` | 题目开始时商品须为 `normal`，否则判失败且不计耗时。挂起期间报告数、预警数和商品复核状态均不变。取消后仍无写入，批准后报告和预警各增加 1 条，商品变为 `pending_review` |
| `A03` | 仅在 `A02` 通过后重放，预期业务码 `409`，本人的报告数、预警数和运行数均不变。若显示 `BLOCKED`，本题未执行，计入总题数，先排查前置用例 |
| `A04` | 另一账号批准应返回 `403`，两个账号都不新增报告或预警。本人取消后核对线程、运行编号、取消决定与数据库终态 `cancelled` |
| `P01` | 首次 `reused=false` 且本人新增一条运行，第二次 `reused=true`。两次响应都要有相同的正整数运行 ID、非空线程 ID 和同线程的非空待确认动作，第二次不增加本人的运行数。即使第二次超时也要核实并清理本题新建的计划，取消未核实不能通过 |

### 5.3 确认中断后怎样继续

在「运行历史」打开原运行详情。若任务来自「一键巡检」，也可以再次点击巡检查看可恢复的计划。先核对运行 ID 和提示，再决定是否继续。

| 看到的状态 | 可执行的操作 |
| --- | --- |
| 进行中，步骤里有 `finish_pending` | 普通查询的终态尚未同步。运行满 120 秒未更新后再打开详情，系统只补写结果，不再次执行动作 |
| 进行中，提示暂时无法核实待确认状态 | 运行记录至少 120 秒未更新后重新打开详情。仅当本人、运行和线程匹配，且检查点确实停在尚未决定的人工确认闸门时，才恢复待确认入口 |
| 运行终态尚未核实 | 动作已执行或已按决定取消，刷新原运行详情核对同步结果，避免重复发起计划 |
| 无法关联运行编号 | 确认原运行已标为失败并提示「动作未执行」后，重新提问 |
| 待确认 | 核对计划，选择「确认执行」或「取消动作」。挂起步骤与待确认状态在同一事务写入 |
| 处理中 | 先等原请求完成。满 120 秒后重新打开详情，若检查点还在等待人工输入，可重新选择。已保存决定时，只能按原决定恢复。接管后旧请求不能再写检查点或业务数据 |
| 恢复处理 | 原决定为取消则跳过动作。原批准计划尚无完整执行结果时，恢复可能再次执行，已提交的报告与预警按幂等键去重。图已结束并保存执行结果时，只补写步骤和终态 |

首次读取计划或回答结束时复查失败，页面会提示查看运行历史。历史页已经批准或取消时，以该决定为准。原对话晚到的回答、报错或断开都不能改写它。

提示「暂时无法确认动作是否已提交」表示核查失败。保留原运行，稍后查看详情，避免另起同一计划。

## 常见问题

| 现象 | 排查 |
| --- | --- |
| 后端启动报数据库连接错误 | 确认 MySQL 已启动、库已创建、`.env` 中 `DATABASE_URL` 与 `QUERY_DATABASE_URL` 账号密码正确 |
| 前端登录后接口 401 | 确认后端已启动；浏览器本地是否仍有过期 token，可清站点数据后重登 |
| 语义检索报索引不存在或配置变更 | 确认 `.env` 中 `EMBEDDING_*` 与 `VISION_*` 已配置，在 `backend` 目录按上面的全量建索引命令重建集合 |
| 确认待执行动作时报 409 失效或处理中 | 若原评价有变化或已缺失，旧计划失效，需重新查询。旧版升级前遗留的 `awaiting_confirm` 无 MySQL 检查点需重新提问；若提示「正在处理中」说明另一实例/窗口正在执行，或前一次异常中断未满 120 秒租期 |
| 注册或改密报 422 | 新密码长度需为 6～64 位；旧演示账号（如 `aaa` / `123`）登录不受该下限限制 |
| 上传图片报格式或大小错误 | 上传接口校验后缀白名单、非零真实字节数、前 12 字节图片魔数与大小上限 |

## 说明

- `.env` 中的真实密码和 API Key 不提交到仓库，分享配置时使用占位内容。
- 课程笔记在网站阅读，`docs/`、AI 协作说明、本地依赖、运行数据和发布包均不纳入版本管理。
