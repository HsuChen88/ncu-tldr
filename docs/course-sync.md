# 課程同步

課程資料由 [`ncu-course-fetcher`](https://github.com/RogelioKG/ncu-course-fetcher) 擷取，再由後端 CLI 匯入。設計理由見 [ADR 0003](adr/0003-host-scheduled-course-sync.md)，課程身分與覆寫規則見 [ADR 0002](adr/0002-course-identity-and-latest-snapshot-sync.md)。

每次執行的結果都會寫進 `course_sync_runs`，可以在管理後台的「課程同步」分頁查看（`/admin?tab=course-sync`）。

## 手動匯入一份檔案

在 `backend/` 目錄下執行，資料庫由 `.env` 的 `DATABASE_URL` 決定：

```bash
uv run python -m app.cli.course_sync import path/to/all.json
```

| 結果 | exit code | 說明 |
|---|---|---|
| `succeeded` | 0 | 已寫入 |
| `unchanged` | 0 | 內容與上次套用的快照相同，未寫入 |
| `failed` | 1 | 格式錯誤、檔案無法讀取或資料庫錯誤 |
| `rejected` | 1 | 快照學期比資料庫現有資料舊，整包拒絕 |

`failed` 和 `rejected` 會寄信給 `COURSE_SYNC_ALERT_EMAILS`。這個設定留空時只寫 log、不寄信，本機開發請保持空白。

## 抓取並匯入（與排程相同）

在 repo 根目錄執行。`COMPOSE` 必須填正在運行的 stack 所用的 Compose 指令：

```bash
COMPOSE="docker compose -f docker-compose.yml -f docker-compose.dev.yml" \
  ./deploy/course-sync/sync-courses.sh
```

腳本的流程如下：

1. 第一次執行時，建置固定 commit 的 fetcher 映像。
2. 抓取學校網站，大約需要 1 分鐘。
3. 用 `docker compose run backend` 匯入。

抓取失敗時，腳本會記錄一筆 `stage = fetch` 的 run、寄信通知，然後以 exit code 1 結束。

## 主機排程

> 尚未在正式主機上安裝過。正式環境的 Compose 檔落地之前，`COMPOSE` 沒有可用的正式環境值（`docker-compose.prod.yml` 仍標記為不可使用）。

1. 安裝 unit 檔：
   - 把 `deploy/course-sync/ncu-tldr-course-sync.{service,timer}` 複製到 `/etc/systemd/system/`。
   - 把 `WorkingDirectory` 和 `ExecStart` 改成主機上的 checkout 路徑。
2. 建立 `/etc/ncu-tldr/course-sync.env`，內容參考 `deploy/course-sync/course-sync.env.example`，至少要設定 `COMPOSE`。
3. 在後端的 `.env` 設定 `COURSE_SYNC_ALERT_EMAILS`。如果 SES 還在 sandbox 模式，收件人必須先在 SES 通過驗證。
4. 先手動跑一次，確認沒問題再啟用 timer：

   ```bash
   sudo systemctl daemon-reload
   sudo systemctl start ncu-tldr-course-sync.service   # 手動跑一次，trigger 記為 scheduled
   sudo systemctl enable --now ncu-tldr-course-sync.timer
   systemctl list-timers ncu-tldr-course-sync.timer
   ```

timer 在每年 1、2、5、9、12 月的每天 03:23（Asia/Taipei）執行，並加上最多 10 分鐘的隨機延遲。主機在排定時間停機的話，開機後會補跑一次。

**改選課月份時，以下兩處要一起改：**
- timer 的 `OnCalendar`
- 後端設定 `COURSE_SYNC_MONTHS`：它決定後台什麼時候顯示「逾期未同步」的警示，門檻是 `COURSE_SYNC_OVERDUE_HOURS`，預設 36 小時。

## 升級 fetcher

1. 檢視上游的新 commit。
2. 把 `deploy/course-sync/sync-courses.sh` 的 `FETCHER_REF` 改成新的 commit SHA。
3. 下次執行時，腳本會自動建置新版映像。

上游輸出格式有變動時，匯入階段的驗證會擋下不相容的快照，並記為 `failed`。

## 排查

- **看 run 記錄**：管理後台「課程同步」分頁，或直接查 `SELECT * FROM course_sync_runs ORDER BY id DESC`。
- **看原始快照**：每份快照都保留在 `course_sync_snapshots.payload`，依 run 的 `snapshot_id` 對應，被擋下或驗證失敗的快照也一樣。
- **看排程 log**：`journalctl -u ncu-tldr-course-sync.service`。
- **run 一直停在 `running`**：代表程序被中斷了。下一次匯入取得 lock 後，會把超過 1 小時的這類 run 收尾成 `failed`。
