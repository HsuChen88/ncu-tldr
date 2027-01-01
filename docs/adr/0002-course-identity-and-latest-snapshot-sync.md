# ADR 0002：課程身分模型——以「課號 + 教師組合」界定一門課，課程資料採最新快照覆寫

- **狀態**：Accepted（已實作於 `worktree-adr-course-identity`，migration v29–v33）
- **日期**：2026-09-12
- **關聯模組**：`app.services.sync_courses`、`app.tasks.course_tasks`、`app.api.v1.endpoints.admin`（`POST /api/v1/admin/sync`）、`courses` / `course_teachers` / `course_times` / `course_departments` / `course_colleges` 資料表
- **關聯規範**：AGENTS.md「Database and migrations」——本 ADR 所規劃的 migration 屬破壞性變更，必須依該章節採 expand/contract，並與 `docs/database_design.md` 同批更新。

> **2027-01-01 更新**：同步入口改為主機排程執行的 CLI，`POST /api/v1/admin/sync`、`sync_courses_task` 與查詢端點已移除，見 [ADR 0003](0003-host-scheduled-course-sync.md)。本 ADR 的課程身分、覆寫規則、過期快照守門與來源驗證不變；下文提及舊入口處保留為當時的決策紀錄。

---

## 1. 現況需求（Current Requirement）

課程資料由外部自動化流程產生 `all.json`，未來以 GitHub 排程 action 打進 `POST /api/v1/admin/sync`，經 ARQ 交給 `sync_courses_task` 寫入資料庫。**排程化代表同一個資料庫會反覆接收不同學期的快照**，而現行 schema 是在「只匯入單一學期」的前提下設計的：

```
courses
  external_id  UNIQUE   -- all.json 的 serialNo
  class_no     UNIQUE   -- all.json 的 classNo
  last_semester         -- 純資料欄位，不屬於任何鍵
  limit_cnt / admit_cnt / wait_cnt
```

`sync_courses.py` 的 upsert 以 `ON CONFLICT (external_id)` 為衝突鍵。

用 114-2（2067 門）與 115-1（2266 門）兩份真實快照交叉比對後，這個假設被證實不成立：

| 觀察項目 | 實測數據 |
|---|---|
| 兩學期共同出現的 `serialNo` | 1961 個 |
| 其中對應到**不同** `classNo` 的 | **1922 個（98.0%）** |
| 兩學期共同出現的 `classNo` | 325 個 |
| 其中 `title` 一致的 | **325 個（100%）** |
| 其中授課教師**完全換人**的 | 131 個 |
| 其中教師組合**部分重疊**的 | 7 個 |
| 課號（去除班別後綴）→ 課名 的一致性 | 3330 個課號，**0 衝突** |
| `credit` / `courseType` / `departmentIds` 跨學期變動 | 0 / 3 / 3（穩定） |
| `password_card` / `classTimes` 跨學期變動 | 96 / 166（不穩定） |
| `admitCnt` 跨學期變動 | 269 / 325 |
| `limitCnt` 在 115-1 為 null | 1010 / 2266 |

**`serialNo` 是選課系統每學期重編的流水號，98% 的機率跨學期指向完全不同的課。** 以它為全域唯一鍵時，第二學期的同步會出現兩種結果，兩種都是災難：

1. 新學期的某門課帶著舊學期用過的 `serialNo` 進來 → `ON CONFLICT (external_id)` 命中一筆**毫不相干**的既有課程 → 就地覆寫其 `class_no` / `title`，該列累積的 `reviews`、`comments`、`wishlist` 全部靜默接到錯誤的課程底下。
2. 覆寫後的 `class_no` 若與另一筆既有列相同，觸發 `UNIQUE(class_no)` → IntegrityError → 整個 transaction rollback → ARQ `retry_jobs=True, max_tries=3` 再撞兩次後失敗。

情況 1 比情況 2 更常見，也更危險——它不會報錯。

此外，現行單表結構在語意上**無法同時容納兩個學期**：115-1 有 1941 門是 114-2 沒有的，114-2 有 1742 門在 115-1 沒開。任何覆蓋式同步都會讓其中一批課程連同評論消失。

## 2. 決策摘要（Decision）

