-- FINPULSE Demo Data Snapshot (Auto-loaded by MySQL /docker-entrypoint-initdb.d/)
-- Strictly infrastructure volume initialization; application runtime reads 100% from MySQL & MinIO.
SET NAMES utf8mb4;
SET CHARACTER SET utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- ==================== auth_db ====================
USE `auth_db`;
DELETE FROM `sessions`;
DELETE FROM `email_otps`;
DELETE FROM `users`;
INSERT INTO `users` (`user_id`, `full_name`, `email`, `status`, `role`, `currency`, `avatar_url`, `last_login_at`, `created_at`, `updated_at`) VALUES
  ('0693f636-daca-4c4c-a558-f668118f2421', 'Nguyễn Minh Quân', 'public@gmail.com', 'ACTIVE', 'USER', 'VND', NULL, '2026-12-07 10:55:29', '2026-12-06 09:00:00', '2026-12-07 10:55:29'),
  ('0a45a74c-2f2a-4d7e-b860-742c6f93aaa2', 'Trần Thu Hà', 'tranthuha.hcm@gmail.com', 'ACTIVE', 'USER', 'VND', NULL, '2026-12-07 08:40:00', '2026-12-05 10:15:00', '2026-12-07 10:48:02'),
  ('11111111-1111-1111-1111-111111111111', 'Quản trị viên hệ thống', 'admin@gmail.com', 'ACTIVE', 'ADMIN', 'VND', NULL, '2026-12-07 10:54:02', '2026-08-25 08:30:00', '2026-12-07 10:54:02'),
  ('1f233286-33d3-4cc6-b3c2-619259254fb6', 'Cao Nhật Minh', 'caonhatminh.ba@gmail.com', 'ACTIVE', 'USER', 'VND', NULL, '2026-12-06 20:55:00', '2026-10-02 14:05:00', '2026-12-07 10:49:37'),
  ('3212c4a4-fe8d-4583-8883-a62a821fe6ac', 'Lý Mỹ Duyên', 'lymyduyen.acc@gmail.com', 'ACTIVE', 'USER', 'VND', NULL, '2026-12-03 19:50:00', '2026-11-11 09:25:00', '2026-12-07 10:49:33'),
  ('47dda9be-3807-4363-8714-ab5d805a12bf', 'Lê Hoàng Nam', 'lehoangnam.dev@gmail.com', 'ACTIVE', 'USER', 'VND', NULL, '2026-12-06 21:15:00', '2026-12-03 14:20:00', '2026-12-07 10:49:17'),
  ('530a6c7a-5f5b-42ab-a681-db1b2c36d9e6', 'Phan Tuấn Kiệt', 'phantuankiet@gmail.com', 'LOCKED', 'USER', 'VND', NULL, '2026-11-20 14:22:00', '2026-11-14 17:30:00', '2026-12-07 10:49:33'),
  ('83cd0ed1-6276-4f58-8d19-c6d931f3c262', 'Đinh Trọng Nghĩa', 'dinhtrongnghia@gmail.com', 'ACTIVE', 'USER', 'VND', NULL, '2026-12-02 20:15:00', '2026-10-30 16:10:00', '2026-12-07 10:49:35'),
  ('87a26f61-7c99-4afe-8635-dbe324b054b1', 'Trịnh Đức Anh', 'trinhducanh.pm@gmail.com', 'ACTIVE', 'USER', 'VND', NULL, '2026-12-06 23:00:00', '2026-11-08 14:55:00', '2026-12-07 10:49:34'),
  ('9b714cd1-262a-47b8-b089-16bd1245943b', 'Bùi Quốc Bảo', 'buiquocbao.it@gmail.com', 'ACTIVE', 'USER', 'VND', NULL, '2026-12-06 18:05:00', '2026-11-24 08:50:00', '2026-12-07 10:49:24'),
  ('9f55f596-e094-49bb-89c6-542a383b55bb', 'Đỗ Phương Thảo', 'dophuongthao.mkt@gmail.com', 'ACTIVE', 'USER', 'VND', NULL, '2026-12-07 09:12:00', '2026-11-16 10:05:00', '2026-12-07 10:49:31'),
  ('9fba14cf-948e-4642-a137-20cf8bf369d8', 'Đặng Khánh Linh', 'dangkhanhlinh@gmail.com', 'ACTIVE', 'USER', 'VND', NULL, '2026-12-05 20:30:00', '2026-11-26 11:10:00', '2026-12-07 10:49:22'),
  ('a5afe588-2036-464c-a1ee-109162159ba1', 'Nguyễn Khánh Vy', 'nguyenkhanhvy.pr@gmail.com', 'ACTIVE', 'USER', 'VND', NULL, '2026-11-29 18:30:00', '2026-09-24 11:30:00', '2026-12-07 10:49:37'),
  ('af6bb2cd-77d9-479a-9dde-24bed2fb8fd6', 'Ngô Gia Huy', 'ngogiahuy.design@gmail.com', 'ACTIVE', 'USER', 'VND', NULL, '2026-12-06 12:45:00', '2026-11-19 13:40:00', '2026-12-07 10:49:29'),
  ('b2306a05-a70f-4641-85c9-972c6a9ce28e', 'Dương Minh Khôi', 'duongminhkhoi@gmail.com', 'ACTIVE', 'USER', 'VND', NULL, '2026-12-01 21:05:00', '2026-10-21 19:00:00', '2026-12-07 10:49:35'),
  ('c0a05723-aa3d-4459-801e-31b02af7fe98', 'Hoàng Thanh Trúc', 'hoangthanhtruc@gmail.com', 'ACTIVE', 'USER', 'VND', NULL, '2026-12-04 22:10:00', '2026-11-21 15:15:00', '2026-12-07 10:49:27'),
  ('d31b5a9e-f60e-48d1-940a-ae0c1568a1e5', 'Mai Thanh Vân', 'maithanhvan.vn@gmail.com', 'ACTIVE', 'USER', 'VND', NULL, '2026-12-04 13:20:00', '2026-10-17 10:50:00', '2026-12-07 10:49:36'),
  ('e1d1d088-7ddb-4b88-be3b-41a1a6087592', 'Phạm Ngọc Ánh', 'phamngocanh.fin@gmail.com', 'ACTIVE', 'USER', 'VND', NULL, '2026-12-07 07:55:00', '2026-12-01 09:30:00', '2026-12-07 10:49:19'),
  ('e24b2088-c845-43d6-8227-564a4ef26120', 'Võ Minh Tuấn', 'vominhtuan.sg@gmail.com', 'LOCKED', 'USER', 'VND', NULL, '2026-11-30 19:10:00', '2026-11-28 16:45:00', '2026-12-07 10:49:22'),
  ('ea2d0fc3-bb37-4e56-adee-b8606ac9ca8a', 'Lương Thùy Dương', 'luongthuyduong@gmail.com', 'ACTIVE', 'USER', 'VND', NULL, '2026-12-05 19:45:00', '2026-10-07 09:15:00', '2026-12-07 10:49:36'),
  ('f3d69c97-a08c-4180-bcd0-13310a775f0a', 'Hồ Bảo Châu', 'hobaochau.edu@gmail.com', 'ACTIVE', 'USER', 'VND', NULL, '2026-12-06 16:40:00', '2026-10-26 08:40:00', '2026-12-07 10:49:35'),
  ('f455818b-e71b-454b-a47c-36faa60e0d9b', 'Vũ Ngọc Hân', 'vungochan.hr@gmail.com', 'ACTIVE', 'USER', 'VND', NULL, '2026-12-05 17:35:00', '2026-11-05 11:20:00', '2026-12-07 10:49:34'),
  ('f80b3dca-e83c-42e5-a88c-00b8641d0d67', 'Tạ Quang Vinh', 'taquangvinh.eng@gmail.com', 'LOCKED', 'USER', 'VND', NULL, '2026-10-25 10:00:00', '2026-10-12 15:35:00', '2026-12-07 10:49:36'),
  ('fc628087-b9ba-4fe7-9477-7eaa0e92b0ae', 'Hà Quốc Thịnh', 'haquocthinh.ops@gmail.com', 'ACTIVE', 'USER', 'VND', NULL, '2026-12-03 08:25:00', '2026-09-15 16:20:00', '2026-12-07 10:49:38');

DELETE FROM `system_settings`;
INSERT INTO `system_settings` (`setting_key`, `setting_value`, `updated_by`, `updated_at`) VALUES
  ('allow_registration', 'true', '11111111-1111-1111-1111-111111111111', '2026-12-07 10:38:47'),
  ('default_alert_threshold', '80', '11111111-1111-1111-1111-111111111111', '2026-12-07 10:38:47'),
  ('default_reminder_time', '20:00', '11111111-1111-1111-1111-111111111111', '2026-12-07 10:38:48'),
  ('max_attachment_size_mb', '10', '11111111-1111-1111-1111-111111111111', '2026-12-07 10:38:48');

