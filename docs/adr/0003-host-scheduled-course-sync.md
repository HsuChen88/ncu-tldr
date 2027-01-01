# ADR 0003：課程同步改由主機排程執行 CLI，取代 HTTP 推送端點

- **狀態**：Accepted（2027-01-01）
- **日期**：2027-01-01
- **取代**：ADR 0002 §1 所述「GitHub 排程 action 打進 `POST /api/v1/admin/sync`」與 §3.7.2 的查詢端點設計。ADR 0002 的課程身分、最新快照覆寫、過期快照守門與來源驗證不變。
- **關聯模組**：`app.cli.course_sync`、`app.services.course_sync_service`、`app.services.course_sync_alerts`、`app.services.course_sync_admin_service`、`deploy/course-sync/`、`course_sync_runs` / `course_sync_snapshots` 資料表
- **操作說明**：`docs/course-sync.md`

---

## 1. 現況需求（Current Requirement）

課程資料由 [`RogelioKG/ncu-course-fetcher`](https://github.com/RogelioKG/ncu-course-fetcher) 擷取 `cis.ncu.edu.tw` 的公開頁面產生 `all.json`。需求如下：

- **頻率**：選課期間每天更新一次（時段、教室、異動）。選課月份為每年 1、2、5、9、12 月，其他時間視需要手動觸發。
- **可觀測**：同步失敗或被擋下時，要主動寄信給管理員，管理後台也要看得到結果。
- **緊急管道**：上游或排程掛掉時，要能從本機檔案手動匯入。
- **正式環境**：單一校內主機，可對外提供 HTTPS，也能主動對外連線（AGENTS.md 目標架構）。

原設計留下的問題：

1. **介面契約不一致。** fetcher 送出 `Authorization: Bearer`，後端卻收 `X-Sync-Secret-Key`，兩者從未打通過。
2. **成敗不可見。** 端點回 `202` 之後，worker 失敗並不會回報給呼叫端。
3. **大 payload 經過 Redis。** 約 3.3 MB 的 JSON 整包 `enqueue_job`，違反 AGENTS.md「Redis 只傳 job ID」的原則；enqueue 失敗時也不會留下任何紀錄。
4. **必須對外開放管理端點。** 另外還要跨系統共享一組 secret。
5. **與 AGENTS.md 衝突。** AGENTS.md 原本就寫「Course synchronization moves to an internal CLI」。

## 2. 決策（Decision）

**fetcher 與 NCU-TLDR 部署在同一台主機，由 systemd timer 觸發一次性流程：**

```
ncu-tldr-course-sync.timer（1、2、5、9、12 月每天 03:23 Asia/Taipei，Persistent）
  └─ deploy/course-sync/sync-courses.sh（flock 防止重疊）
       1. docker run ncu-course-fetcher（固定 commit SHA）→ 暫存目錄中的 all.json
          失敗 → course_sync report-failure --stage fetch（記錄並寄信）→ exit 1
       2. docker compose run backend python -m app.cli.course_sync import all.json
          → 成功或無變動回 0；失敗或被擋下回 1，並寄信
```

- **不經過 Redis 與 worker。** 完整匯入實測不到 1 秒（ADR 0002 §8.1），抓取約 1 分鐘（2027-01-01 本機實測 53 秒）。一天一次的批次工作直接在程序內執行，沒有必要排隊。
- **移除** `POST /api/v1/admin/sync`、`GET /api/v1/admin/sync/{job_id}`、`sync_courses_task` 與 `X_SYNC_SECRET_KEY`。
- **一條匯入路徑。** 手動匯入與排程共用同一支 CLI 和同一套 service，只有 `--trigger manual|scheduled` 不同。

### 2.1 匯入流程（`app.services.course_sync_service.import_snapshot`）

1. **先提交記錄，再寫入資料。** 在一個 transaction 內封存快照（`course_sync_snapshots`，依內容去重），並建立 `running` 的 run，然後 commit。之後即使程序被殺，也會留下看得見的紀錄。
2. **驗證來源。** 由 ADR 0002 §3.7.1 的 `generate_course_sync_sql` 負責，失敗即記為 `failed`。快照已經封存，可以直接拿來排查。
3. **單一 transaction 完成寫入，並取得 `pg_advisory_xact_lock`。** 在鎖內依序處理：
   - 把超過 1 小時仍為 `running` 的 run 收尾成 `failed`（abandoned）。
   - 過期快照守門：學期比現有資料舊就記為 `rejected`。
   - 內容與上一次成功套用的快照相同就記為 `unchanged`，不寫入資料。
   - 以上都不是才執行寫入，記為 `succeeded`。
4. **任何例外**都把 run 記為 `failed`，並附上例外類型與訊息。

**不重試。** 格式錯誤和過期快照重跑也一樣會失敗；暫時性的資料庫錯誤只要寄信通知，隔天的排程自然會再跑一次。這比在 CLI 裡自己實作退避機制簡單，也沒有 AGENTS.md 禁止的盲目重試問題。

### 2.2 快照保留

- **全部保留在 PostgreSQL**，跟著每晚的備份一起備份，並可直接對應到 run。
- **去重鍵**是 `data` 物件的正規化 JSON（`sort_keys`、緊湊分隔符號）取 sha256。`meta` 不納入計算，因為 `meta.updatedAt` 每次抓取都不同，納入的話每天都會多存一份內容相同的快照。
- **容量實測**：2027-01-01 抓到的 115-2 快照原始大小 3.13 MB，經 TOAST 壓縮後存放只佔 1.43 MB。選課月份以外不會執行，選課月份內只有內容變動的那幾天會新增一份，所以一年的增長上限約為 5 個月 × 30 天 × 1.43 MB ≈ 215 MB，實際會遠低於此。

### 2.3 通知與可觀測性

- **寄信**：`failed` 與 `rejected` 會透過 SES 寄給 `COURSE_SYNC_ALERT_EMAILS`（逗號分隔）。連線 timeout 5 秒、讀取 timeout 10 秒，最多重試 2 次。寄信失敗只寫 log，不會改變 run 的結果；寄出後寫入 `notified_at`。
- **本機不寄信**：設定留空時只寫 log，不寄信。本機開發應保持空白，符合 AGENTS.md「本機不寄真信」的要求。
- **管理後台「課程同步」分頁**（`GET /api/v1/admin/course-sync/runs`，限 admin）：
  - 列出每次 run 的階段、狀態、各表影響列數、錯誤訊息與通知狀態。
  - 在 `COURSE_SYNC_MONTHS`（預設 `1,2,5,9,12`）期間，最後一次成功同步如果超過 `COURSE_SYNC_OVERDUE_HOURS`（預設 36）小時，就顯示警示。這是為了補足寄信抓不到的情況：timer 根本沒有觸發時，不會寄出任何信。

## 3. 考慮過的替代方案（Alternatives Considered）

### 3.1 GitHub Action 推送 HTTP 端點（原設計，**未採納**）

- **優點**：GitHub 會自動寄失敗通知，也能在網頁上按 Run workflow 手動觸發。
- **缺點**：
  - 管理端點必須對公網開放，還要跨系統管理一組 token。
  - 要讓 GitHub 知道寫入成功或失敗，必須改成非同步處理（快照存進 PG、只用 Redis 傳 ID），並在 fetcher 端加上輪詢。
  - GitHub runner 的 IP 在國外，學校如果有 WAF 或限流，有被擋的風險。fetcher 唯一一次 workflow 執行紀錄就是失敗的。
  - 需要修改上游 repo。

### 3.2 GitHub self-hosted runner 跑在主機上（**未採納**）

可以保留 GitHub 的通知和手動觸發，但會多一個長駐服務。更大的問題是 fetcher 是公開 repo，在公開 repo 上使用 self-hosted runner，等於讓 fork 出來的 PR 有機會在正式主機上執行程式碼。

### 3.3 Compose 內常駐的排程容器（**未採納**）

會多一個長駐服務，AGENTS.md 要求這必須有明確需求並經過核准。主機上的 systemd timer 已經足夠，而且 `Persistent=true` 能在主機停機後補跑一次。

### 3.4 快照存成主機上的檔案（**未採納**）

資料庫會比較小，但需要另外規劃這個目錄的備份，run 和檔案之間也只能靠檔名對應。

## 4. 運維成本（Operational Cost）

- 主機要安裝兩個 systemd unit（一個 service、一個 timer），並設定 `COURSE_SYNC_ALERT_EMAILS`。
- fetcher 的版本固定在 `sync-courses.sh` 的 `FETCHER_REF`，升級要改 SHA 並經過 review。第一次執行，或換了 SHA 之後，會先建置映像。
- 選課月份如果改變，要同時修改 timer 的 `OnCalendar` 和 `COURSE_SYNC_MONTHS`。
- SES 如果還在 sandbox 模式，收件人必須先通過驗證。

## 5. 退場路徑（Exit Path）

- **改回推送模式**：在 service 外面加一個薄薄的 HTTP 端點，呼叫同一個 `import_snapshot`，再由 fetcher 的 production 模式 POST 過來即可。run 記錄、快照封存、後台分頁都不需要改。
- **換一個排程器**：只要能執行 `sync-courses.sh` 並讀取它的 exit code，例如 cron。

## 6. 遷移（Migration）

- migration v40（`21d7776d2812`）只做擴充，不做破壞性變更：
  - 新增 `course_sync_snapshots` 表。
  - `course_sync_runs.job_id` 改為可為空值。
  - 新增 `snapshot_id`、`stage`、`trigger`、`notified_at` 欄位，狀態新增 `unchanged`。
- 舊版 SHA 在新 schema 上仍可運作。但舊版啟動時要求設定 `X_SYNC_SECRET_KEY`，所以**在新版確認沒問題之前，正式環境的 `.env` 要保留這個變數**，以便 rollback。新版會直接忽略它。
