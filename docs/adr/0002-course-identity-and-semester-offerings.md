# ADR 0002：課程身分模型——以「課號 + 教師組合」界定一門課，並將學期資料拆為開課層

- **狀態**：Accepted（尚未實作；本 ADR 先行定案，migration 與 `sync_courses` 改寫另行處理）
- **日期**：2026-09-12
- **關聯模組**：`app.services.sync_courses`、`app.tasks.course_tasks`、`app.api.v1.endpoints.admin`（`POST /api/v1/admin/sync`）、`courses` / `course_teachers` / `course_times` / `course_departments` / `course_colleges` 資料表
- **關聯規範**：AGENTS.md「Database and migrations」——本 ADR 所規劃的 migration 屬破壞性變更，必須依該章節採 expand/contract，並與 `docs/database_design.md` 同批更新。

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

1. 新學期的某門課帶著舊學期用過的 `serialNo` 進來 → `ON CONFLICT (external_id)` 命中一筆**毫不相干**的既有課程 → 就地覆寫其 `class_no` / `title`，該列累積的 `reviews`、`comments`、`wishlist`、`ai_summary_jobs` 全部靜默接到錯誤的課程底下。
2. 覆寫後的 `class_no` 若與另一筆既有列相同，觸發 `UNIQUE(class_no)` → IntegrityError → 整個 transaction rollback → ARQ `retry_jobs=True, max_tries=3` 再撞兩次後失敗。

情況 1 比情況 2 更常見，也更危險——它不會報錯。

此外，現行單表結構在語意上**無法同時容納兩個學期**：115-1 有 1941 門是 114-2 沒有的，114-2 有 1742 門在 115-1 沒開。任何覆蓋式同步都會讓其中一批課程連同評論消失。

## 2. 決策摘要（Decision）

| # | 決策 | 一句話 |
|---|---|---|
| A | **課程身分 = `(class_no, teacher_key)`** | 同課號但教師組合不同，視為兩門各自獨立的課程 |
| B | **新增 `course_offerings` 開課層** | 每學期的 `serialNo`、上課時間、加簽卡別下放到開課層，`serialNo` 從「鍵」降級為「該學期的欄位」 |
| C | **刪除 `limit_cnt` / `admit_cnt` / `wait_cnt`** | 選課人數快照，全專案只寫不讀 |

決策 A 是本 ADR 的核心，也是最需要留下記錄的取捨——它以「評論池碎片化」為代價，換取「教師換人時評價不混用」的正確性。取捨理由見 §4。

三者的共同設計原則：**任何跨學期會變動的資料，不得出現在課程身分鍵或課程層欄位上。** 違反這條會讓同步在下一個學期再次失效。

## 3. 詳細設計

### 3.1 資料模型

```sql
-- 一組「課號 + 教師組合」= 一門課；評論、摘要、收藏都掛在這裡
courses
  id              PK
  class_no        TEXT NOT NULL           -- PE1022-A
  subject_code    TEXT NOT NULL           -- PE1022（聚合與搜尋用，非鍵）
  section         TEXT NOT NULL           -- A / B / *
  teacher_key     TEXT NOT NULL           -- 正規化教師組合，見 3.2
  title           TEXT NOT NULL
  credit          SMALLINT NOT NULL
  course_type     course_type_enum NOT NULL
  first_semester  TEXT
  last_semester   TEXT
  updated_at      TIMESTAMPTZ NOT NULL
  UNIQUE (class_no, teacher_key)          -- 取代 UNIQUE(class_no)
  -- uq_courses_external_id 移除；external_id 欄位移除
  -- limit_cnt / admit_cnt / wait_cnt 移除

-- 教師組合已屬課程身分，恆定不變，維持在課程層
course_teachers   (course_id, teacher_id, sort_order)

-- 同一門課（同教師）重複開課時，每學期一筆
course_offerings
  id              PK
  course_id       FK -> courses.id ON DELETE CASCADE
  semester        TEXT NOT NULL           -- 114-2
  external_id     INTEGER NOT NULL        -- 該學期的 serialNo
  password_card   TEXT NOT NULL DEFAULT 'NONE'
  UNIQUE (course_id, semester)
  UNIQUE (semester, external_id)          -- serialNo 只在學期內唯一

-- 跨學期會變（166/325），下放到開課層
course_times      (offering_id, day, period)

-- 跨學期穩定（3/325），維持在課程層
course_departments (course_id, department_id)
course_colleges    (course_id, college_id)
```