| # | 決策 | 一句話 |
|---|---|---|
| A | **課程身分 = `(class_no, teacher_key)`** | 同課號但教師組合不同，視為兩門各自獨立的課程 |
| B | **課程資料採最新快照覆寫，不保留開課歷史** | 身分不變而課程資訊有異動時，直接 UPDATE 原有那列；`serialNo` 從「鍵」降級為一般欄位 |
| C | **刪除 `limit_cnt` / `admit_cnt` / `wait_cnt`** | 選課人數快照，全專案只寫不讀 |
| D | **同步須完整驗證來源、並留下持久的執行記錄** | 參照完整性失敗必須中止而非靜默丟資料；每次同步寫入一筆可查詢的結果 |

決策 A 是本 ADR 的核心，也是最需要留下記錄的取捨——它以「評論池碎片化」為代價，換取「教師換人時評價不混用」的正確性。取捨理由見 §4.1。

決策 B 明確放棄「每學期一筆開課記錄」的分層設計（§4.5）。資料庫只保存**每個課程身分的最新樣貌**加上一個 `last_semester`。

三者的共同設計原則：**課程資料表回答「這門課現在長什麼樣」，不回答「這門課歷年怎麼變」。** 歷史語意由評價自身承載（見 §3.5）。

## 3. 詳細設計

### 3.1 資料模型

```sql
-- 一組「課號 + 教師組合」= 一門課；評論、留言、收藏都掛在這裡
courses
  id                  PK
  class_no            TEXT NOT NULL           -- PE1022-A
  subject_code        TEXT NOT NULL           -- PE1022（聚合與搜尋用，非鍵）
  section             TEXT NOT NULL           -- A / B / *
  teacher_key         TEXT NOT NULL           -- 正規化教師組合，見 3.2
  title               TEXT NOT NULL
  credit              SMALLINT NOT NULL
  course_type         course_type_enum NOT NULL
  password_card       TEXT NOT NULL DEFAULT 'NONE'
  latest_external_id  INTEGER                 -- 最近一次快照的 serialNo，非唯一
  last_semester       TEXT                    -- 最近一次出現於快照的學期
  updated_at          TIMESTAMPTZ NOT NULL
  UNIQUE (class_no, teacher_key)              -- 取代 UNIQUE(class_no)
  -- uq_courses_external_id 移除
  -- limit_cnt / admit_cnt / wait_cnt 移除

course_teachers    (course_id, teacher_id, sort_order)
course_times       (course_id, day, period)          -- 最新快照
course_departments (course_id, department_id)        -- 最新快照
course_colleges    (course_id, college_id)           -- 最新快照
```

除了鍵以外的每個欄位都是「最新快照值」。114-1 與 115-1 的上課時段不同時，以 115-1 為準覆寫。

**不設 `first_semester`。** 資料庫只能看到 `all.json` 涵蓋的學期，一門課在此之前開過幾次無從考證，寫入這個欄位等於宣稱一個無法保證的事實。

`latest_external_id` 保留而非刪除（對比決策 C），理由是它是回溯選課系統原始記錄的唯一線索，成本為一個整數欄位；但它不參與任何鍵或查詢條件。

`subject_code` 與 `section` 由 `class_no` 以最後一個 `-` 拆分而得（兩份快照合計 4333 筆全部含 `-` 分隔符，無例外）。兩者都不是鍵，用途是讓「同一課號的不同班別／不同教師」能在查詢層聚合呈現。

### 3.2 `teacher_key` 的正規化

```
輸入：all.json 的 courses[].teachers（字串陣列）
步驟：trim 每個元素 → 濾除空字串 → 去重 → 字典序排序 → 以 '|' 串接
輸出：TEXT，例如 "李韋宗|姚學麟"
```

**排序是必要的**：來源端僅調換教師順序不應被判定為新課程。原始順序不會遺失，仍保存在 `course_teachers.sort_order`。

實測最長 127 字元。以 TEXT 直接儲存而非雜湊，理由是可讀、可在 SQL 中直接排查，且長度遠低於索引限制。

依決策 A 採**嚴格集合相等**。以下三類邊界情形因此會產生獨立課程，均為已知且經確認的行為：

| 情形 | 實測筆數 | 範例 |
|---|---|---|
| 教師組合部分重疊 | 7 | `EE4036-* 電磁波實驗` 由 2 人變 3 人（原班人馬未動，增聘 1 人）→ 新課程 |
| 佔位教師名稱被具體姓名取代 | 44 | `AG7016 專題研究I` 的「指導教授」→「王士榮」→ 新課程 |
| 無教師（`teachers` 為空陣列） | 19（115-1） | `ME3011-* 專題研究(I)`，`teacher_key` 為空字串；日後補上教師即分裂為新課程 |

