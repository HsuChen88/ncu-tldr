# 專案配置與目錄審視

> 審視日期：2026-08-23。本文區分「已修正」、「建議近期處理」與「待團隊決策」，避免把架構偏好誤當成缺陷。

## 本次已修正

| 問題 | 風險 | 處理方式 |
| --- | --- | --- |
| 開發指令以 `.env.example` 做 Compose 變數替換，但服務又要求不存在的 `.env` | 新 clone 無法啟動，且團隊可能直接修改並誤提交範例檔 | 所有環境統一讀取不納入版控的 `.env`；README 明確要求先複製範例 |
| 基底 Compose 只傳入後端三個變數，worker 完全未傳設定 | CORS、Cookie、Redis、SES 等值無法一致覆寫；正式 worker 會缺少必填設定 | backend 與 worker 都透過同一個 `.env` 注入完整設定，移除 dev 重複宣告 |
| 範例中必填的 AWS 欄位留空 | `env_ignore_empty` 會忽略空值，Pydantic 隨即因缺少必填欄位而拒絕啟動 | 提供明確的本機 placeholder；正式部署仍必須替換 |
| remember-me 範例值為 3 天，與程式預設 30 天矛盾 | 註解聲稱留空使用預設，實際行為卻被靜默改短 | 留空，讓設定類別的單一預設值生效 |
| pre-commit 先切入子目錄再執行根目錄 script，後端 scripts 又使用非 POSIX 的 `pushd` | pnpm 找不到對應 `package.json`/script；pnpm 預設 `/bin/sh` 也不保證支援 `pushd`，修改前後端時無法提交 | 固定回到 Git 根目錄後執行根 scripts，後端改用 POSIX `cd` |
| 前端 CI 在 `frontend` 工作目錄安裝，卻以根 lockfile 建 cache | cache key 不會隨前端依賴更新，容易產生低命中或過期 cache | cache 改用 `frontend/pnpm-lock.yaml`，workflow path 也只保留真實依賴 |
| README 列出不存在的 `requirements.txt`、`pnpm-workspace.yaml` 及錯誤文件名 | 新進開發者會依照不存在的結構操作 | 依實際目錄與 uv/pnpm 配置更新文件 |

## 建議近期處理（正確性與可維護性）

### P0：部署與安全

1. **正式環境缺少密鑰管理策略。** `.env` 適合單機起步，但不應是最終正式方案。建議 CI/CD 從受管 secret store 產生 runtime secrets，啟動前檢查 `JWT_SECRET_KEY`、`X_SYNC_SECRET_KEY` 與 AWS keys 不含 `change-me`。
2. **資料庫與 Redis image 只鎖 major/tag。** `postgres:18`、`redis:7-alpine` 與 `latest` RedisInsight 可能在重新部署時漂移。建議至少鎖 minor，正式環境進一步鎖 image digest，並由 Dependabot/Renovate 定期提出更新。
3. **Redis 沒有密碼與持久化。** 目前只有 Docker 網路隔離，dev 還將 6379 暴露到主機。若 job 不可遺失，應設定 ACL/密碼、volume、AOF/RDB 與備份；若容許遺失，則應在架構文件明載。
4. **缺少自動 migration 的部署決策。** backend 啟動不會執行 Alembic。建議使用一次性 migration service/job，成功後才啟動 app；不要讓每個 replica 同時 migration。
5. **Nginx 安全標頭過時且不完整。** `X-XSS-Protection` 已非現代瀏覽器主要防線。建議在確認第三方資源後加入 CSP、Referrer-Policy、Permissions-Policy 與 HSTS（只在完整 HTTPS 鏈路啟用）。

### P1：自動化與品質閘門