DELETE FROM `admin_audit_logs`;
INSERT INTO `admin_audit_logs` (`log_id`, `admin_id`, `admin_email`, `action`, `target_type`, `target_label`, `detail`, `ip_address`, `created_at`) VALUES
  ('00588ed4-10a6-4b86-b90a-9150b5393800', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_CATEGORY', 'CATEGORY', 'Di chuyển', 'Thêm danh mục mặc định (EXPENSE)', '127.0.0.1', '2026-12-07 10:35:53'),
  ('05ef810f-527d-4f69-8a0e-1a73bc09a17d', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_USER', 'USER', 'dangkhanhlinh@gmail.com', 'Cấp mới tài khoản vai trò USER và gửi email bàn giao', '127.0.0.1', '2026-12-07 10:47:26'),
  ('1f2f0499-d745-4014-b1c0-4b0009c3aa61', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'DELETE_USER', 'USER', 'e2e9def357b@finpulse.local', 'Xóa tài khoản và thu dọn toàn bộ dữ liệu liên dịch vụ', '127.0.0.1', '2026-12-07 10:38:55'),
  ('242d05d2-56d3-4c4c-83bd-851a8d46cc93', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_USER', 'USER', 'trinhducanh.pm@gmail.com', 'Cấp mới tài khoản vai trò USER và gửi email bàn giao', '127.0.0.1', '2026-12-07 10:47:41'),
  ('25ad9735-82b7-4f9b-b824-10de7b27e278', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'UPDATE_SETTINGS', 'SYSTEM', 'system_settings', 'Đóng đăng ký mới; Ngưỡng cảnh báo mặc định 70%; Giờ nhắc mặc định 21:35; Tệp đính kèm tối đa 1MB', '127.0.0.1', '2026-12-07 10:38:35'),
  ('261e3273-42a3-4a55-a66b-d2acfb2145d4', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_USER', 'USER', 'buiquocbao.it@gmail.com', 'Cấp mới tài khoản vai trò USER và gửi email bàn giao', '127.0.0.1', '2026-12-07 10:47:29'),
  ('2f827353-0359-40d7-80b9-b6658640b8ff', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_USER', 'USER', 'maithanhvan.vn@gmail.com', 'Cấp mới tài khoản vai trò USER và gửi email bàn giao', '127.0.0.1', '2026-12-07 10:47:50'),
  ('3a77d5cb-b9e3-45f9-99c5-58f05f19ec8a', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_CATEGORY', 'CATEGORY', 'Ăn uống', 'Thêm danh mục mặc định (EXPENSE)', '127.0.0.1', '2026-12-07 10:35:46'),
  ('3da88136-8c1b-4466-a0c5-6aa3de041db6', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'SEND_BROADCAST', 'BROADCAST', 'Bảo trì E2E e277f3', 'Gửi thông báo tới 2 người dùng', '127.0.0.1', '2026-12-07 10:38:33'),
  ('40e9061a-eb3b-425e-beef-93428910aecb', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'ARCHIVE_CATEGORY', 'CATEGORY', 'SysCat E2E', 'Ẩn danh mục mặc định', '127.0.0.1', '2026-12-07 10:38:26'),
  ('43c17abd-ae41-4ef4-862f-d20ad8e7ca8d', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'UNLOCK_USER', 'USER', 'e2e9def357b@finpulse.local', 'Mở khóa tài khoản', '127.0.0.1', '2026-12-07 10:38:53'),
  ('479e3cc6-8f8a-4f41-9501-2e7f901ebc79', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_USER', 'USER', 'prove7f11364@finpulse.local', 'Cấp mới tài khoản vai trò USER và gửi email bàn giao', '127.0.0.1', '2026-12-07 10:38:39'),
  ('498d2c63-1bd1-41ad-b11c-764bfe9b151f', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_USER', 'USER', 'hoangthanhtruc@gmail.com', 'Cấp mới tài khoản vai trò USER và gửi email bàn giao', '127.0.0.1', '2026-12-07 10:47:30'),
  ('4c65cf79-393e-48b0-85d4-4504db2fc292', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_CATEGORY', 'CATEGORY', 'Ăn ngoài', 'Thêm danh mục mặc định (EXPENSE)', '127.0.0.1', '2026-12-07 10:35:48'),
  ('52b14495-e28f-42f7-9ee2-e0f702265404', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_CATEGORY', 'CATEGORY', 'Tiền thưởng', 'Thêm danh mục mặc định (INCOME)', '127.0.0.1', '2026-12-07 10:35:44'),
  ('560b6369-aa36-4a58-b2b6-cbca4a9638c6', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_CATEGORY', 'CATEGORY', 'Hóa đơn điện nước', 'Thêm danh mục mặc định (EXPENSE)', '127.0.0.1', '2026-12-07 10:35:52'),
  ('5931b16e-0c5a-4d24-b8de-af1a0e7be3ec', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_USER', 'USER', 'ngogiahuy.design@gmail.com', 'Cấp mới tài khoản vai trò USER và gửi email bàn giao', '127.0.0.1', '2026-12-07 10:47:33'),
  ('5b481c43-97d7-4d96-bd1f-d88cf39017d0', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_CATEGORY', 'CATEGORY', 'Sức khỏe', 'Thêm danh mục mặc định (EXPENSE)', '127.0.0.1', '2026-12-07 10:35:58'),
  ('5df11d85-6bc0-43f0-bb83-d817f82791c5', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'UPDATE_SETTINGS', 'SYSTEM', 'system_settings', 'Mở đăng ký mới; Ngưỡng cảnh báo mặc định 80%; Giờ nhắc mặc định 20:00; Tệp đính kèm tối đa 10MB', '127.0.0.1', '2026-12-07 10:38:48'),
  ('5e9d5f20-aa95-4f53-bfe2-a5ec9cbb7300', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'DELETE_CATEGORY', 'CATEGORY', 'SysCat E2E', 'Xóa vĩnh viễn danh mục mặc định chưa phát sinh dữ liệu', '127.0.0.1', '2026-12-07 10:38:30'),
  ('65bc9a69-fa08-4fd8-a54e-ac25a61d51ee', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CHANGE_ROLE', 'USER', 'recoveredfffc2481@finpulse.local', 'Chuyển vai trò sang ADMIN', '127.0.0.1', '2026-12-07 10:38:45'),
  ('7293b75c-ca24-47d0-957b-dce1388f6e3f', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_CATEGORY', 'CATEGORY', 'Đổ xăng', 'Thêm danh mục mặc định (EXPENSE)', '127.0.0.1', '2026-12-07 10:35:54'),
  ('75669ae7-c57d-491d-8067-bbdf6b603f94', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'ARCHIVE_CATEGORY', 'CATEGORY', 'Chi phí khác', 'Ẩn danh mục mặc định', '127.0.0.1', '2026-12-07 10:36:00'),
  ('7d4290d9-4bf1-48a7-b3aa-3a572d7c9f3f', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_CATEGORY', 'CATEGORY', 'SysCat E2E', 'Thêm danh mục mặc định (EXPENSE)', '127.0.0.1', '2026-12-07 10:38:25'),
  ('80610cb2-9e14-4cda-a3ba-ae6e65f109f4', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_CATEGORY', 'CATEGORY', 'Tiền nhà', 'Thêm danh mục mặc định (EXPENSE)', '127.0.0.1', '2026-12-07 10:35:51'),
  ('898d531e-3af5-42aa-aa25-410feffcdc36', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_CATEGORY', 'CATEGORY', 'Tiền lương', 'Thêm danh mục mặc định (INCOME)', '127.0.0.1', '2026-12-07 10:35:43'),
  ('8b60f4f1-de89-4643-bdc1-d4d916f308c1', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'SEND_BROADCAST', 'BROADCAST', 'Nhắc lịch rà soát ngân sách tháng 12', 'Gửi thông báo tới 1 người dùng', '127.0.0.1', '2026-12-07 10:36:04'),
  ('8bd8a1b0-1fdf-429f-bde4-04bcc19dcdd0', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_USER', 'USER', 'public@gmail.com', 'Cấp mới tài khoản vai trò USER và gửi email bàn giao', '127.0.0.1', '2026-12-07 10:36:02'),
  ('8c105528-4ebd-46ad-acfc-a792e545a9bb', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_USER', 'USER', 'lehoangnam.dev@gmail.com', 'Cấp mới tài khoản vai trò USER và gửi email bàn giao', '127.0.0.1', '2026-12-07 10:47:19'),
  ('8d9f3556-a177-47fc-987f-eba181ad13b2', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_CATEGORY', 'CATEGORY', 'Đặt xe', 'Thêm danh mục mặc định (EXPENSE)', '127.0.0.1', '2026-12-07 10:35:55'),
  ('903c388a-5cff-4072-a417-2264c654fa73', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_USER', 'USER', 'dinhtrongnghia@gmail.com', 'Cấp mới tài khoản vai trò USER và gửi email bàn giao', '127.0.0.1', '2026-12-07 10:47:45'),
  ('91ef42fb-4c21-48be-a2ab-af971d82b636', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'LOCK_USER', 'USER', 'phantuankiet@gmail.com', 'Khóa tài khoản và thu hồi toàn bộ phiên', '127.0.0.1', '2026-12-07 10:47:39'),
  ('9925f746-040f-452f-b925-645404063fd3', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'RECALL_BROADCAST', 'BROADCAST', 'Bảo trì E2E e277f3', 'Thu hồi 2 thông báo đã phát', '127.0.0.1', '2026-12-07 10:38:34'),
  ('9b8b0624-5b54-4c68-bfd4-a12776b27932', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_USER', 'USER', 'taquangvinh.eng@gmail.com', 'Cấp mới tài khoản vai trò USER và gửi email bàn giao', '127.0.0.1', '2026-12-07 10:47:52'),
  ('9d1cd270-e2ab-40c6-9d69-021bbe5f330f', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_USER', 'USER', 'nguyenkhanhvy.pr@gmail.com', 'Cấp mới tài khoản vai trò USER và gửi email bàn giao', '127.0.0.1', '2026-12-07 10:48:00'),
  ('a187dfb2-3633-490d-b671-5dee2df8f803', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_USER', 'USER', 'haquocthinh.ops@gmail.com', 'Cấp mới tài khoản vai trò USER và gửi email bàn giao', '127.0.0.1', '2026-12-07 10:48:02'),
  ('a745a1e3-a933-439a-bfd3-b9159d7e3f2a', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'RUN_RECURRING_JOB', 'SYSTEM', 'recurring-worker', 'Quét giao dịch định kỳ toàn hệ thống (tạo 0 giao dịch)', '127.0.0.1', '2026-12-07 10:38:48'),
  ('abec51ec-6b0f-4eb5-82e6-5cd9fcfb4595', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'LOCK_USER', 'USER', 'vominhtuan.sg@gmail.com', 'Khóa tài khoản và thu hồi toàn bộ phiên', '127.0.0.1', '2026-12-07 10:47:24'),
  ('b1d2370b-fc5e-46a1-9c8f-a14b889841f6', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_CATEGORY', 'CATEGORY', 'Đồ dùng cá nhân', 'Thêm danh mục mặc định (EXPENSE)', '127.0.0.1', '2026-12-07 10:35:57'),
  ('b29631fc-eaf9-4379-af46-df96dc489b91', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'LOCK_USER', 'USER', 'taquangvinh.eng@gmail.com', 'Khóa tài khoản và thu hồi toàn bộ phiên', '127.0.0.1', '2026-12-07 10:47:52'),
  ('b46e744a-1ec2-4ec1-a0c5-f93806b23762', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_USER', 'USER', 'tranthuha.hcm@gmail.com', 'Cấp mới tài khoản vai trò USER và gửi email bàn giao', '127.0.0.1', '2026-12-07 10:47:17'),
  ('b56592cc-b6fc-4237-860f-4578a4af3dff', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_CATEGORY', 'CATEGORY', 'Chi phí khác', 'Thêm danh mục mặc định (EXPENSE)', '127.0.0.1', '2026-12-07 10:35:59'),
  ('bb9a2593-2f0c-4030-b4ab-24603aa34fb1', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_USER', 'USER', 'phantuankiet@gmail.com', 'Cấp mới tài khoản vai trò USER và gửi email bàn giao', '127.0.0.1', '2026-12-07 10:47:39'),
  ('bc7fc236-ead6-45ad-9b2b-533408fb097a', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'DELETE_USER', 'USER', 'recoveredfffc2481@finpulse.local', 'Xóa tài khoản và thu dọn toàn bộ dữ liệu liên dịch vụ', '127.0.0.1', '2026-12-07 10:38:47'),
  ('c20772b5-2aa3-4daf-864f-73d17bc24579', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_USER', 'USER', 'lymyduyen.acc@gmail.com', 'Cấp mới tài khoản vai trò USER và gửi email bàn giao', '127.0.0.1', '2026-12-07 10:47:40'),
  ('c32fc398-f865-4e22-a9cc-4359f36055ab', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_USER', 'USER', 'vominhtuan.sg@gmail.com', 'Cấp mới tài khoản vai trò USER và gửi email bàn giao', '127.0.0.1', '2026-12-07 10:47:24'),
  ('c33de81d-71b2-48a1-af96-99dc46b88831', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_USER', 'USER', 'vungochan.hr@gmail.com', 'Cấp mới tài khoản vai trò USER và gửi email bàn giao', '127.0.0.1', '2026-12-07 10:47:44'),
  ('c4c1cc24-809c-4114-8b26-94bf375040e3', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_CATEGORY', 'CATEGORY', 'Mua sắm', 'Thêm danh mục mặc định (EXPENSE)', '127.0.0.1', '2026-12-07 10:35:56'),
  ('c6f6e708-ad5e-46df-b745-ffc61ea4ca21', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_USER', 'USER', 'caonhatminh.ba@gmail.com', 'Cấp mới tài khoản vai trò USER và gửi email bàn giao', '127.0.0.1', '2026-12-07 10:47:56'),
  ('c86e1955-10af-42e9-892d-5b3300254364', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'UPDATE_SETTINGS', 'SYSTEM', 'system_settings', 'Mở đăng ký mới; Ngưỡng cảnh báo mặc định 80%; Giờ nhắc mặc định 20:00; Tệp đính kèm tối đa 10MB', '127.0.0.1', '2026-12-07 10:35:42'),
  ('c8cdabd5-305d-4762-b00a-528a2aafd253', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'RESTORE_CATEGORY', 'CATEGORY', 'SysCat E2E', 'Khôi phục danh mục mặc định', '127.0.0.1', '2026-12-07 10:38:27'),
  ('cc96b9c0-80cf-4181-8f66-3d6c7fcf4b53', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_USER', 'USER', 'hobaochau.edu@gmail.com', 'Cấp mới tài khoản vai trò USER và gửi email bàn giao', '127.0.0.1', '2026-12-07 10:47:47'),
  ('d82a7889-d404-4f05-b0f8-c5753e413c76', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_USER', 'USER', 'phamngocanh.fin@gmail.com', 'Cấp mới tài khoản vai trò USER và gửi email bàn giao', '127.0.0.1', '2026-12-07 10:47:20'),
  ('da89d464-a267-4177-8c2f-4ae2affd3cba', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_CATEGORY', 'CATEGORY', 'Sinh hoạt', 'Thêm danh mục mặc định (EXPENSE)', '127.0.0.1', '2026-12-07 10:35:49'),
  ('dd17cbe7-127c-4c11-972d-b692aaf48306', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'LOCK_USER', 'USER', 'e2e9def357b@finpulse.local', 'Khóa tài khoản và thu hồi toàn bộ phiên', '127.0.0.1', '2026-12-07 10:38:52'),
  ('e39703dd-a17f-41e2-aae5-d879968fdbfd', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_CATEGORY', 'CATEGORY', 'Đi chợ', 'Thêm danh mục mặc định (EXPENSE)', '127.0.0.1', '2026-12-07 10:35:47'),
  ('e6075f50-090b-4fd0-be33-ad27d3613e78', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_USER', 'USER', 'luongthuyduong@gmail.com', 'Cấp mới tài khoản vai trò USER và gửi email bàn giao', '127.0.0.1', '2026-12-07 10:47:55'),
  ('ef6014d0-b8c5-491e-8760-0a1d4238c752', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CHANGE_EMAIL', 'USER', 'recoveredfffc2481@finpulse.local', 'Đổi email từ prove7f11364@finpulse.local sang recoveredfffc2481@finpulse.local và thu hồi toàn bộ phiên cũ', '127.0.0.1', '2026-12-07 10:38:45'),
  ('f2bb38d2-1377-4280-bba6-b8008451cfc1', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_CATEGORY', 'CATEGORY', 'Tiền lãi tiết kiệm', 'Thêm danh mục mặc định (INCOME)', '127.0.0.1', '2026-12-07 10:35:45'),
  ('f386d4fb-603b-4765-894b-d30ac6de277c', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_USER', 'USER', 'duongminhkhoi@gmail.com', 'Cấp mới tài khoản vai trò USER và gửi email bàn giao', '127.0.0.1', '2026-12-07 10:47:49'),
  ('f9572502-1e90-4c63-af6a-6090595409ff', '11111111-1111-1111-1111-111111111111', 'admin@gmail.com', 'CREATE_USER', 'USER', 'dophuongthao.mkt@gmail.com', 'Cấp mới tài khoản vai trò USER và gửi email bàn giao', '127.0.0.1', '2026-12-07 10:47:35');

-- ==================== category_db ====================
USE `category_db`;
DELETE FROM `categories`;
INSERT INTO `categories` (`category_id`, `user_id`, `name`, `type`, `icon`, `color`, `parent_id`, `is_archived`, `created_at`, `updated_at`) VALUES
  ('2a0b2d41-b365-4ff7-85f9-8dbfdb7e22cc', NULL, 'Di chuyển', 'EXPENSE', 'car', '#6366F1', NULL, 0, '2026-12-07 10:35:52', '2026-12-07 10:35:52'),
  ('2dcd9855-6cef-418d-94d2-1f60454180e0', NULL, 'Tiền lãi tiết kiệm', 'INCOME', 'trending-up', '#3B82F6', NULL, 0, '2026-12-07 10:35:44', '2026-12-07 10:51:37'),
  ('30670ca5-0853-427e-8469-642589b33744', NULL, 'Đổ xăng', 'EXPENSE', 'fuel', '#6366F1', '2a0b2d41-b365-4ff7-85f9-8dbfdb7e22cc', 0, '2026-12-07 10:35:53', '2026-12-07 10:51:34'),
  ('4321faf0-3524-4e5f-9ad4-342de2800854', NULL, 'Sinh hoạt', 'EXPENSE', 'home', '#3B82F6', NULL, 0, '2026-12-07 10:35:48', '2026-12-07 10:51:33'),
  ('6554c99f-1e0b-47bd-86b1-cce5dd723acc', NULL, 'Ăn ngoài', 'EXPENSE', 'coffee', '#F59E0B', 'd8943982-80b2-495d-86fa-e8f29d0c1f7f', 0, '2026-12-07 10:35:47', '2026-12-07 10:51:32'),
  ('70f93d9a-1fe8-4fe2-bfee-5a78bace0066', NULL, 'Mua sắm', 'EXPENSE', 'shopping-bag', '#EC4899', NULL, 0, '2026-12-07 10:35:55', '2026-12-07 10:51:35'),
  ('7769baca-93c5-47b0-8793-f9a6e5519029', NULL, 'Chi phí khác', 'EXPENSE', 'folder', '#64748B', NULL, 1, '2026-12-07 10:35:58', '2026-12-07 10:51:37'),
  ('84a32209-42a7-4efb-8be9-1a3d6abd0a23', NULL, 'Tiền lương', 'INCOME', 'wallet', '#10B981', NULL, 0, '2026-12-07 10:35:42', '2026-12-07 10:35:42'),
  ('92947e02-1966-4f4b-9fce-ae865700eba9', NULL, 'Đặt xe', 'EXPENSE', 'navigation', '#6366F1', '2a0b2d41-b365-4ff7-85f9-8dbfdb7e22cc', 0, '2026-12-07 10:35:54', '2026-12-07 10:51:34'),
  ('9d760286-876a-45bf-85fb-c107901897e7', NULL, 'Tiền nhà', 'EXPENSE', 'building', '#3B82F6', '4321faf0-3524-4e5f-9ad4-342de2800854', 0, '2026-12-07 10:35:50', '2026-12-07 10:51:33'),
  ('a9fa525e-d002-421a-b8de-47f7b37f8f19', NULL, 'Tiền thưởng', 'INCOME', 'briefcase', '#14B8A6', NULL, 0, '2026-12-07 10:35:43', '2026-12-07 10:51:36'),
  ('b565a1fb-c9f3-40f1-9ae6-5253eb227607', '0693f636-daca-4c4c-a558-f668118f2421', 'Học tập', 'EXPENSE', 'book', '#8B5CF6', NULL, 0, '2026-12-07 10:36:07', '2026-12-07 10:51:38'),
  ('cb4a544a-1764-4a2e-b17e-590804bf473b', NULL, 'Đi chợ', 'EXPENSE', 'shopping-cart', '#F59E0B', 'd8943982-80b2-495d-86fa-e8f29d0c1f7f', 0, '2026-12-07 10:35:46', '2026-12-07 10:51:32'),
  ('cf3f86ba-13a3-43d5-8154-19f66612b0bd', NULL, 'Đồ dùng cá nhân', 'EXPENSE', 'gift', '#EC4899', '70f93d9a-1fe8-4fe2-bfee-5a78bace0066', 0, '2026-12-07 10:35:56', '2026-12-07 10:51:35'),
  ('d8943982-80b2-495d-86fa-e8f29d0c1f7f', NULL, 'Ăn uống', 'EXPENSE', 'utensils', '#F59E0B', NULL, 0, '2026-12-07 10:35:45', '2026-12-07 10:35:45'),
  ('f6661d07-9b38-4456-8e79-580d7065556d', NULL, 'Hóa đơn điện nước', 'EXPENSE', 'zap', '#3B82F6', '4321faf0-3524-4e5f-9ad4-342de2800854', 0, '2026-12-07 10:35:51', '2026-12-07 10:51:34'),
  ('f7eb732e-f89f-4926-bc95-4f344bebc89e', NULL, 'Sức khỏe', 'EXPENSE', 'heart', '#EF4444', NULL, 0, '2026-12-07 10:35:57', '2026-12-07 10:51:36');

DELETE FROM `user_category_overrides`;
INSERT INTO `user_category_overrides` (`user_id`, `category_id`, `name`, `icon`, `color`, `is_archived`, `created_at`, `updated_at`) VALUES
  ('0693f636-daca-4c4c-a558-f668118f2421', '6554c99f-1e0b-47bd-86b1-cce5dd723acc', 'Ăn trưa công ty', NULL, '#D97706', 0, '2026-12-07 10:36:06', '2026-12-07 10:51:38');

-- ==================== finance_db ====================
USE `finance_db`;
DELETE FROM `wallets`;
INSERT INTO `wallets` (`wallet_id`, `user_id`, `name`, `wallet_type`, `balance`, `initial_balance`, `currency`, `icon`, `color`, `account_number`, `is_default`, `status`, `created_at`, `updated_at`) VALUES
  ('02545091-1207-48a5-b3e1-4edbe0249a8b', '0693f636-daca-4c4c-a558-f668118f2421', 'Ví tiền mặt', 'CASH', 1836633.00, 0.00, 'VND', 'Wallet', '#247A61', NULL, 0, 'ACTIVE', '2026-09-01 09:05:00', '2026-12-07 10:37:43'),
  ('0ade1985-415e-4e1f-83d9-319d09690ff1', '83cd0ed1-6276-4f58-8d19-c6d931f3c262', 'Ví tiền mặt', 'CASH', 0.00, 0.00, 'VND', 'Wallet', '#247A61', NULL, 1, 'ACTIVE', '2026-10-30 16:10:00', '2026-12-07 10:49:35'),
  ('0d03aaaf-1856-4652-8729-3538ae421d96', 'f455818b-e71b-454b-a47c-36faa60e0d9b', 'Ví tiền mặt', 'CASH', 0.00, 0.00, 'VND', 'Wallet', '#247A61', NULL, 1, 'ACTIVE', '2026-11-05 11:20:00', '2026-12-07 10:49:34'),
  ('206f01fa-9144-4207-895e-485a6aa437d5', 'd31b5a9e-f60e-48d1-940a-ae0c1568a1e5', 'Ví tiền mặt', 'CASH', 0.00, 0.00, 'VND', 'Wallet', '#247A61', NULL, 1, 'ACTIVE', '2026-10-17 10:50:00', '2026-12-07 10:49:36'),
  ('269b0ff8-3917-4c93-b99f-dc191054bce9', 'b2306a05-a70f-4641-85c9-972c6a9ce28e', 'Ví tiền mặt', 'CASH', 0.00, 0.00, 'VND', 'Wallet', '#247A61', NULL, 1, 'ACTIVE', '2026-10-21 19:00:00', '2026-12-07 10:49:35'),
  ('3dcc2da4-5c64-4bf1-8029-b23a38a1d13a', '530a6c7a-5f5b-42ab-a681-db1b2c36d9e6', 'Ví tiền mặt', 'CASH', 0.00, 0.00, 'VND', 'Wallet', '#247A61', NULL, 1, 'ACTIVE', '2026-11-14 17:30:00', '2026-12-07 10:49:33'),
  ('42ed5a5f-a067-4ffd-8585-765cb2edb074', '9fba14cf-948e-4642-a137-20cf8bf369d8', 'Ví tiền mặt', 'CASH', 13110000.00, 0.00, 'VND', 'Wallet', '#247A61', NULL, 1, 'ACTIVE', '2026-11-26 11:10:00', '2026-12-07 10:49:24'),
  ('5000c88c-35cf-42c7-8816-04262685bab2', '0693f636-daca-4c4c-a558-f668118f2421', 'Ví MoMo', 'E_WALLET', 3699950.00, 1500000.00, 'VND', 'Smartphone', '#EC4899', '0908451239', 0, 'ACTIVE', '2026-09-01 09:05:00', '2026-12-07 10:37:43'),
  ('50d69dd9-d29d-4f97-8365-1c8a3aa3b778', 'e1d1d088-7ddb-4b88-be3b-41a1a6087592', 'Ví tiền mặt', 'CASH', 8490000.00, 0.00, 'VND', 'Wallet', '#247A61', NULL, 1, 'ACTIVE', '2026-12-01 09:30:00', '2026-12-07 10:49:21'),
  ('5574e511-31b6-425b-bd8f-e7b0e265ed8b', 'e24b2088-c845-43d6-8227-564a4ef26120', 'Ví tiền mặt', 'CASH', 0.00, 0.00, 'VND', 'Wallet', '#247A61', NULL, 1, 'ACTIVE', '2026-11-28 16:45:00', '2026-12-07 10:49:22'),
  ('725bfa4f-1b0f-45d0-8aac-80e78f63ee3a', '3212c4a4-fe8d-4583-8883-a62a821fe6ac', 'Ví tiền mặt', 'CASH', 0.00, 0.00, 'VND', 'Wallet', '#247A61', NULL, 1, 'ACTIVE', '2026-11-11 09:25:00', '2026-12-07 10:49:34'),
  ('8a3b7bb6-e168-4683-8f06-347960eed735', '0a45a74c-2f2a-4d7e-b860-742c6f93aaa2', 'Ví tiền mặt', 'CASH', 13090000.00, 0.00, 'VND', 'Wallet', '#247A61', NULL, 1, 'ACTIVE', '2026-12-05 10:15:00', '2026-12-07 10:49:17'),
  ('8cd5f627-2996-40ae-a2e2-dee3251afa61', '87a26f61-7c99-4afe-8635-dbe324b054b1', 'Ví tiền mặt', 'CASH', 0.00, 0.00, 'VND', 'Wallet', '#247A61', NULL, 1, 'ACTIVE', '2026-11-08 14:55:00', '2026-12-07 10:49:34'),
  ('904de4ad-233b-4c08-b112-2a5e2a9a5e0c', '1f233286-33d3-4cc6-b3c2-619259254fb6', 'Ví tiền mặt', 'CASH', 0.00, 0.00, 'VND', 'Wallet', '#247A61', NULL, 1, 'ACTIVE', '2026-10-02 14:05:00', '2026-12-07 10:49:37'),
  ('99b8c85e-4926-4eb8-b86b-e00f88ba73b2', 'f80b3dca-e83c-42e5-a88c-00b8641d0d67', 'Ví tiền mặt', 'CASH', 0.00, 0.00, 'VND', 'Wallet', '#247A61', NULL, 1, 'ACTIVE', '2026-10-12 15:35:00', '2026-12-07 10:49:36'),
  ('a29643c5-9e27-49c3-bb8c-60b0bf6600ee', 'f3d69c97-a08c-4180-bcd0-13310a775f0a', 'Ví tiền mặt', 'CASH', 0.00, 0.00, 'VND', 'Wallet', '#247A61', NULL, 1, 'ACTIVE', '2026-10-26 08:40:00', '2026-12-07 10:49:35'),
  ('a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', '0693f636-daca-4c4c-a558-f668118f2421', 'Vietcombank Lương', 'BANK', 50594759.00, 12500000.00, 'VND', 'Building2', '#247A61', '0071001284920', 1, 'ACTIVE', '2026-09-01 09:05:00', '2026-12-07 10:37:43'),
  ('b5a538e1-301a-4df0-ba82-9243f7e401ad', 'af6bb2cd-77d9-479a-9dde-24bed2fb8fd6', 'Ví tiền mặt', 'CASH', 11360000.00, 0.00, 'VND', 'Wallet', '#247A61', NULL, 1, 'ACTIVE', '2026-11-19 13:40:00', '2026-12-07 10:49:31'),
  ('c02054ab-7c48-4254-b8f2-54a63b6e3fa4', '9f55f596-e094-49bb-89c6-542a383b55bb', 'Ví tiền mặt', 'CASH', 13490000.00, 0.00, 'VND', 'Wallet', '#247A61', NULL, 1, 'ACTIVE', '2026-11-16 10:05:00', '2026-12-07 10:49:32'),
  ('c85642b5-af6b-42a7-92fd-a4c21265700d', 'ea2d0fc3-bb37-4e56-adee-b8606ac9ca8a', 'Ví tiền mặt', 'CASH', 0.00, 0.00, 'VND', 'Wallet', '#247A61', NULL, 1, 'ACTIVE', '2026-10-07 09:15:00', '2026-12-07 10:49:37'),
  ('cfe38210-77d1-45da-8b02-11a43d2e33c1', '0693f636-daca-4c4c-a558-f668118f2421', 'Sổ tiết kiệm dự phòng', 'SAVINGS', 46008000.00, 30000000.00, 'VND', 'PiggyBank', '#3B82F6', NULL, 0, 'ACTIVE', '2026-09-01 09:05:00', '2026-12-07 10:37:43'),
  ('d830bd04-59ae-4e66-9223-299e726d881f', 'fc628087-b9ba-4fe7-9477-7eaa0e92b0ae', 'Ví tiền mặt', 'CASH', 0.00, 0.00, 'VND', 'Wallet', '#247A61', NULL, 1, 'ACTIVE', '2026-09-15 16:20:00', '2026-12-07 10:49:38'),
  ('d93ed17b-c01e-44b3-9677-6d8230f0f97e', 'a5afe588-2036-464c-a1ee-109162159ba1', 'Ví tiền mặt', 'CASH', 0.00, 0.00, 'VND', 'Wallet', '#247A61', NULL, 1, 'ACTIVE', '2026-09-24 11:30:00', '2026-12-07 10:49:37'),
  ('ebcc06e2-a85d-495d-b936-1f693d9819ec', '9b714cd1-262a-47b8-b089-16bd1245943b', 'Ví tiền mặt', 'CASH', 13220000.00, 0.00, 'VND', 'Wallet', '#247A61', NULL, 1, 'ACTIVE', '2026-11-24 08:50:00', '2026-12-07 10:49:26'),
  ('f0b70649-fe67-4fb9-ac8a-79e11323e4dc', 'c0a05723-aa3d-4459-801e-31b02af7fe98', 'Ví tiền mặt', 'CASH', 18420000.00, 0.00, 'VND', 'Wallet', '#247A61', NULL, 1, 'ACTIVE', '2026-11-21 15:15:00', '2026-12-07 10:49:28'),
  ('f1659ad8-d962-4ee3-9926-cde7012dba78', '47dda9be-3807-4363-8714-ab5d805a12bf', 'Ví tiền mặt', 'CASH', 14220000.00, 0.00, 'VND', 'Wallet', '#247A61', NULL, 1, 'ACTIVE', '2026-12-03 14:20:00', '2026-12-07 10:49:19');

DELETE FROM `transactions`;
INSERT INTO `transactions` (`transaction_id`, `user_id`, `category_id`, `wallet_id`, `to_wallet_id`, `attachment_id`, `amount`, `type`, `transaction_date`, `note`, `recurring_id`, `status`, `created_at`, `updated_at`) VALUES
  ('01d6e5d6-a91c-4e15-8ea4-90b1f9fadf2b', '0693f636-daca-4c4c-a558-f668118f2421', '9d760286-876a-45bf-85fb-c107901897e7', 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', NULL, NULL, 5500000.00, 'EXPENSE', '2026-11-05 14:10:00', 'Tiền thuê căn hộ Quận 7 tháng 11/2026', NULL, 'COMPLETED', '2026-11-05 14:10:00', '2026-12-07 10:37:43'),
  ('01ec0995-cfde-4ea4-82ff-e6e6658db04c', '0693f636-daca-4c4c-a558-f668118f2421', 'f6661d07-9b38-4456-8e79-580d7065556d', '5000c88c-35cf-42c7-8816-04262685bab2', NULL, NULL, 695000.00, 'EXPENSE', '2026-11-14 19:15:00', 'Thanh toán điện nước sinh hoạt tháng 11', NULL, 'COMPLETED', '2026-11-14 19:15:00', '2026-12-07 10:37:43'),
  ('03bd6701-fd4b-4c1e-93c8-ce56a9cf8af7', '0a45a74c-2f2a-4d7e-b860-742c6f93aaa2', 'cb4a544a-1764-4a2e-b17e-590804bf473b', '8a3b7bb6-e168-4683-8f06-347960eed735', NULL, NULL, 280000.00, 'EXPENSE', '2026-12-05 17:45:00', 'Mua thực phẩm tươi sống cuối tuần', NULL, 'COMPLETED', '2026-12-05 17:45:00', '2026-12-07 10:49:17'),
  ('04082cfe-3383-4b53-84f8-17918a7795cf', '9b714cd1-262a-47b8-b089-16bd1245943b', 'cb4a544a-1764-4a2e-b17e-590804bf473b', 'ebcc06e2-a85d-495d-b936-1f693d9819ec', NULL, NULL, 450000.00, 'EXPENSE', '2026-12-03 18:15:00', 'Đi siêu thị thực phẩm trong tuần', NULL, 'COMPLETED', '2026-12-03 18:15:00', '2026-12-07 10:49:25'),
  ('079257a5-149a-4c3f-aee4-5ffe755c872d', '0693f636-daca-4c4c-a558-f668118f2421', 'cb4a544a-1764-4a2e-b17e-590804bf473b', '02545091-1207-48a5-b3e1-4edbe0249a8b', NULL, 'e49274e7-69d5-41d7-8cc3-7d68879c2675', 32607.00, 'EXPENSE', '2026-12-05 16:10:00', 'Mua thùng nước chanh muối Đảnh Thạnh', NULL, 'COMPLETED', '2026-12-05 16:10:00', '2026-12-07 10:51:42'),
  ('0b3ee6da-576f-4073-a55b-e011e4e90022', '0693f636-daca-4c4c-a558-f668118f2421', 'cf3f86ba-13a3-43d5-8154-19f66612b0bd', 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', NULL, NULL, 850000.00, 'EXPENSE', '2026-10-20 19:30:00', 'Quà tặng ngày Phụ nữ Việt Nam 20/10', NULL, 'COMPLETED', '2026-10-20 19:30:00', '2026-12-07 10:37:43'),
  ('113eff1f-a640-4063-814b-64ce8a9eb38c', 'e1d1d088-7ddb-4b88-be3b-41a1a6087592', 'cb4a544a-1764-4a2e-b17e-590804bf473b', '50d69dd9-d29d-4f97-8365-1c8a3aa3b778', NULL, NULL, 580000.00, 'EXPENSE', '2026-12-03 18:15:00', 'Đi siêu thị thực phẩm trong tuần', NULL, 'COMPLETED', '2026-12-03 18:15:00', '2026-12-07 10:49:20'),
  ('16f9612d-3b05-4be4-9fc2-968de114207e', '0693f636-daca-4c4c-a558-f668118f2421', 'cb4a544a-1764-4a2e-b17e-590804bf473b', 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', NULL, '51607112-c61d-4c8b-a409-7c7d00478ba1', 409601.00, 'EXPENSE', '2026-12-01 17:25:00', 'Mua bánh flan Ánh Hồng', NULL, 'COMPLETED', '2026-12-01 17:25:00', '2026-12-07 10:51:41'),
  ('1721b196-d867-4456-8bde-84428b2fe52c', 'c0a05723-aa3d-4459-801e-31b02af7fe98', 'f6661d07-9b38-4456-8e79-580d7065556d', 'f0b70649-fe67-4fb9-ac8a-79e11323e4dc', NULL, NULL, 550000.00, 'EXPENSE', '2026-12-04 19:20:00', 'Đóng tiền điện nước tháng 12', NULL, 'COMPLETED', '2026-12-04 19:20:00', '2026-12-07 10:51:43'),
  ('1afda029-1ea2-40eb-b4de-a3a6771e5f2d', '0a45a74c-2f2a-4d7e-b860-742c6f93aaa2', 'cb4a544a-1764-4a2e-b17e-590804bf473b', '8a3b7bb6-e168-4683-8f06-347960eed735', NULL, NULL, 450000.00, 'EXPENSE', '2026-12-03 18:15:00', 'Đi siêu thị thực phẩm trong tuần', NULL, 'COMPLETED', '2026-12-03 18:15:00', '2026-12-07 10:49:16'),
  ('22355922-4dad-4fb1-839e-f7926a0f762e', '0693f636-daca-4c4c-a558-f668118f2421', 'f6661d07-9b38-4456-8e79-580d7065556d', '5000c88c-35cf-42c7-8816-04262685bab2', NULL, NULL, 350000.00, 'EXPENSE', '2026-10-10 09:20:00', 'Cước Internet cáp quang Viettel tháng 10', NULL, 'COMPLETED', '2026-10-10 09:20:00', '2026-12-07 10:37:43'),
  ('26f8b26c-50ff-4396-8ee8-16f4b14aada5', '0693f636-daca-4c4c-a558-f668118f2421', '92947e02-1966-4f4b-9fce-ae865700eba9', '5000c88c-35cf-42c7-8816-04262685bab2', NULL, NULL, 92000.00, 'EXPENSE', '2026-09-24 08:20:00', 'GrabBike đi gặp đối tác Quận 1', NULL, 'COMPLETED', '2026-09-24 08:20:00', '2026-12-07 10:37:43'),
  ('27027665-0099-4062-8134-5e3770d9b94d', '9f55f596-e094-49bb-89c6-542a383b55bb', 'f6661d07-9b38-4456-8e79-580d7065556d', 'c02054ab-7c48-4254-b8f2-54a63b6e3fa4', NULL, NULL, 680000.00, 'EXPENSE', '2026-12-04 19:20:00', 'Đóng tiền điện nước tháng 12', NULL, 'COMPLETED', '2026-12-04 19:20:00', '2026-12-07 10:51:43'),
  ('2856efba-d7e9-4ed9-93c7-e376a12b0df8', 'af6bb2cd-77d9-479a-9dde-24bed2fb8fd6', 'cb4a544a-1764-4a2e-b17e-590804bf473b', 'b5a538e1-301a-4df0-ba82-9243f7e401ad', NULL, NULL, 580000.00, 'EXPENSE', '2026-12-03 18:15:00', 'Đi siêu thị thực phẩm trong tuần', NULL, 'COMPLETED', '2026-12-03 18:15:00', '2026-12-07 10:49:30'),
  ('286f24fb-7da9-4245-b9ae-fda3851a9a57', '0693f636-daca-4c4c-a558-f668118f2421', 'cf3f86ba-13a3-43d5-8154-19f66612b0bd', 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', NULL, NULL, 1250000.00, 'EXPENSE', '2026-11-11 21:00:00', 'Mua giày chạy bộ đợt sale 11/11', NULL, 'COMPLETED', '2026-11-11 21:00:00', '2026-12-07 10:37:43'),
  ('31419330-cf27-44a7-b098-6e42eb99f797', '0693f636-daca-4c4c-a558-f668118f2421', NULL, 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', 'cfe38210-77d1-45da-8b02-11a43d2e33c1', NULL, 4500000.00, 'TRANSFER', '2026-09-28 20:00:00', 'Trích tiền lương gửi Sổ tiết kiệm dự phòng tháng 09', NULL, 'COMPLETED', '2026-09-28 20:00:00', '2026-12-07 10:37:43'),
  ('3623de93-469d-4210-b306-a44a23c3a55f', '0693f636-daca-4c4c-a558-f668118f2421', '30670ca5-0853-427e-8469-642589b33744', '02545091-1207-48a5-b3e1-4edbe0249a8b', NULL, NULL, 115000.00, 'EXPENSE', '2026-11-22 09:15:00', 'Đổ xăng và thay nhớt xe', NULL, 'COMPLETED', '2026-11-22 09:15:00', '2026-12-07 10:51:40'),
  ('3aedcdb5-a2d4-4283-b992-edbeba994035', '47dda9be-3807-4363-8714-ab5d805a12bf', 'cb4a544a-1764-4a2e-b17e-590804bf473b', 'f1659ad8-d962-4ee3-9926-cde7012dba78', NULL, NULL, 280000.00, 'EXPENSE', '2026-12-05 17:45:00', 'Mua thực phẩm tươi sống cuối tuần', NULL, 'COMPLETED', '2026-12-05 17:45:00', '2026-12-07 10:49:19'),
  ('3d0c9418-e77c-447e-962e-678dc0d5877f', '0693f636-daca-4c4c-a558-f668118f2421', 'cb4a544a-1764-4a2e-b17e-590804bf473b', 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', NULL, NULL, 475000.00, 'EXPENSE', '2026-09-07 18:30:00', 'Mua thực phẩm tuần tại Minimart AnAn', NULL, 'COMPLETED', '2026-09-07 18:30:00', '2026-12-07 10:37:43'),
  ('3dce82f3-93d7-4667-a39d-52079b80536c', '9b714cd1-262a-47b8-b089-16bd1245943b', '9d760286-876a-45bf-85fb-c107901897e7', 'ebcc06e2-a85d-495d-b936-1f693d9819ec', NULL, NULL, 3500000.00, 'EXPENSE', '2026-12-02 10:30:00', 'Thanh toán tiền thuê nhà tháng 12', NULL, 'COMPLETED', '2026-12-02 10:30:00', '2026-12-07 10:49:25'),
  ('3ebdd3bf-0701-4b6a-a513-7c2664ea89a2', '0693f636-daca-4c4c-a558-f668118f2421', 'cf3f86ba-13a3-43d5-8154-19f66612b0bd', 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', NULL, NULL, 690000.00, 'EXPENSE', '2026-09-21 15:00:00', 'Mua áo sơ mi công sở Uniqlo', NULL, 'COMPLETED', '2026-09-21 15:00:00', '2026-12-07 10:37:43'),
  ('3edc1da3-d1a8-4352-89bf-f86a8a9b9f09', '9f55f596-e094-49bb-89c6-542a383b55bb', '84a32209-42a7-4efb-8be9-1a3d6abd0a23', 'c02054ab-7c48-4254-b8f2-54a63b6e3fa4', NULL, NULL, 20000000.00, 'INCOME', '2026-12-01 09:00:00', 'Lương chuyển khoản đầu tháng 12', NULL, 'COMPLETED', '2026-12-01 09:00:00', '2026-12-07 10:49:31'),
  ('407b767a-03b8-42fd-a2b3-f32d00dc72ce', 'c0a05723-aa3d-4459-801e-31b02af7fe98', '84a32209-42a7-4efb-8be9-1a3d6abd0a23', 'f0b70649-fe67-4fb9-ac8a-79e11323e4dc', NULL, NULL, 25000000.00, 'INCOME', '2026-12-01 09:00:00', 'Lương chuyển khoản đầu tháng 12', NULL, 'COMPLETED', '2026-12-01 09:00:00', '2026-12-07 10:49:27'),
  ('41d8b45d-31ea-4f7f-b29a-42df74b9b7d4', '0693f636-daca-4c4c-a558-f668118f2421', '9d760286-876a-45bf-85fb-c107901897e7', 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', NULL, NULL, 5500000.00, 'EXPENSE', '2026-10-05 13:30:00', 'Tiền thuê căn hộ Quận 7 tháng 10/2026', NULL, 'COMPLETED', '2026-10-05 13:30:00', '2026-12-07 10:37:43'),
  ('430dbb04-e8c8-4412-b5f1-a690b4eb1a99', '9f55f596-e094-49bb-89c6-542a383b55bb', 'cb4a544a-1764-4a2e-b17e-590804bf473b', 'c02054ab-7c48-4254-b8f2-54a63b6e3fa4', NULL, NULL, 320000.00, 'EXPENSE', '2026-12-03 18:15:00', 'Đi siêu thị thực phẩm trong tuần', NULL, 'COMPLETED', '2026-12-03 18:15:00', '2026-12-07 10:49:32'),
  ('4329bd04-0bf0-4735-bc10-8b1c1cbc0e28', '0a45a74c-2f2a-4d7e-b860-742c6f93aaa2', 'f6661d07-9b38-4456-8e79-580d7065556d', '8a3b7bb6-e168-4683-8f06-347960eed735', NULL, NULL, 680000.00, 'EXPENSE', '2026-12-04 19:20:00', 'Đóng tiền điện nước tháng 12', NULL, 'COMPLETED', '2026-12-04 19:20:00', '2026-12-07 10:51:43'),
  ('45c207fc-b433-484b-9755-e3c2bceb3a83', '0693f636-daca-4c4c-a558-f668118f2421', 'cb4a544a-1764-4a2e-b17e-590804bf473b', 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', NULL, NULL, 165000.00, 'EXPENSE', '2026-12-05 18:30:00', 'Mua trái cây sữa tươi Co.opMart', NULL, 'COMPLETED', '2026-12-05 18:30:00', '2026-12-07 10:51:42'),
  ('48e9690b-e5a6-4b23-8dd6-5d648eb80199', '0693f636-daca-4c4c-a558-f668118f2421', 'cb4a544a-1764-4a2e-b17e-590804bf473b', '02545091-1207-48a5-b3e1-4edbe0249a8b', NULL, NULL, 308000.00, 'EXPENSE', '2026-11-26 18:45:00', 'Đi chợ thực phẩm Co.opMart Hậu Giang Q.6', NULL, 'COMPLETED', '2026-11-26 18:45:00', '2026-12-07 10:37:43'),
  ('49fa00a9-cfab-4c67-8808-18e146e49500', '0693f636-daca-4c4c-a558-f668118f2421', 'f7eb732e-f89f-4926-bc95-4f344bebc89e', 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', NULL, NULL, 450000.00, 'EXPENSE', '2026-11-24 19:40:00', 'Lấy cao răng nha khoa', NULL, 'COMPLETED', '2026-11-24 19:40:00', '2026-12-07 10:51:40'),
  ('4ad1c540-a324-4013-81ed-3511aa42d4c7', '0693f636-daca-4c4c-a558-f668118f2421', NULL, 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', '02545091-1207-48a5-b3e1-4edbe0249a8b', NULL, 2000000.00, 'TRANSFER', '2026-09-05 10:00:00', 'Rút tiền mặt ATM chi tiêu sinh hoạt tháng 09', NULL, 'COMPLETED', '2026-09-05 10:00:00', '2026-12-07 10:37:43'),
  ('4df05707-0c1d-4ea1-a92f-583679ea4a33', '0693f636-daca-4c4c-a558-f668118f2421', '92947e02-1966-4f4b-9fce-ae865700eba9', '5000c88c-35cf-42c7-8816-04262685bab2', NULL, NULL, 145000.00, 'EXPENSE', '2026-12-04 09:10:00', 'GrabBike khứ hồi họp khách hàng Quận 1', NULL, 'COMPLETED', '2026-12-04 09:10:00', '2026-12-07 10:37:43'),
  ('4f063c04-fb83-4849-94e5-b107f81c1642', '0693f636-daca-4c4c-a558-f668118f2421', NULL, 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', '5000c88c-35cf-42c7-8816-04262685bab2', NULL, 2500000.00, 'TRANSFER', '2026-09-05 10:15:00', 'Nạp tiền vào ví MoMo', NULL, 'COMPLETED', '2026-09-05 10:15:00', '2026-12-07 10:51:38'),
  ('50d4154b-592d-444e-8652-87867e76fd51', '0693f636-daca-4c4c-a558-f668118f2421', '6554c99f-1e0b-47bd-86b1-cce5dd723acc', '5000c88c-35cf-42c7-8816-04262685bab2', NULL, NULL, 115000.00, 'EXPENSE', '2026-12-04 12:35:00', 'Cơm trưa với cà phê Highlands', NULL, 'COMPLETED', '2026-12-04 12:35:00', '2026-12-07 10:51:42'),
  ('5744b1fc-4859-44b6-958b-47ac0f28a6f3', '0693f636-daca-4c4c-a558-f668118f2421', 'f6661d07-9b38-4456-8e79-580d7065556d', '5000c88c-35cf-42c7-8816-04262685bab2', NULL, NULL, 760000.00, 'EXPENSE', '2026-10-14 19:00:00', 'Đóng tiền điện nước tháng 10', NULL, 'COMPLETED', '2026-10-14 19:00:00', '2026-12-07 10:51:39'),
  ('57d3e1f9-3719-422c-b3b1-5c2ab04369d7', '47dda9be-3807-4363-8714-ab5d805a12bf', '84a32209-42a7-4efb-8be9-1a3d6abd0a23', 'f1659ad8-d962-4ee3-9926-cde7012dba78', NULL, NULL, 20000000.00, 'INCOME', '2026-12-01 09:00:00', 'Lương chuyển khoản đầu tháng 12', NULL, 'COMPLETED', '2026-12-01 09:00:00', '2026-12-07 10:49:18'),
  ('5d63c8c3-d139-4fed-8e3e-1bc8ebf3876c', '0693f636-daca-4c4c-a558-f668118f2421', NULL, 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', '5000c88c-35cf-42c7-8816-04262685bab2', NULL, 2500000.00, 'TRANSFER', '2026-11-06 08:50:00', 'Nạp Ví MoMo thanh toán dịch vụ tháng 11', NULL, 'COMPLETED', '2026-11-06 08:50:00', '2026-12-07 10:37:43'),
  ('5d649b65-934b-44c1-a414-49e08658b81a', '0693f636-daca-4c4c-a558-f668118f2421', '30670ca5-0853-427e-8469-642589b33744', '02545091-1207-48a5-b3e1-4edbe0249a8b', NULL, NULL, 110000.00, 'EXPENSE', '2026-09-12 17:45:00', 'Đổ xăng xe máy Petrolimex', NULL, 'COMPLETED', '2026-09-12 17:45:00', '2026-12-07 10:37:43'),
  ('658b0552-3fe7-4014-abfd-9e3a2f2b05b8', '0693f636-daca-4c4c-a558-f668118f2421', '30670ca5-0853-427e-8469-642589b33744', '02545091-1207-48a5-b3e1-4edbe0249a8b', NULL, 'b45fa874-a195-47a1-834d-17ba55a2224b', 274960.00, 'EXPENSE', '2026-12-02 08:30:00', 'Đổ xăng COMECO Bình Tân', NULL, 'COMPLETED', '2026-12-02 08:30:00', '2026-12-07 10:51:41'),
  ('65a0c394-a77c-4a96-af06-8f6e36a27836', '9b714cd1-262a-47b8-b089-16bd1245943b', 'f6661d07-9b38-4456-8e79-580d7065556d', 'ebcc06e2-a85d-495d-b936-1f693d9819ec', NULL, NULL, 550000.00, 'EXPENSE', '2026-12-04 19:20:00', 'Đóng tiền điện nước tháng 12', NULL, 'COMPLETED', '2026-12-04 19:20:00', '2026-12-07 10:51:43'),
  ('6bd27290-2a51-4222-8ab1-cd324ed6eb3b', '0693f636-daca-4c4c-a558-f668118f2421', 'f6661d07-9b38-4456-8e79-580d7065556d', '5000c88c-35cf-42c7-8816-04262685bab2', NULL, NULL, 350000.00, 'EXPENSE', '2026-12-06 09:15:00', 'Cước Internet cáp quang Viettel tháng 12', NULL, 'COMPLETED', '2026-12-06 09:15:00', '2026-12-07 10:37:43'),
  ('6ecc06cb-5db9-4956-b47a-6e2a7357381e', '0693f636-daca-4c4c-a558-f668118f2421', '84a32209-42a7-4efb-8be9-1a3d6abd0a23', 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', NULL, NULL, 22000000.00, 'INCOME', '2026-12-05 09:00:00', 'Lương tháng 12/2026', NULL, 'COMPLETED', '2026-12-05 09:00:00', '2026-12-07 10:37:43'),
  ('72abf164-1967-4420-8f74-94cc65eedf9b', '0693f636-daca-4c4c-a558-f668118f2421', '92947e02-1966-4f4b-9fce-ae865700eba9', '5000c88c-35cf-42c7-8816-04262685bab2', NULL, NULL, 128000.00, 'EXPENSE', '2026-11-28 15:20:00', 'GrabCar di chuyển sân bay Tân Sơn Nhất', NULL, 'COMPLETED', '2026-11-28 15:20:00', '2026-12-07 10:37:43'),
  ('72ec03dd-5a89-4af7-9239-5ce134fc1961', '9fba14cf-948e-4642-a137-20cf8bf369d8', 'cb4a544a-1764-4a2e-b17e-590804bf473b', '42ed5a5f-a067-4ffd-8585-765cb2edb074', NULL, NULL, 390000.00, 'EXPENSE', '2026-12-05 17:45:00', 'Mua thực phẩm tươi sống cuối tuần', NULL, 'COMPLETED', '2026-12-05 17:45:00', '2026-12-07 10:49:23'),
  ('7377b28d-4b99-4edb-b00a-4aa7e74bda4d', 'c0a05723-aa3d-4459-801e-31b02af7fe98', 'cb4a544a-1764-4a2e-b17e-590804bf473b', 'f0b70649-fe67-4fb9-ac8a-79e11323e4dc', NULL, NULL, 640000.00, 'EXPENSE', '2026-12-03 18:15:00', 'Đi siêu thị thực phẩm trong tuần', NULL, 'COMPLETED', '2026-12-03 18:15:00', '2026-12-07 10:49:28'),
  ('73abc190-9cc0-4102-8318-9764660a5be8', '0693f636-daca-4c4c-a558-f668118f2421', '6554c99f-1e0b-47bd-86b1-cce5dd723acc', '5000c88c-35cf-42c7-8816-04262685bab2', NULL, NULL, 265000.00, 'EXPENSE', '2026-11-17 12:30:00', 'Ăn trưa cùng team', NULL, 'COMPLETED', '2026-11-17 12:30:00', '2026-12-07 10:51:40'),
  ('746984ec-9212-4121-a783-562799b21c5e', '0693f636-daca-4c4c-a558-f668118f2421', NULL, 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', '02545091-1207-48a5-b3e1-4edbe0249a8b', NULL, 1500000.00, 'TRANSFER', '2026-11-06 08:45:00', 'Rút tiền mặt ATM dự phòng tháng 11', NULL, 'COMPLETED', '2026-11-06 08:45:00', '2026-12-07 10:37:43'),
  ('77dde2ef-0010-4ce5-991f-3d21282bd4af', '0693f636-daca-4c4c-a558-f668118f2421', '2dcd9855-6cef-418d-94d2-1f60454180e0', 'cfe38210-77d1-45da-8b02-11a43d2e33c1', NULL, NULL, 168000.00, 'INCOME', '2026-10-31 11:00:00', 'Tiền lãi định kỳ sổ tiết kiệm tháng 10', NULL, 'COMPLETED', '2026-10-31 11:00:00', '2026-12-07 10:37:43'),
  ('796d82f2-f2ff-4f24-a9f1-49e902532d5b', '9b714cd1-262a-47b8-b089-16bd1245943b', '84a32209-42a7-4efb-8be9-1a3d6abd0a23', 'ebcc06e2-a85d-495d-b936-1f693d9819ec', NULL, NULL, 18000000.00, 'INCOME', '2026-12-01 09:00:00', 'Lương chuyển khoản đầu tháng 12', NULL, 'COMPLETED', '2026-12-01 09:00:00', '2026-12-07 10:49:24'),
  ('7fa571cc-443b-4a80-a37b-3eb2e4496983', 'af6bb2cd-77d9-479a-9dde-24bed2fb8fd6', '9d760286-876a-45bf-85fb-c107901897e7', 'b5a538e1-301a-4df0-ba82-9243f7e401ad', NULL, NULL, 5000000.00, 'EXPENSE', '2026-12-02 10:30:00', 'Thanh toán tiền thuê nhà tháng 12', NULL, 'COMPLETED', '2026-12-02 10:30:00', '2026-12-07 10:49:30'),
  ('88b877ea-8b55-4e89-9c93-f69254eb847a', '0693f636-daca-4c4c-a558-f668118f2421', 'cb4a544a-1764-4a2e-b17e-590804bf473b', '02545091-1207-48a5-b3e1-4edbe0249a8b', NULL, NULL, 322800.00, 'EXPENSE', '2026-09-26 19:05:00', 'Mua đồ nấu ăn ở WinMart+', NULL, 'COMPLETED', '2026-09-26 19:05:00', '2026-12-07 10:51:39'),
  ('8afd0367-d2e2-4bcf-b2e6-9057b75b87ae', '9fba14cf-948e-4642-a137-20cf8bf369d8', 'cb4a544a-1764-4a2e-b17e-590804bf473b', '42ed5a5f-a067-4ffd-8585-765cb2edb074', NULL, NULL, 450000.00, 'EXPENSE', '2026-12-03 18:15:00', 'Đi siêu thị thực phẩm trong tuần', NULL, 'COMPLETED', '2026-12-03 18:15:00', '2026-12-07 10:49:23'),
  ('8c0d3783-969d-4baa-8b41-3e8d47570715', '0693f636-daca-4c4c-a558-f668118f2421', '6554c99f-1e0b-47bd-86b1-cce5dd723acc', '5000c88c-35cf-42c7-8816-04262685bab2', NULL, NULL, 320000.00, 'EXPENSE', '2026-09-19 20:10:00', 'Ăn tối cuối tuần cùng đồng nghiệp', NULL, 'COMPLETED', '2026-09-19 20:10:00', '2026-12-07 10:37:43'),
  ('8d145ed5-28ac-45f4-9f34-1860e7940896', 'af6bb2cd-77d9-479a-9dde-24bed2fb8fd6', 'f6661d07-9b38-4456-8e79-580d7065556d', 'b5a538e1-301a-4df0-ba82-9243f7e401ad', NULL, NULL, 550000.00, 'EXPENSE', '2026-12-04 19:20:00', 'Đóng tiền điện nước tháng 12', NULL, 'COMPLETED', '2026-12-04 19:20:00', '2026-12-07 10:51:43'),
  ('8f98c289-f35b-41f8-a192-ae5be8061133', '0693f636-daca-4c4c-a558-f668118f2421', '84a32209-42a7-4efb-8be9-1a3d6abd0a23', 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', NULL, NULL, 22000000.00, 'INCOME', '2026-11-05 09:05:00', 'Lương tháng 11/2026', NULL, 'COMPLETED', '2026-11-05 09:05:00', '2026-12-07 10:37:43'),
  ('904a73a7-e056-4bb8-99ce-241d66cb72ca', 'c0a05723-aa3d-4459-801e-31b02af7fe98', 'cb4a544a-1764-4a2e-b17e-590804bf473b', 'f0b70649-fe67-4fb9-ac8a-79e11323e4dc', NULL, NULL, 390000.00, 'EXPENSE', '2026-12-05 17:45:00', 'Mua thực phẩm tươi sống cuối tuần', NULL, 'COMPLETED', '2026-12-05 17:45:00', '2026-12-07 10:49:28'),
  ('9262d9f1-d2fc-4072-8534-d4b9eb71dfc1', '9f55f596-e094-49bb-89c6-542a383b55bb', 'cb4a544a-1764-4a2e-b17e-590804bf473b', 'c02054ab-7c48-4254-b8f2-54a63b6e3fa4', NULL, NULL, 510000.00, 'EXPENSE', '2026-12-05 17:45:00', 'Mua thực phẩm tươi sống cuối tuần', NULL, 'COMPLETED', '2026-12-05 17:45:00', '2026-12-07 10:49:32'),
  ('947732cc-3ad7-47d9-b01f-67831707c290', '0693f636-daca-4c4c-a558-f668118f2421', '84a32209-42a7-4efb-8be9-1a3d6abd0a23', 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', NULL, NULL, 22000000.00, 'INCOME', '2026-09-05 09:15:00', 'Lương tháng 09/2026', NULL, 'COMPLETED', '2026-09-05 09:15:00', '2026-12-07 10:37:43'),
  ('949f138c-3a63-4a35-ba9f-2db1d7e66a8e', '47dda9be-3807-4363-8714-ab5d805a12bf', 'f6661d07-9b38-4456-8e79-580d7065556d', 'f1659ad8-d962-4ee3-9926-cde7012dba78', NULL, NULL, 420000.00, 'EXPENSE', '2026-12-04 19:20:00', 'Đóng tiền điện nước tháng 12', NULL, 'COMPLETED', '2026-12-04 19:20:00', '2026-12-07 10:51:43'),
  ('9662d190-51de-4e18-84be-6edd19b316c5', '0693f636-daca-4c4c-a558-f668118f2421', 'f6661d07-9b38-4456-8e79-580d7065556d', '5000c88c-35cf-42c7-8816-04262685bab2', NULL, NULL, 350000.00, 'EXPENSE', '2026-11-10 09:30:00', 'Cước Internet cáp quang Viettel tháng 11', NULL, 'COMPLETED', '2026-11-10 09:30:00', '2026-12-07 10:37:43'),
  ('97c07e97-aa9e-497c-9386-cc349e0aba1c', '0693f636-daca-4c4c-a558-f668118f2421', '6554c99f-1e0b-47bd-86b1-cce5dd723acc', 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', NULL, 'e66e7ce4-6152-4245-b2d9-d7de8b3823a5', 990840.00, 'EXPENSE', '2026-12-06 19:30:00', 'Ăn tối cuối tuần ở Phở 79', NULL, 'COMPLETED', '2026-12-06 19:30:00', '2026-12-07 10:51:43'),
  ('989736d2-d63b-472a-a79f-75ff8603691a', '9fba14cf-948e-4642-a137-20cf8bf369d8', 'f6661d07-9b38-4456-8e79-580d7065556d', '42ed5a5f-a067-4ffd-8585-765cb2edb074', NULL, NULL, 550000.00, 'EXPENSE', '2026-12-04 19:20:00', 'Đóng tiền điện nước tháng 12', NULL, 'COMPLETED', '2026-12-04 19:20:00', '2026-12-07 10:51:43'),
  ('9c478d50-3032-48ae-ae4c-4b19dfb1f2a0', '47dda9be-3807-4363-8714-ab5d805a12bf', 'cb4a544a-1764-4a2e-b17e-590804bf473b', 'f1659ad8-d962-4ee3-9926-cde7012dba78', NULL, NULL, 580000.00, 'EXPENSE', '2026-12-03 18:15:00', 'Đi siêu thị thực phẩm trong tuần', NULL, 'COMPLETED', '2026-12-03 18:15:00', '2026-12-07 10:49:18'),
  ('a58f46b9-c722-4c26-89fd-7461262f55bb', '47dda9be-3807-4363-8714-ab5d805a12bf', '9d760286-876a-45bf-85fb-c107901897e7', 'f1659ad8-d962-4ee3-9926-cde7012dba78', NULL, NULL, 4500000.00, 'EXPENSE', '2026-12-02 10:30:00', 'Thanh toán tiền thuê nhà tháng 12', NULL, 'COMPLETED', '2026-12-02 10:30:00', '2026-12-07 10:49:18'),
  ('a5c35c5d-78e5-4397-a8f0-b13be873541d', '0693f636-daca-4c4c-a558-f668118f2421', '9d760286-876a-45bf-85fb-c107901897e7', 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', NULL, NULL, 5500000.00, 'EXPENSE', '2026-12-05 13:45:00', 'Tiền thuê căn hộ Quận 7 tháng 12/2026', NULL, 'COMPLETED', '2026-12-05 13:45:00', '2026-12-07 10:37:43'),
  ('a66a9cba-2312-432c-9c93-4a9e2f5ea8fd', '0693f636-daca-4c4c-a558-f668118f2421', '6554c99f-1e0b-47bd-86b1-cce5dd723acc', '02545091-1207-48a5-b3e1-4edbe0249a8b', NULL, NULL, 145000.00, 'EXPENSE', '2026-10-11 12:25:00', 'Ăn trưa bún chả', NULL, 'COMPLETED', '2026-10-11 12:25:00', '2026-12-07 10:51:39'),
  ('a9a533be-70d0-4158-a4ff-0942fd9f593e', '0693f636-daca-4c4c-a558-f668118f2421', 'cb4a544a-1764-4a2e-b17e-590804bf473b', 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', NULL, NULL, 253800.00, 'EXPENSE', '2026-12-03 18:48:00', 'Mua thực phẩm tươi sống tại WinMart+', NULL, 'COMPLETED', '2026-12-03 18:48:00', '2026-12-07 10:37:43'),
  ('ae760ea4-d2bb-4b03-bbeb-6d0fe4c3fe55', '0693f636-daca-4c4c-a558-f668118f2421', '2dcd9855-6cef-418d-94d2-1f60454180e0', 'cfe38210-77d1-45da-8b02-11a43d2e33c1', NULL, NULL, 145000.00, 'INCOME', '2026-09-30 11:00:00', 'Tiền lãi định kỳ sổ tiết kiệm tháng 09', NULL, 'COMPLETED', '2026-09-30 11:00:00', '2026-12-07 10:37:43'),
  ('b16e0bc9-ac85-4703-be3b-48f222dab84d', '0693f636-daca-4c4c-a558-f668118f2421', 'f6661d07-9b38-4456-8e79-580d7065556d', '5000c88c-35cf-42c7-8816-04262685bab2', NULL, NULL, 350000.00, 'EXPENSE', '2026-09-10 09:00:00', 'Cước Internet cáp quang Viettel tháng 09', NULL, 'COMPLETED', '2026-09-10 09:00:00', '2026-12-07 10:37:43'),
  ('b51bcf93-7e4c-4861-af80-c19ef239a928', '0693f636-daca-4c4c-a558-f668118f2421', '70f93d9a-1fe8-4fe2-bfee-5a78bace0066', 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', NULL, NULL, 460000.00, 'EXPENSE', '2026-12-06 15:30:00', 'Xem phim cuối tuần ở CGV', NULL, 'COMPLETED', '2026-12-06 15:30:00', '2026-12-07 10:51:42'),
  ('b5496704-7d8b-49a8-8d44-a8f1e24146a0', '9b714cd1-262a-47b8-b089-16bd1245943b', 'cb4a544a-1764-4a2e-b17e-590804bf473b', 'ebcc06e2-a85d-495d-b936-1f693d9819ec', NULL, NULL, 280000.00, 'EXPENSE', '2026-12-05 17:45:00', 'Mua thực phẩm tươi sống cuối tuần', NULL, 'COMPLETED', '2026-12-05 17:45:00', '2026-12-07 10:49:26'),
  ('bd21f5b8-f69c-4250-a884-dc311dc60c5e', '0693f636-daca-4c4c-a558-f668118f2421', '6554c99f-1e0b-47bd-86b1-cce5dd723acc', '5000c88c-35cf-42c7-8816-04262685bab2', NULL, '9d8ec38a-13d8-48be-a026-da088b546021', 168050.00, 'EXPENSE', '2026-12-02 12:20:00', 'Mua đồ ăn trưa ở AEON Tân Phú', NULL, 'COMPLETED', '2026-12-02 12:20:00', '2026-12-07 10:51:41'),
  ('be797a92-4382-4a98-8172-9b9d1b321169', '9fba14cf-948e-4642-a137-20cf8bf369d8', '84a32209-42a7-4efb-8be9-1a3d6abd0a23', '42ed5a5f-a067-4ffd-8585-765cb2edb074', NULL, NULL, 18000000.00, 'INCOME', '2026-12-01 09:00:00', 'Lương chuyển khoản đầu tháng 12', NULL, 'COMPLETED', '2026-12-01 09:00:00', '2026-12-07 10:49:22'),
  ('bfaca6d8-21ce-4ec9-8c09-4def9192ccd0', '0693f636-daca-4c4c-a558-f668118f2421', NULL, 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', 'cfe38210-77d1-45da-8b02-11a43d2e33c1', NULL, 6000000.00, 'TRANSFER', '2026-11-29 20:00:00', 'Chuyển tiền gửi tiết kiệm tháng 11', NULL, 'COMPLETED', '2026-11-29 20:00:00', '2026-12-07 10:51:41'),
  ('c10a4211-aefd-4287-9ccc-b0bb4e2dd9b4', '0693f636-daca-4c4c-a558-f668118f2421', 'cb4a544a-1764-4a2e-b17e-590804bf473b', 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', NULL, NULL, 335500.00, 'EXPENSE', '2026-10-08 18:40:00', 'Đi siêu thị thực phẩm tuần Minimart AnAn', NULL, 'COMPLETED', '2026-10-08 18:40:00', '2026-12-07 10:37:43'),
  ('c414b289-095f-49fd-9f93-bb7b91d326d9', '0693f636-daca-4c4c-a558-f668118f2421', 'a9fa525e-d002-421a-b8de-47f7b37f8f19', 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', NULL, NULL, 4200000.00, 'INCOME', '2026-11-20 18:00:00', 'Thưởng hoàn thành milestone quý IV', NULL, 'COMPLETED', '2026-11-20 18:00:00', '2026-12-07 10:37:43'),
  ('c70cc82a-23e5-4829-841e-b17427212f1a', '0693f636-daca-4c4c-a558-f668118f2421', NULL, 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', '5000c88c-35cf-42c7-8816-04262685bab2', NULL, 2500000.00, 'TRANSFER', '2026-10-06 09:00:00', 'Nạp Ví MoMo chi tiêu tháng 10', NULL, 'COMPLETED', '2026-10-06 09:00:00', '2026-12-07 10:37:43'),
  ('caa2ffa4-e22a-4000-b2f7-0b1b496e2251', '0a45a74c-2f2a-4d7e-b860-742c6f93aaa2', '84a32209-42a7-4efb-8be9-1a3d6abd0a23', '8a3b7bb6-e168-4683-8f06-347960eed735', NULL, NULL, 18000000.00, 'INCOME', '2026-12-01 09:00:00', 'Lương chuyển khoản đầu tháng 12', NULL, 'COMPLETED', '2026-12-01 09:00:00', '2026-12-07 10:49:15'),
  ('cc34b028-28ad-4468-8457-c677ba76d941', 'e1d1d088-7ddb-4b88-be3b-41a1a6087592', 'f6661d07-9b38-4456-8e79-580d7065556d', '50d69dd9-d29d-4f97-8365-1c8a3aa3b778', NULL, NULL, 420000.00, 'EXPENSE', '2026-12-04 19:20:00', 'Đóng tiền điện nước tháng 12', NULL, 'COMPLETED', '2026-12-04 19:20:00', '2026-12-07 10:51:43'),
  ('cc907236-ec98-4aa5-8c8d-38513577e19e', '0693f636-daca-4c4c-a558-f668118f2421', NULL, 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', 'cfe38210-77d1-45da-8b02-11a43d2e33c1', NULL, 5000000.00, 'TRANSFER', '2026-10-29 20:30:00', 'Trích lập quỹ tiết kiệm dự phòng tháng 10', NULL, 'COMPLETED', '2026-10-29 20:30:00', '2026-12-07 10:37:43'),
  ('cd65ea2f-933c-4b83-8e90-8a42af09a614', '0693f636-daca-4c4c-a558-f668118f2421', 'b565a1fb-c9f3-40f1-9ae6-5253eb227607', 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', NULL, NULL, 480000.00, 'EXPENSE', '2026-10-18 10:30:00', 'Mua sách chuyên ngành', NULL, 'COMPLETED', '2026-10-18 10:30:00', '2026-12-07 10:51:39'),
  ('d19f52be-e26c-448a-b6d8-98e2e95c73e7', '0693f636-daca-4c4c-a558-f668118f2421', '9d760286-876a-45bf-85fb-c107901897e7', 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', NULL, NULL, 5500000.00, 'EXPENSE', '2026-09-05 14:00:00', 'Tiền thuê căn hộ Quận 7 tháng 09/2026', NULL, 'COMPLETED', '2026-09-05 14:00:00', '2026-12-07 10:37:43'),
  ('d23babbd-fb13-44d5-b1e6-3c455727a777', '0693f636-daca-4c4c-a558-f668118f2421', '84a32209-42a7-4efb-8be9-1a3d6abd0a23', 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', NULL, NULL, 22000000.00, 'INCOME', '2026-10-05 09:10:00', 'Lương tháng 10/2026', NULL, 'COMPLETED', '2026-10-05 09:10:00', '2026-12-07 10:37:43'),
  ('d4a868cf-c348-4752-b20c-0b9a9e541784', '0693f636-daca-4c4c-a558-f668118f2421', '6554c99f-1e0b-47bd-86b1-cce5dd723acc', '5000c88c-35cf-42c7-8816-04262685bab2', NULL, NULL, 85000.00, 'EXPENSE', '2026-09-09 12:15:00', 'Cơm trưa văn phòng', NULL, 'COMPLETED', '2026-09-09 12:15:00', '2026-12-07 10:51:38'),
  ('d4f2a150-f8d6-41a6-9d16-d119ac3a414e', '0a45a74c-2f2a-4d7e-b860-742c6f93aaa2', '9d760286-876a-45bf-85fb-c107901897e7', '8a3b7bb6-e168-4683-8f06-347960eed735', NULL, NULL, 3500000.00, 'EXPENSE', '2026-12-02 10:30:00', 'Thanh toán tiền thuê nhà tháng 12', NULL, 'COMPLETED', '2026-12-02 10:30:00', '2026-12-07 10:49:16'),
  ('d516321e-cf6a-4fc7-8832-8fdf98daea76', '0693f636-daca-4c4c-a558-f668118f2421', 'cb4a544a-1764-4a2e-b17e-590804bf473b', 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', NULL, NULL, 585500.00, 'EXPENSE', '2026-09-16 18:50:00', 'Đi siêu thị Phúc Anh', NULL, 'COMPLETED', '2026-09-16 18:50:00', '2026-12-07 10:51:39'),
  ('d6701254-cf32-49b6-84a3-d46055d6e795', '0693f636-daca-4c4c-a558-f668118f2421', 'cb4a544a-1764-4a2e-b17e-590804bf473b', 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', NULL, NULL, 520000.00, 'EXPENSE', '2026-11-08 18:20:00', 'Mua đồ sinh hoạt WinMart+', NULL, 'COMPLETED', '2026-11-08 18:20:00', '2026-12-07 10:51:40'),
  ('da2a06c6-d09e-481f-bf95-7c1162741d85', '0693f636-daca-4c4c-a558-f668118f2421', '30670ca5-0853-427e-8469-642589b33744', '02545091-1207-48a5-b3e1-4edbe0249a8b', NULL, NULL, 120000.00, 'EXPENSE', '2026-10-22 08:10:00', 'Đổ xăng RON 95-III', NULL, 'COMPLETED', '2026-10-22 08:10:00', '2026-12-07 10:37:43'),
  ('da59885f-c8b1-443f-a3e7-20c3435a9335', '0693f636-daca-4c4c-a558-f668118f2421', 'f6661d07-9b38-4456-8e79-580d7065556d', '5000c88c-35cf-42c7-8816-04262685bab2', NULL, NULL, 715000.00, 'EXPENSE', '2026-09-14 19:20:00', 'Hóa đơn điện sinh hoạt EVN TP.HCM tháng 09', NULL, 'COMPLETED', '2026-09-14 19:20:00', '2026-12-07 10:37:43'),
  ('dd6119cb-e217-4e63-a391-1ab31ae120ba', '0693f636-daca-4c4c-a558-f668118f2421', 'cb4a544a-1764-4a2e-b17e-590804bf473b', '5000c88c-35cf-42c7-8816-04262685bab2', NULL, NULL, 412000.00, 'EXPENSE', '2026-10-25 18:15:00', 'Mua đồ tươi sống Co.op Food cuối tuần', NULL, 'COMPLETED', '2026-10-25 18:15:00', '2026-12-07 10:37:43'),
  ('e73db401-5c27-41db-aef7-b82103d83971', 'e1d1d088-7ddb-4b88-be3b-41a1a6087592', '84a32209-42a7-4efb-8be9-1a3d6abd0a23', '50d69dd9-d29d-4f97-8365-1c8a3aa3b778', NULL, NULL, 15000000.00, 'INCOME', '2026-12-01 09:00:00', 'Lương chuyển khoản đầu tháng 12', NULL, 'COMPLETED', '2026-12-01 09:00:00', '2026-12-07 10:49:20'),
  ('e85b890a-1128-42ee-89c7-4941750a1063', 'e1d1d088-7ddb-4b88-be3b-41a1a6087592', '9d760286-876a-45bf-85fb-c107901897e7', '50d69dd9-d29d-4f97-8365-1c8a3aa3b778', NULL, NULL, 5000000.00, 'EXPENSE', '2026-12-02 10:30:00', 'Thanh toán tiền thuê nhà tháng 12', NULL, 'COMPLETED', '2026-12-02 10:30:00', '2026-12-07 10:49:20'),
  ('ebf590fc-2266-48f7-b274-e5a0084a724b', 'af6bb2cd-77d9-479a-9dde-24bed2fb8fd6', '84a32209-42a7-4efb-8be9-1a3d6abd0a23', 'b5a538e1-301a-4df0-ba82-9243f7e401ad', NULL, NULL, 18000000.00, 'INCOME', '2026-12-01 09:00:00', 'Lương chuyển khoản đầu tháng 12', NULL, 'COMPLETED', '2026-12-01 09:00:00', '2026-12-07 10:49:29'),
  ('ecaca129-12d4-4ab2-9721-5f4d4d60474b', '0693f636-daca-4c4c-a558-f668118f2421', 'cf3f86ba-13a3-43d5-8154-19f66612b0bd', 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', NULL, NULL, 1190000.00, 'EXPENSE', '2026-12-03 20:15:00', 'Mua tai nghe với chuột không dây', NULL, 'COMPLETED', '2026-12-03 20:15:00', '2026-12-07 10:51:41'),
  ('eedb38a4-e28f-4a2d-86ac-42eab91874a2', 'e1d1d088-7ddb-4b88-be3b-41a1a6087592', 'cb4a544a-1764-4a2e-b17e-590804bf473b', '50d69dd9-d29d-4f97-8365-1c8a3aa3b778', NULL, NULL, 510000.00, 'EXPENSE', '2026-12-05 17:45:00', 'Mua thực phẩm tươi sống cuối tuần', NULL, 'COMPLETED', '2026-12-05 17:45:00', '2026-12-07 10:49:21'),
  ('f17dd4a5-3a74-45dc-ba3f-20ffeae484a6', 'c0a05723-aa3d-4459-801e-31b02af7fe98', '9d760286-876a-45bf-85fb-c107901897e7', 'f0b70649-fe67-4fb9-ac8a-79e11323e4dc', NULL, NULL, 5000000.00, 'EXPENSE', '2026-12-02 10:30:00', 'Thanh toán tiền thuê nhà tháng 12', NULL, 'COMPLETED', '2026-12-02 10:30:00', '2026-12-07 10:49:27'),
  ('f442d0fc-29b1-416b-bd20-cf1ee6e33700', '0693f636-daca-4c4c-a558-f668118f2421', '2dcd9855-6cef-418d-94d2-1f60454180e0', 'cfe38210-77d1-45da-8b02-11a43d2e33c1', NULL, NULL, 195000.00, 'INCOME', '2026-11-30 11:00:00', 'Tiền lãi định kỳ sổ tiết kiệm tháng 11', NULL, 'COMPLETED', '2026-11-30 11:00:00', '2026-12-07 10:37:43'),
  ('f60a2892-be56-43ad-aa5f-4b75eb25f928', 'af6bb2cd-77d9-479a-9dde-24bed2fb8fd6', 'cb4a544a-1764-4a2e-b17e-590804bf473b', 'b5a538e1-301a-4df0-ba82-9243f7e401ad', NULL, NULL, 510000.00, 'EXPENSE', '2026-12-05 17:45:00', 'Mua thực phẩm tươi sống cuối tuần', NULL, 'COMPLETED', '2026-12-05 17:45:00', '2026-12-07 10:49:30'),
  ('f6c0239b-b9ec-40f4-9887-eeb915100d9c', '9fba14cf-948e-4642-a137-20cf8bf369d8', '9d760286-876a-45bf-85fb-c107901897e7', '42ed5a5f-a067-4ffd-8585-765cb2edb074', NULL, NULL, 3500000.00, 'EXPENSE', '2026-12-02 10:30:00', 'Thanh toán tiền thuê nhà tháng 12', NULL, 'COMPLETED', '2026-12-02 10:30:00', '2026-12-07 10:49:23'),
  ('f95edc57-a27a-4fbb-9ca1-a5d588b0291a', '0693f636-daca-4c4c-a558-f668118f2421', 'a9fa525e-d002-421a-b8de-47f7b37f8f19', 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', NULL, NULL, 3500000.00, 'INCOME', '2026-10-16 17:15:00', 'Thù lao review kiến trúc hệ thống dự án ngoài', NULL, 'COMPLETED', '2026-10-16 17:15:00', '2026-12-07 10:37:43'),
  ('f96e95d7-aa99-4ce3-8bb4-0a7853d9a467', '9f55f596-e094-49bb-89c6-542a383b55bb', '9d760286-876a-45bf-85fb-c107901897e7', 'c02054ab-7c48-4254-b8f2-54a63b6e3fa4', NULL, NULL, 5000000.00, 'EXPENSE', '2026-12-02 10:30:00', 'Thanh toán tiền thuê nhà tháng 12', NULL, 'COMPLETED', '2026-12-02 10:30:00', '2026-12-07 10:49:32'),
  ('ff26afc3-a461-46e0-8c0e-de39ec7ef410', '0693f636-daca-4c4c-a558-f668118f2421', 'f7eb732e-f89f-4926-bc95-4f344bebc89e', '02545091-1207-48a5-b3e1-4edbe0249a8b', NULL, NULL, 235000.00, 'EXPENSE', '2026-10-27 16:40:00', 'Mua thuốc ở Long Châu', NULL, 'COMPLETED', '2026-10-27 16:40:00', '2026-12-07 10:51:40');

DELETE FROM `budget_cycles`;
DELETE FROM `budgets`;
INSERT INTO `budgets` (`budget_id`, `user_id`, `category_id`, `amount_limit`, `period`, `is_active`, `start_date`, `end_date`, `created_at`, `updated_at`) VALUES
  ('0e69e7a6-cd94-48a6-ae24-46c84fdccd6a', '9b714cd1-262a-47b8-b089-16bd1245943b', 'd8943982-80b2-495d-86fa-e8f29d0c1f7f', 3500000.00, 'MONTH', 1, '2026-12-01', '2026-12-31', '2026-12-07 10:49:27', '2026-12-07 10:49:27'),
  ('18de3a17-5aca-4ad8-b11a-0ebd2b3393b7', '47dda9be-3807-4363-8714-ab5d805a12bf', 'd8943982-80b2-495d-86fa-e8f29d0c1f7f', 3500000.00, 'MONTH', 1, '2026-12-01', '2026-12-31', '2026-12-07 10:49:19', '2026-12-07 10:49:19'),
  ('19427457-4dfc-4eb7-91fa-c1a2e7c70987', '0693f636-daca-4c4c-a558-f668118f2421', '2a0b2d41-b365-4ff7-85f9-8dbfdb7e22cc', 1000000.00, 'MONTH', 1, '2026-12-01', '2026-12-31', '2026-12-07 10:36:08', '2026-12-07 10:36:08'),
  ('1b981da3-70d0-45d3-a5d0-848f8645750c', 'c0a05723-aa3d-4459-801e-31b02af7fe98', 'd8943982-80b2-495d-86fa-e8f29d0c1f7f', 3500000.00, 'MONTH', 1, '2026-12-01', '2026-12-31', '2026-12-07 10:49:28', '2026-12-07 10:49:28'),
  ('511b6364-3647-46d0-b628-784cf7821fc1', '0693f636-daca-4c4c-a558-f668118f2421', '70f93d9a-1fe8-4fe2-bfee-5a78bace0066', 1500000.00, 'MONTH', 1, '2026-12-01', '2026-12-31', '2026-12-07 10:36:08', '2026-12-07 10:36:08'),
  ('73bcd993-3843-49b9-ae8e-d240993e01ba', '0693f636-daca-4c4c-a558-f668118f2421', '4321faf0-3524-4e5f-9ad4-342de2800854', 8000000.00, 'MONTH', 1, '2026-12-01', '2026-12-31', '2026-12-07 10:36:08', '2026-12-07 10:36:08'),
  ('92d33740-bbe8-4139-8c0d-a185028df185', 'e1d1d088-7ddb-4b88-be3b-41a1a6087592', 'd8943982-80b2-495d-86fa-e8f29d0c1f7f', 3500000.00, 'MONTH', 1, '2026-12-01', '2026-12-31', '2026-12-07 10:49:21', '2026-12-07 10:49:21'),
  ('99e6f698-ce3b-4d55-ae9f-a2c293f9535f', '9fba14cf-948e-4642-a137-20cf8bf369d8', 'd8943982-80b2-495d-86fa-e8f29d0c1f7f', 3500000.00, 'MONTH', 1, '2026-12-01', '2026-12-31', '2026-12-07 10:49:24', '2026-12-07 10:49:24'),
  ('9bdac296-c38a-4250-b406-4f5c8c255e81', '0a45a74c-2f2a-4d7e-b860-742c6f93aaa2', 'd8943982-80b2-495d-86fa-e8f29d0c1f7f', 3500000.00, 'MONTH', 1, '2026-12-01', '2026-12-31', '2026-12-07 10:49:17', '2026-12-07 10:49:17'),
  ('b3e94bba-3ff5-4962-9917-b41a064d4f24', 'af6bb2cd-77d9-479a-9dde-24bed2fb8fd6', 'd8943982-80b2-495d-86fa-e8f29d0c1f7f', 3500000.00, 'MONTH', 1, '2026-12-01', '2026-12-31', '2026-12-07 10:49:31', '2026-12-07 10:49:31'),
  ('da3fe855-6afd-4ff9-96e8-6d8174650582', '0693f636-daca-4c4c-a558-f668118f2421', 'd8943982-80b2-495d-86fa-e8f29d0c1f7f', 2500000.00, 'MONTH', 1, '2026-12-01', '2026-12-31', '2026-12-07 10:36:08', '2026-12-07 10:36:08'),
  ('f5d50e16-5481-4fe1-8d7f-dd8e90929530', '9f55f596-e094-49bb-89c6-542a383b55bb', 'd8943982-80b2-495d-86fa-e8f29d0c1f7f', 3500000.00, 'MONTH', 1, '2026-12-01', '2026-12-31', '2026-12-07 10:49:33', '2026-12-07 10:49:33');

INSERT INTO `budget_cycles` (`cycle_id`, `budget_id`, `user_id`, `category_id`, `amount_limit`, `period`, `start_date`, `end_date`)
SELECT UUID(), b.budget_id, b.user_id, b.category_id, b.amount_limit, b.period, b.start_date, b.end_date
FROM `budgets` b;

INSERT IGNORE INTO `budget_cycles` (`cycle_id`, `budget_id`, `user_id`, `category_id`, `amount_limit`, `period`, `start_date`, `end_date`)
SELECT
  UUID(),
  b.budget_id,
  b.user_id,
  b.category_id,
  b.amount_limit,
  'MONTH',
  tx_months.month_start,
  LAST_DAY(tx_months.month_start)
FROM `budgets` b
JOIN (
  SELECT DISTINCT
    user_id,
    STR_TO_DATE(DATE_FORMAT(transaction_date, '%Y-%m-01'), '%Y-%m-%d') AS month_start
  FROM `transactions`
  WHERE type = 'EXPENSE' AND status = 'COMPLETED'
) tx_months ON tx_months.user_id = b.user_id AND tx_months.month_start < b.start_date
WHERE b.is_active = TRUE AND b.period = 'MONTH';

DELETE FROM `budget_alerts`;
INSERT INTO `budget_alerts` (`budget_id`, `period_start`, `threshold_percent`, `triggered_at`) VALUES
  ('511b6364-3647-46d0-b628-784cf7821fc1', '2026-12-01', 80, '2026-12-07 10:36:24'),
  ('511b6364-3647-46d0-b628-784cf7821fc1', '2026-12-01', 90, '2026-12-07 10:36:24'),
  ('511b6364-3647-46d0-b628-784cf7821fc1', '2026-12-01', 100, '2026-12-07 10:36:24'),
  ('da3fe855-6afd-4ff9-96e8-6d8174650582', '2026-12-01', 80, '2026-12-07 10:36:26');

DELETE FROM `recurring_rules`;
INSERT INTO `recurring_rules` (`recurring_id`, `user_id`, `wallet_id`, `category_id`, `amount`, `type`, `note`, `frequency`, `anchor_day`, `next_run_date`, `is_active`, `created_at`, `updated_at`) VALUES
  ('212fdcce-928d-40e7-8f2e-cecd2bf47f88', '0693f636-daca-4c4c-a558-f668118f2421', 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', '84a32209-42a7-4efb-8be9-1a3d6abd0a23', 22000000.00, 'INCOME', 'Lương cố định hàng tháng công ty', 'MONTHLY', 5, '2027-01-05', 1, '2026-12-07 10:36:07', '2026-12-07 10:36:07'),
  ('8d85a8ab-dc49-4c76-8273-9d7db1f8f807', '0693f636-daca-4c4c-a558-f668118f2421', '5000c88c-35cf-42c7-8816-04262685bab2', 'f6661d07-9b38-4456-8e79-580d7065556d', 350000.00, 'EXPENSE', 'Cước Internet Viettel hàng tháng', 'MONTHLY', 10, '2027-01-10', 1, '2026-12-07 10:36:07', '2026-12-07 10:51:43'),
  ('d0b34d4d-d74d-4215-ad15-5bcc11bf3a39', '0693f636-daca-4c4c-a558-f668118f2421', 'a5d1c75e-2aa2-46d2-bf35-329fadb35cd2', '9d760286-876a-45bf-85fb-c107901897e7', 5500000.00, 'EXPENSE', 'Tiền thuê căn hộ Quận 7 hàng tháng', 'MONTHLY', 5, '2027-01-05', 1, '2026-12-07 10:36:07', '2026-12-07 10:36:07');

-- ==================== attachment_db ====================
USE `attachment_db`;
DELETE FROM `attachments`;
INSERT INTO `attachments` (`attachment_id`, `user_id`, `transaction_id`, `file_name`, `file_type`, `file_size`, `storage_key`, `storage_provider`, `created_at`) VALUES
  ('51607112-c61d-4c8b-a409-7c7d00478ba1', '0693f636-daca-4c4c-a558-f668118f2421', NULL, 'hoa-don-thuc-pham-anh-hong-00056127.jpg', 'image/jpeg', 447621, '0693f636-daca-4c4c-a558-f668118f2421/c21aa211-6ca7-4fa5-963e-411e8b89778a.jpg', 'MINIO', '2026-12-07 10:36:11'),
  ('9d8ec38a-13d8-48be-a026-da088b546021', '0693f636-daca-4c4c-a558-f668118f2421', NULL, 'hoa-don-aeon-tan-phu-367790.jpg', 'image/jpeg', 361173, '0693f636-daca-4c4c-a558-f668118f2421/49296de5-14ef-4f2d-bbb5-c26ee4fc609b.jpg', 'MINIO', '2026-12-07 10:36:09'),
  ('b45fa874-a195-47a1-834d-17ba55a2224b', '0693f636-daca-4c4c-a558-f668118f2421', NULL, 'hoa-don-xang-dau-comeco-6911.jpg', 'image/jpeg', 242150, '0693f636-daca-4c4c-a558-f668118f2421/8220c479-4b32-4810-9a6c-374081cd9fb9.jpg', 'MINIO', '2026-12-07 10:36:09'),
  ('e49274e7-69d5-41d7-8cc3-7d68879c2675', '0693f636-daca-4c4c-a558-f668118f2421', NULL, 'hoa-don-nuoc-khoang-danh-thanh-2108.jpg', 'image/jpeg', 405808, '0693f636-daca-4c4c-a558-f668118f2421/b484fbf7-4ad1-4644-bd8a-b5e5d83077dd.jpg', 'MINIO', '2026-12-07 10:36:10'),
  ('e66e7ce4-6152-4245-b2d9-d7de8b3823a5', '0693f636-daca-4c4c-a558-f668118f2421', NULL, 'hoa-don-nha-hang-pho79-00002597.jpg', 'image/jpeg', 460449, '0693f636-daca-4c4c-a558-f668118f2421/5673a2f2-8548-4a10-b5dc-519460c9add4.jpg', 'MINIO', '2026-12-07 10:36:10');

-- ==================== notification_db ====================
USE `notification_db`;
DELETE FROM `notification_preferences`;
INSERT INTO `notification_preferences` (`user_id`, `email_alerts_enabled`, `alert_threshold`, `daily_reminder_enabled`, `daily_reminder_time`, `last_reminded_date`, `updated_at`) VALUES
  ('0693f636-daca-4c4c-a558-f668118f2421', 1, 80, 1, '20:00', NULL, '2026-12-07 10:36:02'),
  ('0a45a74c-2f2a-4d7e-b860-742c6f93aaa2', 1, 80, 1, '20:00', NULL, '2026-12-07 10:47:17'),
  ('1f233286-33d3-4cc6-b3c2-619259254fb6', 1, 80, 1, '20:00', NULL, '2026-12-07 10:47:56'),
  ('3212c4a4-fe8d-4583-8883-a62a821fe6ac', 1, 80, 1, '20:00', NULL, '2026-12-07 10:47:40'),
  ('47dda9be-3807-4363-8714-ab5d805a12bf', 1, 80, 1, '20:00', NULL, '2026-12-07 10:47:18'),
  ('530a6c7a-5f5b-42ab-a681-db1b2c36d9e6', 1, 80, 1, '20:00', NULL, '2026-12-07 10:47:38'),
  ('83cd0ed1-6276-4f58-8d19-c6d931f3c262', 1, 80, 1, '20:00', NULL, '2026-12-07 10:47:45'),
  ('87a26f61-7c99-4afe-8635-dbe324b054b1', 1, 80, 1, '20:00', NULL, '2026-12-07 10:47:41'),
  ('9b714cd1-262a-47b8-b089-16bd1245943b', 1, 80, 1, '20:00', NULL, '2026-12-07 10:47:28'),
  ('9f55f596-e094-49bb-89c6-542a383b55bb', 1, 80, 1, '20:00', NULL, '2026-12-07 10:47:35'),
  ('9fba14cf-948e-4642-a137-20cf8bf369d8', 1, 80, 1, '20:00', NULL, '2026-12-07 10:47:26'),
  ('a5afe588-2036-464c-a1ee-109162159ba1', 1, 80, 1, '20:00', NULL, '2026-12-07 10:47:59'),
  ('af6bb2cd-77d9-479a-9dde-24bed2fb8fd6', 1, 80, 1, '20:00', NULL, '2026-12-07 10:47:33'),
  ('b2306a05-a70f-4641-85c9-972c6a9ce28e', 1, 80, 1, '20:00', NULL, '2026-12-07 10:47:48'),
  ('c0a05723-aa3d-4459-801e-31b02af7fe98', 1, 80, 1, '20:00', NULL, '2026-12-07 10:47:30'),
  ('d31b5a9e-f60e-48d1-940a-ae0c1568a1e5', 1, 80, 1, '20:00', NULL, '2026-12-07 10:47:50'),
  ('e1d1d088-7ddb-4b88-be3b-41a1a6087592', 1, 80, 1, '20:00', NULL, '2026-12-07 10:47:20'),
  ('e24b2088-c845-43d6-8227-564a4ef26120', 1, 80, 1, '20:00', NULL, '2026-12-07 10:47:23'),
  ('ea2d0fc3-bb37-4e56-adee-b8606ac9ca8a', 1, 80, 1, '20:00', NULL, '2026-12-07 10:47:54'),
  ('f3d69c97-a08c-4180-bcd0-13310a775f0a', 1, 80, 1, '20:00', NULL, '2026-12-07 10:47:46'),
  ('f455818b-e71b-454b-a47c-36faa60e0d9b', 1, 80, 1, '20:00', NULL, '2026-12-07 10:47:43'),
  ('f80b3dca-e83c-42e5-a88c-00b8641d0d67', 1, 80, 1, '20:00', NULL, '2026-12-07 10:47:52'),
  ('fc628087-b9ba-4fe7-9477-7eaa0e92b0ae', 1, 80, 1, '20:00', NULL, '2026-12-07 10:48:01');

DELETE FROM `system_broadcasts`;
INSERT INTO `system_broadcasts` (`broadcast_id`, `title`, `content`, `recipient_count`, `send_email`, `sent_by_email`, `created_at`) VALUES
  ('8eb07f6d-7586-478e-be50-a7211cd54685', 'Nhắc lịch rà soát ngân sách tháng 12', 'Hệ thống đã mở kỳ tổng kết chi tiêu cuối năm. Bạn có thể kiểm tra hạn mức tháng và xuất báo cáo PDF/Excel tại mục Báo cáo tài chính.', 1, 0, 'admin@gmail.com', '2026-12-07 10:36:03');

DELETE FROM `notifications`;
INSERT INTO `notifications` (`notification_id`, `user_id`, `type`, `title`, `content`, `data`, `is_read`, `created_at`) VALUES
  ('1f637834-9208-4122-8395-d13b8fb71cc9', '0693f636-daca-4c4c-a558-f668118f2421', 'SYSTEM', 'Nhắc lịch rà soát ngân sách tháng 12', 'Hệ thống đã mở kỳ tổng kết chi tiêu cuối năm. Bạn có thể kiểm tra hạn mức tháng và xuất báo cáo PDF/Excel tại mục Báo cáo tài chính.', '{"send_email": false, "broadcast_id": "8eb07f6d-7586-478e-be50-a7211cd54685", "sent_by_email": "admin@gmail.com", "recipient_count": 1}', 0, '2026-12-07 10:36:03'),
  ('4d2006f3-ad3c-4d70-aa82-3351498e421c', '0693f636-daca-4c4c-a558-f668118f2421', 'BUDGET_WARNING', '⚠️ Cảnh báo ngân sách: Đạt 80% hạn mức', 'Chi tiêu cho \'Ăn uống\' hiện tại là 2,134,898 VND / 2,500,000 VND (85.4% hạn mức). Vui lòng cân nhắc điều chỉnh chi tiêu!', '{"user_id": "0693f636-daca-4c4c-a558-f668118f2421", "budget_id": "da3fe855-6afd-4ff9-96e8-6d8174650582", "threshold": 80, "percentage": 85.4, "amount_limit": 2500000.0, "category_name": "Ăn uống", "current_spent": 2134898.0}', 0, '2026-12-07 10:36:26'),
  ('954c2818-0d03-46eb-ad5f-d835673ed424', '0693f636-daca-4c4c-a558-f668118f2421', 'BUDGET_WARNING', '🚨 VƯỢT NGÂN SÁCH (110.0%): Mua sắm', 'Chi tiêu cho \'Mua sắm\' hiện tại là 1,650,000 VND / 1,500,000 VND (110.0% hạn mức). Vui lòng cân nhắc điều chỉnh chi tiêu!', '{"user_id": "0693f636-daca-4c4c-a558-f668118f2421", "budget_id": "511b6364-3647-46d0-b628-784cf7821fc1", "threshold": 100, "percentage": 110.0, "amount_limit": 1500000.0, "category_name": "Mua sắm & Giải trí", "current_spent": 1650000.0}', 0, '2026-12-07 10:36:25');

SET FOREIGN_KEY_CHECKS = 1;