佔位名稱共出現 107 次（`指導教授` 57、`教授群` 49、`各專家` 1）。本 ADR **不**對其做特殊處理——正規化規則保持單純可預測。若日後決定豁免，只需在 `teacher_key` 計算前加一層名稱映射，不影響本 ADR 的任何結構決策。

**`title` 刻意不納入身分鍵。** 實測 `class_no` → `title` 為函數關係（共同 classNo 的 title 一致率 325/325，課號→課名 3330 筆零衝突），納入後在現有資料上完全冗餘。更關鍵的是排除它才能得到正確行為：課程改名時，title 在鍵內會產生一筆新課程並切斷既有評價，不在鍵內則只是一次 UPDATE。

#### `teacher_key` 與 `course_teachers` 的關係

兩者並存是**刻意的反正規化**，各自解決不同問題：`teacher_key` 是為了讓身分能寫成 `UNIQUE` 約束——集合無法作為約束目標，必須壓成一個純量；`course_teachers` 則是為了讓查詢能以「單一教師」為單位。

**不變量**：`teacher_key` 恆等於該課程 `course_teachers` 所有教師姓名經 trim、去重、字典序排序後以 `|` 串接的結果。兩者必須由同一次同步一併寫入；任何繞過 `sync_courses` 的教師異動都會破壞身分鍵的正確性。

`course_teachers` 無法被 `teacher_key` 取代，因為它有三個現行消費者：

| 消費者 | 位置 | 為何需要關聯表 |
|---|---|---|
| 教師姓名搜尋 | `search_service.py:27-33` | 改用字串比對會產生跨分隔符的誤命中 |
| 教師清單 | `course_repo.get_pairs()` → `useCoursePairsStore.ts:41` | 前端要的是**個別教師**的去重清單；合併字串需在 SQL 中切割還原 |
| 顯示順序 | `course_service._format_teacher_names()` | 依 `sort_order` 呈現來源順序；`teacher_key` 是字典序，會遺失主授課教師在前的資訊 |

#### 為何用姓名而非 `teacher_id`

`teacher_key` 由教師**姓名**而非 `teachers.id` 組成。首先須澄清：改用 id **無法**修掉 §5 所列的姓名一致性風險——`teachers.name` 才是該表的自然鍵（`ON CONFLICT (name)`），姓名一有差異就是新的一列、新的 id，兩種做法分裂結果完全相同。

在此前提下，採用姓名的理由：

- **內容定址而非位置定址。** 同一份 `all.json` 在任何資料庫重建，姓名版算出的 `teacher_key` 都相同；id 版則取決於 `teachers` 表的插入順序，使 dev / test / prod 的同一門課持有不同的身分鍵，測試 fixture 不再可攜。
- **`teachers` 表重建不會摧毀身分。** 資料重置或序列重設後 id 會變，id 版的每門課都會分裂並切斷評價；姓名版不受影響。
- **同步維持單階段。** `generate_course_sync_sql` 以陣列參數送出姓名，關聯靠 `JOIN teachers t ON t.name = ...` 在資料庫端解析，全程不需讀回任何 id。改用 id 則須先寫入 `teachers` 再取回 id 才能計算身分鍵，且該計算結果還要作為 `ON CONFLICT` 的目標。
- **可讀。** `"李韋宗|姚學麟"` 在 SQL console 中可直接判讀；`"12|47"` 不能。這是決定課程身分的鍵，事故排查時第一個要看的就是它。

長度不構成理由：實測最長 127 字元，遠低於 Postgres B-tree 索引上限。

唯一有利於 id 的場景是日後新增「合併重複教師」的管理功能。該功能目前不存在（`endpoints/` 底下沒有任何路徑引用 `Teacher`），且姓名版也能以一次性維護作業達成：合併 `teachers` 列 → 重算受影響課程的 `teacher_key` → 合併因此撞鍵的課程列。

### 3.3 同步流程

**課程層——upsert：**

| 目標表 | 現行衝突鍵 | 變更後 |
|---|---|---|
| `courses` | `ON CONFLICT (external_id)` | `ON CONFLICT (class_no, teacher_key)` |
| `course_teachers` | `ON CONFLICT (course_id, teacher_id)` | 不變（教師組合屬身分，僅 `sort_order` 可能更新） |
| `colleges` / `departments` / `teachers` | 不變 | 不變 |

