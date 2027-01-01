# NCU-TLDR

NCU-TLDR 是中央大學課程評價與資訊整理平台，目前處於產品驗證與快速迭代階段。

核心目標是讓學生快速找到可理解、可比較的課程資訊，並透過校內信箱驗證維持內容品質。
AI 摘要將在背景整理評論；摘要是輔助資訊，不取代原始評價。

## 技術組成

| 領域 | 技術 |
| --- | --- |
| Frontend | Vue 3、TypeScript、Vite、Pinia、Vue Router |
| Backend | FastAPI、SQLAlchemy、Alembic |
| Database | PostgreSQL |
| Background jobs | Redis、ARQ worker |
| Testing | Vitest、Vue Test Utils、pytest |
| Packaging | pnpm、uv、Docker Compose |

程式維持模組化單體。瀏覽器一律透過同源 `/api/v1/*` 呼叫後端；Redis 只負責背景任務傳遞，
AI 任務的狀態、結果與恢復資訊必須保存於 PostgreSQL。

## 重構狀態

本專案正在簡化開發與正式部署流程。根目錄 [AGENTS.md](./AGENTS.md) 是目前架構決策與工程流程的
權威來源。

舊 release workflow 已移除；`docker-compose.prod.yml` 仍是待替換的過渡檔，包含無效的
bootstrap image reference，**目前不得視為可用的正式部署方式**。新的目標是以通過 CI 的
`main` commit SHA 建置、部署與回滾，不由 workflow 回寫 repository。

## Repository

```text
ncu-tldr/
├── backend/                 FastAPI、資料模型、Alembic、ARQ worker
├── frontend/                Vue SPA
├── deploy/
│   └── course-sync/         課程同步的 fetcher 映像、排程腳本與 systemd unit
├── docs/
│   ├── adr/                 架構決策紀錄
│   ├── course-sync.md       課程同步操作說明
│   └── database_design.md   現行資料庫結構
├── AGENTS.md                架構、開發與交付準則
├── docker-compose.yml       目前共用 Compose 設定（重構過渡中）
├── docker-compose.dev.yml   目前開發環境設定（重構過渡中）
└── docker-compose.prod.yml  舊正式設定，尚不可部署
```

## 目前可用的本機啟動方式

環境需求：Docker Compose 2.22+、Node.js 20+、pnpm 9+、Python 3.12+、uv。

```bash
git clone https://github.com/HsuChen88/ncu-tldr.git
cd ncu-tldr
cp .env.example .env
# 編輯 .env，填入目前後端啟動所需的測試環境設定
pnpm install
pnpm run docker:dev:watch
```

目前後端啟動仍要求 SES 設定；在 console email backend 完成前，只能使用已輪替、最小權限的
測試憑證。不要把正式憑證寫入 `.env.example`、提交版控或貼進 log。

服務啟動後執行 migration：

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml --env-file .env \
  exec -T backend alembic upgrade head
```

- Frontend: <http://localhost:5173>
- API docs: <http://localhost:8000/docs>

上述方式是重構期間仍可執行的現況，不是最終開發體驗。目標是讓 Compose 只提供 PostgreSQL 與
Redis，Vue、FastAPI、worker 直接在主機執行，並由根目錄提供單一 `dev` 與 `check` 指令。

## 系統維護

管理員可在 `/admin-console` 的「系統維護」面板選擇關閉、手動啟用，或設定一段排程時間。
排程使用管理員裝置的本地時區輸入，後端保存為帶時區的時間點；每次 API 請求依當下時間
判斷是否在維護區間，不需要額外的排程服務。一次只能設定一段排程，改選關閉或手動模式
會清除原排程。設定及最後修改者記錄於 PostgreSQL 的 `system_maintenance` 表。

維護期間一般功能的 API 回傳 `503` 與 `SYSTEM_MAINTENANCE` 代碼，前端顯示維護頁面；
健康檢查、維護狀態與登入所需的認證端點仍可使用。管理員可繼續操作後台並解除維護。
啟用此功能前須先執行 Alembic `upgrade head`，否則後端無法讀取設定表。

## 驗證

```bash
pnpm run frontend:lint
pnpm run frontend:test
pnpm run frontend:build
pnpm run backend:lint
pnpm run backend:format
pnpm run backend:test
```

後端測試需要測試用 PostgreSQL。提交前至少執行與修改範圍相關的檢查。

CI 已收斂為單一 [.github/workflows/ci.yml](./.github/workflows/ci.yml)，在 `main` 的 push 與
PR 上觸發（沒有 `develop` 流程）。各 job 平行執行，並由 `ci` 這個 aggregate job 匯總結果，
branch protection 只需要保護 `ci` 一項：

| Job | 內容 |
| --- | --- |
| `frontend` | ESLint、Vitest、production build（含 `vue-tsc` typecheck） |
| `backend-lint` | Ruff lint 與 format check |
| `backend-test` | pytest（PostgreSQL service container） |
| `backend-migrations` | 空資料庫 `alembic upgrade head` 與 `downgrade base` |
| `backend-migration-upgrade` | migration 有變更時，從 base ref 的 head 帶代表性資料升級；若 head 未前進則失敗 |
| `compose-config` | dev／prod Compose 可解析，且 prod 不含 RedisInsight |
| `docker-build` | backend/frontend production image；僅在 `main` push 執行，PR 會 skip |

根目錄單一 `check` 入口尚未建立，本機仍須逐一執行上列 `pnpm run ...` 指令。

## 文件原則

- 架構與交付決策：閱讀 [AGENTS.md](./AGENTS.md)。
- 資料庫現況：閱讀 [docs/database_design.md](./docs/database_design.md)。
- 課程資料同步：閱讀 [docs/course-sync.md](./docs/course-sync.md)。
- 精確行為以程式碼、migration 與可執行測試為準。
- 尚未實作的命令或部署流程不得寫成已可使用的操作手冊。

## License

[AGPL-3.0](./LICENSE)