`course_offerings` 在決策 A 之下仍然必要：實測有 **187 個身分是「教師未換、跨學期重複開課」**，這些身分仍需分別保存各學期的 `serialNo`、上課時間與加簽卡別。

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

### 3.3 同步流程的衝突鍵

`sync_courses.generate_course_sync_sql` 需要對應調整：

| 目標表 | 現行衝突鍵 | 變更後 |
|---|---|---|
| `courses` | `ON CONFLICT (external_id)` | `ON CONFLICT (class_no, teacher_key)` |
| `course_offerings` | （不存在） | `ON CONFLICT (course_id, semester)` |
| `course_teachers` | `ON CONFLICT (course_id, teacher_id)` | 不變 |
| `course_times` | `ON CONFLICT (course_id, day, period)` | 改以 `offering_id` 為準 |
| `colleges` / `departments` / `teachers` | 不變 | 不變 |

後續各段關聯 SQL 目前以 `JOIN courses c ON c.external_id = v.course_external_id` 回查 `courses.id`，因 `external_id` 移出課程層，需改為以 `(class_no, teacher_key)` 回查。

`courses.first_semester` 於 INSERT 時寫入，`DO UPDATE` 時不得覆寫；`last_semester` 則每次同步更新為當次快照的學期。

### 3.4 同步的非破壞性語意

同步**只做 upsert，不刪除**。某門課在新學期沒有開課，只代表 `course_offerings` 不會多出該學期的一筆，`courses` 該列與其評論原封不動保留。這是讓歷史評價得以長期累積的前提。

### 3.5 驗證

上述鍵已針對兩份真實快照（114-2、115-1，合計 4333 筆課程記錄）完整驗證：

```
課程身分 (class_no, teacher_key)   4146 筆
同學期內身分重複                    0
(semester, external_id) 衝突        0
同一身分出現不同課名                 0
跨學期重複出現的身分（教師未變）       187
```

## 4. 考慮過的替代方案（Alternatives Considered）

### 4.1 維持 `class_no` 為課程身分，教師下放至開課層（曾被提議，**未採納**）

此方案讓 `courses` 以 `class_no` 為鍵，教師改掛 `course_offerings`，評論透過 `offering_id` 記錄「哪學期、哪位老師」，課程頁預設聚合全部評論並提供依教師篩選。

其優點在於避免評論池碎片化，且能保留教師維度。實測代價比較：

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

三個欄位全專案只寫不讀——僅出現於 `models/course.py` 的定義與 `sync_courses.py` 的 INSERT，未進入 `CourseOut` schema，前端亦無任何引用。語意上是「選課當下的人數快照」，而 `all.json` 由排程產生，寫入的必然是過期數字（實測 `admitCnt` 跨學期變動 269/325）。若日後需要呈現選課熱度，正確位置是 `course_offerings` 加上明確的擷取時間戳，而非課程層的無時間語意欄位。

## 5. 影響與風險（Consequences）

**正面**

- 跨學期同步從「靜默資料錯置」變為正確且冪等的操作。
- 資料庫可同時容納任意多個學期，歷史課程與其評價永久保留。
- 課程評價、教師評價、課程資訊三者依 `course_id` 天然分離，`ai_summary_jobs` 掛在 `course_id` 上，AI 摘要自動按教師各出一份，無須額外改動。