1. **CI 只有前端 lint/test，而且目前 production build 無法通過 typecheck。** 實際執行 `pnpm run frontend:build` 會發現 nullable ratings、optional 表單欄位、過期測試 fixture、泛型 reactive record 索引與 wishlist 型別錯誤。建議先逐項修正，再將 frontend build/typecheck、後端 Ruff format/lint、pytest、Alembic upgrade smoke test 與 `docker compose config` 納入 CI。後端測試目前依賴固定的本機 PostgreSQL，CI 應宣告 service container 並以環境變數覆寫測試 DSN。
2. **pre-commit 對每次修改執行整個子專案 lint。** 專案增長後會拖慢提交。建議 hook 僅跑快速 staged checks，完整測試交由 pre-push/CI；同時避免 hook 自動改檔後未重新 stage。
3. **依賴版本策略仍不一致。** Docker 是 Node 22，README/CI 是 Node 20。本次已讓根與 frontend `packageManager` 都固定 pnpm 9.15；下一步建議以 `.tool-versions` 或 mise/Volta 與 CI matrix 建立 Node/Python/uv 的單一版本來源。
4. **缺少根層級一鍵驗證。** 本次已補 build/test scripts；下一步建議增加 `check` 聚合 lint、format、typecheck、test，讓本機與 CI 共用相同入口。

### P2：結構與文件

1. **「Monorepo」目前不是 pnpm workspace。** 根與 frontend 各有 lockfile，這不是錯誤，但 README 不應暗示 workspace。團隊須選擇：維持「多專案同 repo」並清楚分離；或新增 `pnpm-workspace.yaml`、把 frontend 宣告為 workspace package，合併 lockfile 與指令。
2. **後端缺少自己的 README。** `pyproject.toml` 宣告 `readme = "README.md"`，但 `backend/README.md` 不存在，打包 metadata 可能失敗。建議新增後端啟動、migration、測試與環境變數說明，或將 readme 路徑改成有效檔案。
3. **後端目錄有空的 `app/routers`，實際路由在 `app/api/v1`。** 建議確認是否為舊架構殘留；若沒有相容需求就刪除，避免新功能放錯位置。
4. **前端測試目錄命名不一致。** 同時存在 `__tests__` 與 `schemas_tests_`。建議統一 colocated `__tests__` 或 `*.spec.ts`，並讓 coverage exclude 使用單一 glob 規則。
5. **正式依賴文件已過期。** `frontend/README.md` 只說明 Vue，未涵蓋 Pinia、Vue Router、VueUse、Zod 等；且仍提到已不存在的 rolldown alias。建議由 `package.json` 產生或在升級 PR 中強制同步。
6. **歷史計畫文件混入正式 docs。** `docs/superpowers/plans` 適合 ADR/issue，而非現行規格。建議把已採納的重要決策整理成 ADR，過期計畫移至 archive 或刪除。

## 已確認的架構決策

1. **部署平台：** 初期採校內單機 Docker Compose，穩定後才評估雲端服務。正式環境仍應保留可擴展性，不使用固定 `container_name`；資料庫與 Redis 則視為單機上的 stateful services。
2. **Redis：** job queue 與 result 不應因一般重啟遺失。本次啟用 AOF、每秒 fsync 與 named volume，代表非同步 job 的初步 RPO 約為 1 秒；仍須補定期備份、異機備份、還原演練及可接受 RTO。
3. **API：** 瀏覽器一律呼叫同源 `/api/v1/*`。Vite 與 Nginx 只做透明 proxy，不再把 `/api/*` 改寫成 `/api/v1/*`，前端也不再接受 build-time API origin。
4. **Email：** 所有環境都必須具備寄信能力。AWS SES credentials 保持必填且範例不提供可誤認為可用的假值；開發者與部署人員須在啟動前配置測試或正式 SES credentials。
5. **水平擴展：** backend 與 worker 預期支援多 replica，因此 production Compose 移除固定 container names。下一階段需做 multi-replica smoke test，並確認排程 job 的唯一執行、connection pool 上限、migration job、反向代理負載均衡與 graceful shutdown。
6. **匿名與治理：** 系統只承諾對外匿名，不承諾內部不可追溯，也暫不新增特殊資料保留或備份加密要求；仍應補稽核 log、刪除流程與最小權限模型，並在隱私聲明中清楚告知。

## 建議落地順序

1. 先建立 CI 的 `compose config`、frontend build、backend lint/test，避免後續配置修改回歸。
2. 明確決定部署平台、同源 API 與 Redis 持久化，再調整 Compose，不先做過度設計。
3. 建立 secrets 與 migration runbook，鎖定正式 images。
4. 最後統一 workspace/工具版本與整理目錄；這些提高開發體驗，但不應優先於部署正確性與資料安全。