後續關聯 SQL 目前以 `JOIN courses c ON c.external_id = v.course_external_id` 回查 `courses.id`，因 `external_id` 不再唯一，須改為以 `(class_no, teacher_key)` 回查。

**關聯層——整批替換（本次新增的必要行為）：**

`course_times` / `course_departments` / `course_colleges` 現行皆為 `ON CONFLICT ... DO NOTHING`（例如 `sync_courses.py:196`）。在單學期匯入下沒有問題，但在「最新快照覆寫」語意下，舊值永遠不會被移除——實測 166/325 的課跨學期會換上課時間，累積數個學期後課程頁會顯示大量早已不存在的時段。

同步時必須對**本次快照中出現的課程**先刪除後插入：

```sql
DELETE FROM course_times WHERE course_id IN (<本次快照涵蓋的 course_id>);
-- 接著整批 INSERT
```

`course_teachers` 不需要此處理：教師組合屬於身分，該列的教師集合恆定不變。

**`last_semester`：** 每次同步直接賦值為當次快照的 `data.semester`，不做比較。此賦值的正確性由 §3.4 的守門條件保證。

### 3.3.1 值一律以參數傳遞，不得內嵌於 SQL

課程資料是擷取而來的文字，`syllabus.content` 最長 28,378 字，其中含引號、反斜線與冒號（115-1 快照實測：757 列含冒號、39 列含單引號、4 列含反斜線）。手寫字串跳脫在這種輸入上**同時不安全且不正確**：

- 冒號會被 SQLAlchemy 的 `text()` 解讀為綁定參數，語句直接語法錯誤；
- 在預設的 `standard_conforming_strings` 下反斜線本就不是跳脫字元，把它加倍會**把資料改壞**。

因此所有值以陣列參數傳遞，SQL 端用 `unnest(CAST(:param AS text[]))` 展開。副作用是每次同步送出的 SQL 文字從 703 KiB 降到約 5 KiB。

註：`text()` 不會把 `:param::type` 視為綁定參數（其正規表達式不允許參數後緊接冒號），型別轉換一律寫成 `CAST(:param AS type)`。

### 3.4 同步的方向性與非破壞性

**只做 upsert，不刪除課程。** 某門課在新學期沒有開課，只代表其 `last_semester` 停留在舊值，該列與其評論、留言、收藏原封不動保留。這是讓歷史評價得以長期累積的前提。

**必須擋下過期快照。** 「最新快照為準」的語意下，若誤將較舊的 `all.json` 打進 `POST /api/v1/admin/sync`，**所有**欄位都會一起倒退（上課時間、學分、加簽卡別、`last_semester`），而非只有單一欄位失準。逐欄以 `GREATEST` 保護無法涵蓋這個情形。

正確的防線設在同步入口（現為 `app.services.course_sync_service.import_snapshot`，原為 `sync_courses_task`）：比較 payload 的 `data.semester` 與資料庫現有的 `MAX(last_semester)`，若前者較舊則整包拒絕並記錄錯誤，不進入任何寫入。學期字串 `114-2` / `115-1` 在三位數學年下字典序等同時間序，可直接比較。

### 3.5 評價的學期資訊

`reviews.semester` 維持**自由文字、不設外鍵**。它記錄評價者自述的修課學期，與課程資料表完全解耦。

此設計為刻意選擇而非妥協：`CourseReviewForm.vue:48-57` 提供 108-1 起算的學期選項（目前共 14 個），而資料庫只會有 `all.json` 涵蓋的學期。任何指向課程資料的外鍵都會讓 13/14 的學期選項無法送出。

該欄位亦保留每則評價的時間脈絡。未來若設計摘要或其他衍生處理，可同時使用
`reviews.semester` 與 `courses.last_semester`，但本 ADR 不假設任何 AI runtime 已存在。

### 3.6 驗證

上述鍵已針對兩份真實快照（114-2、115-1，合計 4333 筆課程記錄）完整驗證：

```
課程身分 (class_no, teacher_key)   4146 筆
同學期內身分重複                    0
同一身分出現不同課名                 0
跨學期重複出現的身分（教師未變）       187  -- 這些身分會被 UPDATE，不新增列
```

### 3.7 來源驗證與執行記錄（決策 D）

#### 3.7.1 參照完整性驗證

