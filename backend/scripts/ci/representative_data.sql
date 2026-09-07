-- 代表性資料，供「從前一個 head 升級」的 CI 測試使用。
--
-- 目的不是覆蓋所有欄位，而是讓每個主要表都有列存在，且外鍵、enum、
-- nullable 評分與軟刪除等會在 migration 中被動到的形狀都有代表。
-- 只使用合成值，不得放入任何真實使用者資料。

INSERT INTO colleges (id, code, name) VALUES
  (1, 'EE', '電機資訊學院');

INSERT INTO departments (id, code, name, college_id) VALUES
  (1, 'CSIE', '資訊工程學系', 1);

INSERT INTO teachers (id, name) VALUES
  (1, '王測試'),
  (2, '李測試');

INSERT INTO courses (id, external_id, class_no, title, credit, course_type, last_semester) VALUES
  (1, 900001, 'CS101A', '資料結構', 3, 'REQUIRED', '114-1'),
  (2, 900002, 'CS102B', '演算法特論', 3, 'ELECTIVE', '114-1');

INSERT INTO course_times (course_id, day, period) VALUES
  (1, 1, '3'),
  (1, 1, '4'),
  (2, 3, '5');

INSERT INTO course_teachers (course_id, teacher_id) VALUES (1, 1), (2, 2);
INSERT INTO course_departments (course_id, department_id) VALUES (1, 1), (2, 1);
INSERT INTO course_colleges (course_id, college_id) VALUES (1, 1), (2, 1);

INSERT INTO users (id, email, hashed_password, display_name, is_active, email_verified) VALUES
  ('11111111-1111-4111-8111-111111111111', '100000001@cc.ncu.edu.tw', '$2b$12$ciciciciciciciciciciciciciciciciciciciciciciciciciciic', 'CI User A', true, true),
  ('22222222-2222-4222-8222-222222222222', '100000002@cc.ncu.edu.tw', '$2b$12$ciciciciciciciciciciciciciciciciciciciciciciciciciciic', 'CI User B', true, false);

-- 三則評價：全部評分、只評部分項目（其餘為 NULL）、以及軟刪除
INSERT INTO reviews (id, course_id, user_id, title, content, gain, high_score, easiness, teacher_style, semester, weekly_hours, textbook, is_deleted) VALUES
  (1, 1, '11111111-1111-4111-8111-111111111111', '[114-1] 資料結構', '全部項目都評了', 5, 4, 3, 4, '114-1', 6, '課本 A', false),
  (2, 1, '22222222-2222-4222-8222-222222222222', '[114-1] 資料結構', '只評了收穫', 4, NULL, NULL, NULL, '114-1', NULL, NULL, false),
  (3, 2, '11111111-1111-4111-8111-111111111111', '[114-1] 演算法特論', '已軟刪除', NULL, NULL, NULL, NULL, '114-1', NULL, NULL, true);

INSERT INTO comments (id, course_id, user_id, parent_id, content, is_deleted) VALUES
  (1, 1, '11111111-1111-4111-8111-111111111111', NULL, '根留言', false),
  (2, 1, '22222222-2222-4222-8222-222222222222', 1, '回覆留言', false);

INSERT INTO wishlist (course_id, user_id) VALUES
  (2, '11111111-1111-4111-8111-111111111111');

INSERT INTO refresh_tokens (user_id, token_hash, expires_at) VALUES
  ('11111111-1111-4111-8111-111111111111', 'ci-synthetic-token-hash-0000000000000000000000000000', now() + interval '1 day');

INSERT INTO email_verification_tokens (user_id, token, expires_at) VALUES
  ('22222222-2222-4222-8222-222222222222', '33333333-3333-4333-8333-333333333333', now() + interval '1 day');

SELECT setval('colleges_id_seq', 100);
SELECT setval('departments_id_seq', 100);
SELECT setval('teachers_id_seq', 100);
SELECT setval('courses_id_seq', 100);
SELECT setval('reviews_id_seq', 100);
SELECT setval('comments_id_seq', 100);
