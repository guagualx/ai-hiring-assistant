# AI 智能招聘评估系统

面向 HR 的 AI 招聘决策 Copilot：创建岗位、AI 生成岗位画像、批量上传候选人 PDF 简历、AI 生成候选人画像、基于画像的匹配评分与结构化评估报告，并提供招聘漏斗、HR 决策与长期招聘知识库。

## 核心定位

所有 AI 分析结果（岗位画像、候选人画像、匹配报告、分析历史）全部持久化保存，不是一次性回答，而是企业招聘过程中的长期数据资产：

```
用户输入 → AI 分析 → 结构化数据入库 → 形成长期资产 → 支撑后续招聘流程
```

## 功能一览

1. **岗位画像**：AI 从 JD 生成长期岗位画像——岗位类型、核心能力权重（总和 100）、必须技能、加分技能、隐性要求、招聘风险、画像摘要，全部持久化。
2. **候选人画像**：批量上传 PDF，PyMuPDF 提取文本，AI 生成候选人画像——技能、工作/项目经历、AI 标签、优劣势、风险、真实性分析、推荐方向；按文件内容去重，一次解析可跨岗位复用。
3. **画像对画像匹配**：岗位画像 × 候选人画像 → 六维评分（技能 30% / 项目 25% / 经验 20% / 学历 10% / 深度 10% / 潜力 5%），匹配结果保存双方画像快照，历史报告不因画像更新而失真。
4. **候选人排序**：按综合分降序排名，推荐结论按阈值自动映射（≥80 建议面试 / 60-79 进一步考察 / <60 暂不推荐），每行可展开查看 AI 推荐理由。
5. **AI 评估报告**：六维雷达图、稳定性评估、简历真实性分析（含面试验证主题）、岗位适配总结、优势/不足/风险、推荐面试问题；报告已合并进候选人页。
6. **招聘管理 Dashboard**：招聘漏斗（收到简历 → 高匹配 → 推荐面试 → 邀约面试/已淘汰/待确认，HR 决策实时联动）、岗位状态（招聘中/已完成/暂停）、最近分析动态。
7. **HR 决策**：候选人标记为待确认/邀约面试/已淘汰，漏斗"待确认"实时联动。
8. **知识库与历史**：岗位详情页（画像 + 关联候选人）、候选人详情页（画像 + 参与岗位 + 历史匹配记录 + 分析历史），随时回看。
9. **账号体系**：系统需要登录才能使用；支持**注册新账号**，也支持 `backend/.env` 配置的管理员账号（默认 admin / 123456，请修改）。
10. **账号数据隔离**：每个账号只能看到自己创建的岗位、候选人、匹配报告与分析记录；同一份简历在不同账号下各自独立，互不串数据。
10. **实用功能**：排名页支持按姓名搜索、按推荐结论筛选；候选人页可保存备注（面试时间/联系方式）并一键导出评估报告 PDF；首页可一键备份数据库。

## 技术栈

- 后端：Python 3.12 + FastAPI + SQLAlchemy 2.0 + SQLite + PyMuPDF + OpenAI SDK
- 前端：Vue 3 + Vite + Vue Router + Axios + ECharts
- AI：统一 `LLMProvider` 接口，OpenAI 兼容 API，支持 DeepSeek / OpenAI / 其他兼容服务

## 快速启动

### 1. 启动后端

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate            # Windows
pip install -r requirements.txt
copy .env.example .env            # Windows；macOS/Linux 用 cp
# 编辑 .env，填写 LLM_API_KEY（见下方说明）
python run.py
```

后端启动于 `http://127.0.0.1:8090`，API 文档见 `http://127.0.0.1:8090/docs`。

### 2. 配置 LLM API Key

系统使用 OpenAI 兼容接口，未配置 Key 时 AI 相关接口返回 503，页面会显示配置提示。

`.env` 中二选一：