`generate_course_sync_sql` 現行的驗證只涵蓋課程本身的必填欄位（`serialNo` / `classNo` / `title` / `credit` / `courseType`，見 `sync_courses.py:106-116`），**不驗證關聯的參照完整性**。這使得下列 SQL 在來源資料有問題時會靜默丟失資料：

```sql
JOIN departments d ON d.code = v.department_code
```

某課程的 `departmentIds` 若指向 `data.departments` 中不存在的 id，該關聯列會被 JOIN 默默丟棄——課程照樣寫入，但沒有系所歸屬，且不產生任何錯誤。

因此在既有的 `errors` 清單中增加三項驗證，**任一失敗即中止整批同步**（沿用現行 `raise ValueError` 的行為）：

1. 每個 `courses[].departmentIds` 元素必須存在於 `data.departments`
2. 每個 `courses[].collegeIds` 元素必須存在於 `data.colleges`
3. 每個 `departments[].collegeId` 必須存在於 `data.colleges`

課程的 `departmentIds` / `collegeIds` 為空陣列**不視為錯誤**，僅記錄警告——它在語意上是合法的（課程未掛任何系所），設為錯誤會讓未來一筆合法資料中斷整個排程。

兩份快照實測此三項皆為 0 筆違規，且無課程缺系所或缺學院。此驗證是為長期排程而設的防線，非修補現有缺陷。

拋出的例外訊息會帶上前 5 筆失敗原因（其餘只進 log），因為這段訊息會寫進 `course_sync_runs.error_message`——只給一個數量對讀取記錄的人毫無幫助。

**實作時另外發現**：`departments.name` 上有一條 `uq_departments_name`。115-1 快照中「生命科學系」與「認知神經科學研究所碩士班」各出現兩次（不同代碼、分屬理學院與生醫理工學院），因為系所在學院間移轉期間會同時掛在兩邊。該約束會讓同步在寫入 `departments` 時就整批失敗。`code` 才是自然鍵，`name` 的唯一性從未成立，只是舊快照恰好沒有反例；已於 migration v33 移除（`colleges` 本就沒有對應約束）。

#### 3.7.2 同步執行記錄

> 已由 ADR 0003 §2 取代：run 改由 CLI 在寫入前先提交，新增 `stage`、`trigger`、`snapshot_id`、`notified_at` 與 `unchanged` 狀態，查詢端點改為管理後台的 `GET /api/v1/admin/course-sync/runs`。

現況下一次同步不留任何持久痕跡：`sync_courses_task` 僅回傳 `{"sql_count": N}` 至 arq result（`keep_result=3600`，一小時後消失），而 `metadata` 表存的是 `all.json` 自帶的 `version` / `updatedAt`，並非本次同步的結果。配合 endpoint 回 `202` 且無狀態查詢端點，**排程同步失敗時無人會察覺**。

新增一張記錄表：

```sql
course_sync_runs
  id              PK
  job_id          TEXT NOT NULL UNIQUE   -- arq job id，供查詢端點對應
  semester        TEXT                   -- 本次快照的 data.semester
  source_version  TEXT                   -- all.json meta.version
  source_updated_at TIMESTAMPTZ          -- all.json meta.updatedAt
  status          TEXT NOT NULL          -- running / succeeded / failed / rejected
  affected        JSONB NOT NULL DEFAULT '{}'   -- 各表影響列數
  error_message   TEXT
  started_at      TIMESTAMPTZ NOT NULL
  finished_at     TIMESTAMPTZ
```

`affected` 以各 statement 的 `rowcount` 逐表累計。`rejected` 用於 §3.4 的過期快照守門——被擋下時同樣留下記錄，否則「什麼都沒發生」與「被正確擋下」無從分辨。

查詢端點 `GET /api/v1/admin/sync/{job_id}`，沿用 `verify_sync_secret_key` 以便 GitHub Action 直接輪詢。job 尚未被 worker 取走時記錄不存在，端點回報 `queued` 而非 404。

排程 action 的預期流程因此變為：POST 取得 `job_id` → 輪詢此端點 → 依 `status` 決定 CI 成敗。

### 3.8 課程大綱（syllabus）

來源格式 3.0.0 於每門課新增 `syllabus` 物件，內含三段純文字：