**負面與風險**

- 課程列數隨學期累積成長，成長率約 +3.4%/學期（估算基礎為兩份快照，實際值會隨教師輪換頻率浮動）。搜尋結果中同課號多列的呈現方式需要前端配合處理，否則使用者會看到重複課名。
- §3.2 三類邊界情形會產生語意上可議的獨立課程，其中「佔位教師被具體姓名取代」（44 筆）最容易被使用者感知為錯誤。
- `teacher_key` 依賴來源端教師姓名的字串一致性。來源若出現同一人的異體字或空白差異，會產生非預期的課程分裂。兩份快照合計 984 位相異教師姓名，肉眼比對未發現此類重複，但這只是觀察而非保證——這是本設計最脆弱的假設。

## 6. 遷移路徑（Migration Path）

現行正式資料為「一個 `class_no` 一列、帶當前教師組合」，對應新鍵 `(class_no, teacher_key)` 是乾淨的 1:1 映射——**不需要拆列，既有評論、留言、收藏全部原地保留**。

依 AGENTS.md 的 expand/contract 要求分為四個 migration，維持 `v<N>__<revision>__<slug>.py` 命名：

1. **expand**：`courses` 新增 `teacher_key` / `subject_code` / `section` / `first_semester`，由既有 `course_teachers` 與 `class_no` 回填後設為 NOT NULL。
2. 建立 `UNIQUE (class_no, teacher_key)`；移除 `UNIQUE(class_no)` 與 `uq_courses_external_id`。
3. 建立 `course_offerings`，以既有 `last_semester` + `external_id` + `password_card` 回填一筆；`course_times` 改掛 `offering_id`。
4. **contract**：移除 `courses.external_id`、`limit_cnt`、`admit_cnt`、`wait_cnt`、`password_card`。

第 4 步必須落後於後端程式碼部署，以確保回滾至前一個應用 SHA 時 schema 仍相容。`docs/database_design.md` 與 ORM 模型須與各 migration 同批更新。

## 7. 退場路徑（Exit Path）

若決策 A 在上線後被判定為錯誤（評論碎片化的實際影響超出預期），退回 §4.1 方案的路徑是：以 `class_no` 分組合併 `courses` 列，將同組的 `reviews` / `comments` / `wishlist` 重新指向組內最早的 `course_id`，再把 `teacher_key` 的內容轉移到 `course_offerings`。此操作會遺失「哪則評論對應哪位教師」的資訊，除非在合併前先為每則評論回填 `offering_id`。

**因此建議在實作階段即為 `reviews` 補上 `offering_id` FK**（取代現行純文字的 `reviews.semester`）。這不影響決策 A 的任何結構，但它是唯一能讓上述退場路徑無損的前提。

## 8. 測試計畫

- 以 `backend/scripts/all.json`（114-2）與 `all-nextyear.json`（115-1）為 fixture，驗證連續兩次同步後：課程列數為 4146、`course_offerings` 列數為 4333、既有 `courses.id` 不變。
  **前置作業**：`all-nextyear.json` 目前未納入版本控制，實作階段需先將其（或由其裁切出的精簡 fixture）提交至 repo，測試才具可重現性。
- 同一份快照連續同步兩次，結果須完全相同（冪等性）。
- 針對教師換人的課程，驗證新舊兩列各自持有獨立的 `course_id`，且第一次同步後建立的 review 仍掛在舊列。
- 驗證 `teacher_key` 對教師順序調換不敏感。
- 驗證同步不刪除任何未在新快照出現的課程。

## 9. 待確認事項

- 前端在搜尋結果中如何呈現同課號的多筆教師變體（並列、或以課號摺疊後展開），尚未設計。
- 佔位教師名稱（`指導教授` / `教授群` / `各專家`）是否要在 `teacher_key` 計算前做映射豁免，暫緩決定，待實際觀察使用者回饋。