```ini
# DeepSeek（国内推荐）
LLM_API_KEY=sk-xxx
LLM_BASE_URL=https://api.deepseek.com
LLM_MODEL=deepseek-chat

# 或 OpenAI
LLM_API_KEY=sk-xxx
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
```

修改配置后需重启后端。

登录账号也在 `.env` 中配置：

```ini
APP_USERNAME=admin
APP_PASSWORD=123456   # 请改成自己的密码
```

未配置 `APP_PASSWORD` 时无需登录（本地开发模式），但注册账号后仍可用注册账号登录。

### 3. 启动前端（二选一）

**开发模式（热更新）**

```bash
cd frontend
npm install
npm run dev
```

访问 `http://127.0.0.1:5173`（`/api` 已代理到 8090）。

**生产模式（单进程演示，推荐）**

```bash
cd frontend
npm install
npm run build
```

构建产物 `frontend/dist` 由后端自动托管，直接访问 `http://127.0.0.1:8090`。

## 演示流程

1. **创建岗位**：填写岗位名称与 JD，AI 生成岗位画像（类型/能力权重/技能/风险），点击"查看岗位画像"进入岗位详情页。
2. **上传简历**：选择岗位，批量选择 PDF 简历；相同简历再次上传会自动复用画像（提示"已复用画像"），不重复调用 AI。
3. **候选人画像**：点击候选人姓名进入画像页，查看 AI 标签、技能、项目经历、优劣势、真实性分析与推荐方向。
4. **自动评估**：简历上传后自动完成"岗位画像 × 候选人画像"匹配，无需手动操作；如需刷新某位候选人的报告，在排名页点该行的"重新评估"。
5. **候选人页**：点候选人进入一页式详情——简历分析（技能/经历/标签）+ 匹配报告（雷达图/稳定性/真实性/优劣势/面试题）；可保存备注、一键导出 PDF 报告。

## 数据库设计

8 张表，全部 AI 生成内容持久化：

| 表 | 说明 |
|---|---|
| positions | 岗位 + JD + 基础解析结果 + 招聘状态 |
| job_profiles | 岗位画像（类型/能力权重/必须技能/加分技能/隐性要求/招聘风险） |
| candidates | 候选人 + 简历解析结果 + 文件 hash（去重）+ HR 决策 + 备注 |
| candidate_profiles | 候选人画像（技能/经历/项目/AI 标签/优劣势/真实性/推荐方向） |
| position_candidates | 岗位-候选人多对多关联 |
| match_results | 匹配结果（六维评分/报告/双方画像快照） |
| analysis_history | 分析历史（每次 JD/简历/匹配分析均可查询） |
| users | 注册用户（用户名 + 加盐密码哈希） |

启动时自动执行幂等迁移（旧版 evaluations/analysis_tasks 表升级为 match_results/analysis_history，数据回填，不删除任何数据）。