| 來源欄位 | 資料表欄位 | 115-1 實測最長 | 空白筆數 |
|---|---|---|---|
| `syllabus.objectives` | `syllabus_objectives` | 3,788 字 | 11 |
| `syllabus.content` | `syllabus_content` | 28,378 字 | 11 |
| `syllabus.grading` | `syllabus_grading` | 1,055 字 | 11 |

2266 門課中有 2187 門帶 syllabus，其餘 79 門為 `null`。

**攤平為三個 TEXT 欄位，而非單一 JSONB。** 三個鍵是穩定且語意明確的獨立文字欄位，攤平後可直接用於搜尋，或作為未來摘要流程的結構化輸入，不必在查詢層解 JSON。

**全部 nullable，且缺漏即留白。** 舊格式（2.0.0）完全沒有這份資料，114-2 的課程同步後三欄皆為空。依 §3.1 的最新快照覆寫原則，快照未提供該欄位時寫入 NULL 而非保留舊值——與其他欄位一致，不為 syllabus 開特例。

來源的 `content` 與 `grading` 有時帶著成對的字面引號（擷取端的殘留）。**同步不做清洗**，原樣寫入：任何正規化都會讓資料庫內容與來源不再逐字對應，增加排查難度；需要時應在呈現層處理。

**格式版本不進入任何判斷。** `meta.version` 僅寫入 `metadata.version` 供人工查閱，同步邏輯一律以「欄位存在與否」決定行為，因此新舊格式可混合匯入而不需分支。

## 4. 考慮過的替代方案（Alternatives Considered）

### 4.1 維持 `class_no` 為課程身分，教師下放至開課層（**未採納**）

此方案讓 `courses` 以 `class_no` 為鍵，教師改掛開課層，評論透過開課記錄得知「哪學期、哪位老師」，課程頁預設聚合全部評論並提供依教師篩選。

| | `class_no` 為身分 | `(class_no, teacher_key)` 為身分 |
|---|---|---|
| 兩學期課程列數 | 4008 | 4146（+3.4%） |
| 教師換人時評論歸屬 | 混用，需靠查詢層篩選分離 | 天然分離 |
| 教師組合部分變動 | 不影響身分 | 產生新課程（7 筆） |

**未採納的理由**：本專案的評價模型包含 `reviews.teacher_style`，且使用者查詢課程的核心動機是判斷「這位老師教的這門課如何」。當教師完全換人（實測 131/325，占兩學期共同課程的 40%），舊評價對新開課幾乎不具參考價值，混用會直接誤導。以查詢層篩選來分離的做法，等於讓資料庫保存一個「本來就不該合併」的聚合，任何忘記加篩選條件的查詢路徑都會洩漏錯誤資訊；把正確性放進身分鍵，則錯誤不可能發生。

碎片化的代價（+3.4%，且集中於每學期輪換教師的大班必修）經評估後接受。

### 4.2 以教師組合的重疊比例判定是否同一門課（**未採納**）

針對 §3.2 的 7 筆部分重疊情形，可設一個重疊比例門檻（例如 Jaccard ≥ 0.5 視為同課）。未採納的理由是該門檻沒有客觀依據，會隨資料變動反覆調整，且使同步結果不再具備可預測性與冪等性——同一份輸入在不同門檻下產生不同的課程列。嚴格集合相等雖然在少數情形下偏保守，但行為完全確定。

### 4.3 以課號（去除班別）為課程身分（**未採納**）

課號→課名的一致性實測為 3330 個課號零衝突，作為鍵在技術上成立。但它會把 `大一體育` 的全部班別、全部教師合併為單一課程，與決策 A 的方向完全相反，且喪失班別維度。僅保留 `subject_code` 作為非鍵欄位供聚合查詢使用。

### 4.4 保留 `limit_cnt` / `admit_cnt` / `wait_cnt`（**未採納**）

三個欄位全專案只寫不讀——僅出現於 `models/course.py` 的定義與 `sync_courses.py` 的 INSERT，未進入 `CourseOut` schema，前端亦無任何引用。語意上是「選課當下的人數快照」，而 `all.json` 由排程產生，寫入的必然是過期數字（實測 `admitCnt` 跨學期變動 269/325）。若日後需要呈現選課熱度，正確做法是另設帶擷取時間戳的記錄表，而非課程層的無時間語意欄位。

**後續佐證**：來源端於格式 3.0.0 已自行移除這三個欄位，本決策與上游方向一致。

### 4.5 新增 `course_offerings` 開課層，每學期一筆（**未採納**）

此方案在 `courses` 之下新增以 `(course_id, semester)` 為鍵的開課表，保存各學期的 `serialNo`、上課時間與加簽卡別；實測有 187 個身分「教師未換、跨學期重複開課」，會各自產生多筆開課記錄。

**未採納的理由**：所增加的歷史資料沒有消費者。課程頁呈現的是「現在這門課長什麼樣」，歷史上課時段與歷屆 `serialNo` 不會出現在任何畫面或查詢中，等於以一張表與一層 join 的複雜度換取無人讀取的資料。決策 B 選擇讓課程資料表只回答當前樣貌。

其延伸方案——**將 `reviews` 的外鍵改指開課記錄**——另因 §3.5 的理由不可行：13/14 的可選學期沒有對應的開課記錄可供連結。

**已知代價**（接受）：

- 無法回答「這門課開過哪些學期」，只有 `last_semester`。中斷開課（114-2 開、115-1 停、115-2 再開）看起來與連續開課無異。
- 失去 §7 退場路徑的無損前提。

## 5. 影響與風險（Consequences）

**正面**

- 跨學期同步從「靜默資料錯置」變為正確且冪等的操作。
- 資料庫可反覆接收任意多個學期的快照，歷史課程與其評價永久保留。
- 課程評價、教師評價、課程資訊三者依 `course_id` 天然分離；未來的衍生資料也可沿用相同邊界。
- 結構維持單層，沒有新增資料表。

**負面與風險**

- 課程列數隨學期累積成長，成長率約 +3.4%/學期（估算基礎為兩份快照，實際值會隨教師輪換頻率浮動）。搜尋結果中同課號多列的呈現方式需要前端配合處理，否則使用者會看到重複課名。
- §3.2 三類邊界情形會產生語意上可議的獨立課程，其中「佔位教師被具體姓名取代」（44 筆）最容易被使用者感知為錯誤。
- `teacher_key` 依賴來源端教師姓名的字串一致性。來源若出現同一人的異體字或空白差異，會產生非預期的課程分裂。兩份快照合計 984 位相異教師姓名，肉眼比對未發現此類重複，但這只是觀察而非保證——這是本設計最脆弱的假設。
- **評價的教師歸屬是推定而非事實。** 使用者在某個 `(class_no, teacher_key)` 頁面上選擇「111-1」送出評價時，資料庫並無 111-1 的開課資料，無從得知該學期實際授課者。歸屬的依據僅是「使用者在哪一頁送出」。此限制由 `all.json` 的歷史涵蓋範圍決定，與 schema 選擇無關，任何方案皆然。前端應明確標示每則評價的自述學期，避免使用者誤以為頁面上的教師即為該則評價的授課者。

## 6. 遷移路徑（Migration Path）

現行正式資料為「一個 `class_no` 一列、帶當前教師組合」，對應新鍵 `(class_no, teacher_key)` 是乾淨的 1:1 映射——**不需要拆列，既有評論、留言、收藏全部原地保留**。

依 AGENTS.md 的 expand/contract 要求分為四個 migration，維持 `v<N>__<revision>__<slug>.py` 命名：

1. **expand**：`courses` 新增 `teacher_key` / `subject_code` / `section`，由既有 `course_teachers` 與 `class_no` 回填後設為 NOT NULL；新增 `latest_external_id` 並由 `external_id` 複製。
2. 建立 `UNIQUE (class_no, teacher_key)`；移除 `UNIQUE(class_no)` 與 `uq_courses_external_id`。
3. 建立 `course_sync_runs`（§3.7.2）。此表獨立於課程結構，無資料需回填。
4. **contract**：移除 `courses.external_id`、`limit_cnt`、`admit_cnt`、`wait_cnt`。

第 4 步必須落後於後端程式碼部署，以確保回滾至前一個應用 SHA 時 schema 仍相容。`docs/database_design.md` 與 ORM 模型須與各 migration 同批更新。

實作時依當時的 migration head 接續編號；重建後的課程身分 migration 為 v30–v34。

## 7. 退場路徑（Exit Path）

若決策 A 在上線後被判定為錯誤（評論碎片化的實際影響超出預期），退回 §4.1 方案的路徑是：以 `class_no` 分組合併 `courses` 列，將同組的 `reviews` / `comments` / `wishlist` 重新指向組內最早的 `course_id`。