## API 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | 健康检查（含 `llm_configured`） |
| POST | `/api/auth/login` | 登录（返回 Token，其余接口需携带 Bearer Token） |
| POST | `/api/auth/register` | 注册新账号（注册后自动登录） |
| GET | `/api/dashboard/stats` | 岗位数、候选人数、分析任务数 |
| GET | `/api/dashboard/activity?limit=` | 最近分析动态 |
| GET | `/api/analysis-history` | 分析历史查询（按岗位/候选人/类型筛选） |
| GET | `/api/positions/{id}/funnel` | 招聘漏斗五层数据 |
| POST | `/api/positions` | 创建岗位并自动生成岗位画像 |
| GET | `/api/positions` / `/api/positions/{id}` | 岗位列表 / 详情 |
| GET | `/api/positions/{id}/profile` | 岗位画像详情（含关联统计） |
| POST | `/api/positions/{id}/analyze` | 手动重新生成岗位画像 |
| PATCH | `/api/positions/{id}/status` | 更新岗位状态 |
| DELETE | `/api/positions/{id}?cleanup_resumes=true` | 删除暂停/已完成的岗位；`cleanup_resumes=true` 时同时删除候选人简历文件 |
| POST | `/api/positions/{id}/candidates` | 批量上传 PDF（按内容 hash 去重复用画像） |
| GET | `/api/candidates?position_id=` | 候选人列表 |
| GET | `/api/candidates/{id}` | 候选人详情 |
| GET | `/api/candidates/{id}/profile` | 候选人画像详情（含参与岗位与历史匹配） |
| POST | `/api/candidates/{id}/analyze` | 手动重新生成候选人画像 |
| PATCH | `/api/candidates/{id}/decision` | HR 决策 |
| PATCH | `/api/candidates/{id}/note` | 保存候选人备注 |
| POST | `/api/positions/{id}/evaluate` | 一键匹配评分（画像对画像） |
| POST | `/api/positions/{id}/evaluate?force=true` | 重新评估全部候选人（默认跳过已有报告者，省钱） |
| GET | `/api/positions/{id}/ranking` | 候选人排名 |
| GET | `/api/positions/{pid}/candidates/{cid}/report` | 指定岗位 × 候选人的评估报告 |
| GET | `/api/positions/{pid}/candidates/{cid}/report.pdf` | 导出评估报告 PDF |
| GET | `/api/candidates/{id}/report` | 兼容旧链接（仅单一岗位匹配时可用） |
| DELETE | `/api/candidates/{id}` | 删除候选人（含画像/报告/关联/简历文件） |
| POST | `/api/dashboard/backup` | 一键备份数据库到 data/backups/ |
| GET | `/api/tasks/{id}` | 分析任务状态轮询 |

所有 AI 分析均为异步任务，前端通过 `GET /api/tasks/{id}` 轮询状态（`pending/processing/success/failed`）。

## 测试

```bash
cd backend
pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pytest -q
```

覆盖：PDF 提取、加权评分与阈值、LLM JSON 重试、无 Key 503、登录鉴权、数据库幂等迁移与回填、报告 PDF 导出、数据备份、候选人备注，以及「建岗 → 岗位画像 → 上传简历（去重复用/失败重试）→ 候选人画像 → 跨岗位匹配 → 排名 → 报告 → 漏斗/决策/历史」完整闭环（注入假 LLM，无需真实 Key）。

真实模型端到端演示：

```bash
cd backend
.venv\Scripts\python.exe scripts\demo_e2e.py
```

## 目录结构

```
backend/
  app/
    routers/        # 岗位/候选人/评估/任务/Dashboard/登录 API
    services/       # LLM 统一接口、PDF/OCR、画像解析、画像匹配、后台任务
    models.py       # 8 张表（见上）
    prompts.py      # 岗位画像/候选人画像/匹配评分/聊天助手提示词
    config.py       # 环境配置
  storage/resumes/  # 上传的 PDF
  scripts/demo_e2e.py
  tests/            # pytest
frontend/
  src/views/        # Dashboard / 岗位创建 / 岗位分析 / 简历上传 / 候选人排名 / 候选人页（简历分析+匹配报告）
  src/components/   # 雷达图、评分卡、漏斗、加载动画等
```

## 常见问题

- **503「未配置 LLM API Key」**：复制 `backend/.env.example` 为 `backend/.env` 并填写 Key，重启后端。
- **「扫描件暂不支持」**：当前未启用 OCR 引擎，请上传文本型 PDF；接口已预留，后续接入 PaddleOCR/Tesseract 即可。
- **LLM 返回非法 JSON**：自动重试 1 次，仍失败则任务标记 failed 并在页面展示错误。
- **数据存储**：SQLite 位于 `backend/data/app.db`，上传文件位于 `backend/storage/`，均已 gitignore。

## 后续可扩展方向

多租户、OCR 引擎接入、Word/网页版简历、评分规则可配置化、排名导出 Excel、候选人横向对比、面试安排流程。