依決策 B，此操作**必然遺失「哪則評論對應哪位教師」的資訊**——合併後只剩 `reviews.semester` 的自述文字，而它無法對應到教師。§4.5 曾提出以開課外鍵保住此對應，但該方案因 §3.5 的理由不可行。

因此退場是有損的，決策 A 應視為不易逆轉。這是接受 §4.5 已知代價時一併接受的後果。

## 8. 測試計畫

- 以 `backend/scripts/all.json`（114-2，格式 2.0.0）與 `all-new.json`（115-1，格式 3.0.0）為 fixture，驗證依序同步兩次後：`courses` 為 4146 列、既有 `courses.id` 不變、`last_semester` 對 187 個跨學期重開的身分更新為 115-1。
- 驗證 `syllabus_*` 三欄：115-1 有 2187/2266 門課帶 syllabus 物件（其中 11 門的 `content` 本身為空，故寫入後非空者為 2176），同步後應如實寫入；`syllabus` 為 null 的 79 門與只存在於 114-2 的課程應維持空值。
- 同一份快照連續同步兩次，結果須完全相同（冪等性）。
- 針對教師換人的課程，驗證新舊兩列各自持有獨立的 `course_id`，且第一次同步後建立的 review 仍掛在舊列。
- 驗證 `teacher_key` 對教師順序調換不敏感。
- 驗證 `course_times` 採整批替換：對上課時段變動的課程，同步後不得殘留舊時段（實測有 166 筆屬此情形）。
- 驗證同步不刪除任何未在新快照出現的課程，且其 `last_semester` 保持不變。
- 驗證過期快照守門：對已同步 115-1 的資料庫送入 114-2 快照，須整包拒絕且不產生任何寫入，並留下一筆 `status = 'rejected'` 的執行記錄。
- 驗證參照完整性（§3.7.1）：對三種 dangling 參照各構造一份異常快照，須在產生 SQL 前中止且不產生任何寫入；空 `departmentIds` 則須通過並僅記錄警告。
- 驗證執行記錄（§3.7.2）：成功、失敗、拒絕三種路徑各寫入一筆 `course_sync_runs`，`affected` 的各表列數與實際寫入相符。
- ~~驗證 `GET /api/v1/admin/sync/{job_id}`：未取走的 job 回報 `queued`；缺少或錯誤的 `x-sync-secret-key` 回 401。~~ 端點已依 ADR 0003 移除。

### 8.1 交易成本實測

依 AGENTS.md「Consider existing data and lock duration」，於 Postgres 18 實測完整快照同步：

| 情境 | 耗時 | 最慢的單一 statement |
|---|---|---|
| 114-2 匯入空庫 | 0.38–0.46 s | `course_times` 寫入 5466 列，101 ms |
| 115-1 疊加其上 | 0.48–0.83 s | `courses` 寫入 2266 列，424 ms |
| 115-1 重播（穩定態） | 0.41–0.50 s | `courses` 2266 列，152 ms |

**耗時遠低於 `arq_job_timeout`（300 秒），不需調整，也不需分批提交。**

鎖定範圍方面，交易期間對共用資料表只取得 `RowExclusiveLock`（寫入用，不阻擋讀取）、`AccessShareLock` 與外鍵檢查的 `RowShareLock`。唯一的 `AccessExclusiveLock` 落在 `_sync_course_scope` 暫存表及其索引與 TOAST——暫存表是 session 私有的，不影響任何其他連線。**同步不會阻擋站上的讀取流量。**

參數化後每次同步送出的 SQL 文字約 5 KiB（原為 703 KiB），值以陣列參數傳遞。

## 9. 待確認事項

- 前端在搜尋結果中如何呈現同課號的多筆教師變體（並列、或以課號摺疊後展開），尚未設計。
- 佔位教師名稱（`指導教授` / `教授群` / `各專家`）是否要在 `teacher_key` 計算前做映射豁免，暫緩決定，待實際觀察使用者回饋。
- 評價頁面如何標示「該學期實際授課者未知」（§5 最後一項），尚未設計。

## 10. 明確不做的事（Non-Goals）

- **不為停開課程加上標記或篩選。** 依 §3.4 同步不刪除課程，隨學期累積，搜尋結果會混入已停開的課，且除 `last_semester` 外無其他訊號可資區分。此行為經評估後接受，不在本 ADR 範圍內處理。
- **不保留開課歷史**（§4.5）。
- **不記錄選課人數**（§4.4）。
