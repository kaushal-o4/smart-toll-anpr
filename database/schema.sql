-- =====================================================================
-- TollVision - Smart Barrier-Free Toll & Speed Enforcement (ANPR)
-- MySQL 8 schema. Generated from the SQLAlchemy models (backend/app/models)
-- so it always matches the ORM. All timestamps are stored in UTC.
-- Usage: mysql -u root -p < database/schema.sql && mysql -u root -p tollvision < database/seed.sql
-- =====================================================================
CREATE DATABASE IF NOT EXISTS tollvision CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE tollvision;
SET FOREIGN_KEY_CHECKS = 0;

DROP TABLE IF EXISTS `wallet_transactions`;
DROP TABLE IF EXISTS `violations`;
DROP TABLE IF EXISTS `wallets`;
DROP TABLE IF EXISTS `transactions`;
DROP TABLE IF EXISTS `vehicles`;
DROP TABLE IF EXISTS `reports`;
DROP TABLE IF EXISTS `notifications`;
DROP TABLE IF EXISTS `logs`;
DROP TABLE IF EXISTS `vehicle_types`;
DROP TABLE IF EXISTS `users`;
DROP TABLE IF EXISTS `settings`;
DROP TABLE IF EXISTS `cameras`;
SET FOREIGN_KEY_CHECKS = 1;

-- ---------------------------------------------------------------- cameras
CREATE TABLE cameras (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	code VARCHAR(20) NOT NULL, 
	name VARCHAR(80) NOT NULL, 
	location VARCHAR(160), 
	lane VARCHAR(20), 
	status VARCHAR(15) NOT NULL, 
	fps INTEGER NOT NULL, 
	resolution VARCHAR(20) NOT NULL, 
	stream_url VARCHAR(255), 
	last_heartbeat DATETIME, 
	created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_cameras_status CHECK (status IN ('ONLINE', 'OFFLINE', 'MAINTENANCE')), 
	UNIQUE (code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------- settings
CREATE TABLE settings (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	`key` VARCHAR(60) NOT NULL, 
	value VARCHAR(255) NOT NULL, 
	created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	UNIQUE (`key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------- users
CREATE TABLE users (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	full_name VARCHAR(120) NOT NULL, 
	email VARCHAR(160) NOT NULL, 
	username VARCHAR(60) NOT NULL, 
	hashed_password VARCHAR(255) NOT NULL, 
	`role` VARCHAR(20) NOT NULL, 
	is_active BOOL NOT NULL, 
	phone VARCHAR(20), 
	last_login DATETIME, 
	updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
	created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_users_role CHECK (role IN ('ADMIN', 'OPERATOR'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE UNIQUE INDEX ix_users_email ON users (email);
CREATE UNIQUE INDEX ix_users_username ON users (username);

-- ---------------------------------------------------------------- vehicle_types
CREATE TABLE vehicle_types (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	code VARCHAR(20) NOT NULL, 
	name VARCHAR(60) NOT NULL, 
	toll_amount NUMERIC(10, 2) NOT NULL, 
	is_exempt BOOL NOT NULL, 
	created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_vehicle_types_toll_nonneg CHECK (toll_amount >= 0), 
	UNIQUE (code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------- logs
CREATE TABLE logs (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	user_id INTEGER, 
	action VARCHAR(60) NOT NULL, 
	entity VARCHAR(60), 
	entity_id VARCHAR(60), 
	details TEXT, 
	ip_address VARCHAR(45), 
	created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_logs_action ON logs (action);
CREATE INDEX ix_logs_created_at ON logs (created_at);
CREATE INDEX ix_logs_user_id ON logs (user_id);

-- ---------------------------------------------------------------- notifications
CREATE TABLE notifications (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	title VARCHAR(150) NOT NULL, 
	message TEXT NOT NULL, 
	type VARCHAR(10) NOT NULL, 
	severity VARCHAR(10) NOT NULL, 
	is_read BOOL NOT NULL, 
	user_id INTEGER, 
	link VARCHAR(255), 
	created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_notification_type CHECK (type IN ('INFO', 'WARNING', 'ALERT', 'SUCCESS')), 
	CONSTRAINT ck_notification_severity CHECK (severity IN ('LOW', 'MEDIUM', 'HIGH')), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_notifications_created_at ON notifications (created_at);
CREATE INDEX ix_notifications_is_read ON notifications (is_read);
CREATE INDEX ix_notifications_user_id ON notifications (user_id);

-- ---------------------------------------------------------------- reports
CREATE TABLE reports (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(160) NOT NULL, 
	report_type VARCHAR(15) NOT NULL, 
	format VARCHAR(10) NOT NULL, 
	date_from DATE, 
	date_to DATE, 
	file_path VARCHAR(255) NOT NULL, 
	generated_by INTEGER, 
	created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_report_type CHECK (report_type IN ('DAILY', 'WEEKLY', 'MONTHLY', 'REVENUE', 'VIOLATION', 'VEHICLE')), 
	CONSTRAINT ck_report_format CHECK (format IN ('PDF', 'EXCEL', 'CSV')), 
	FOREIGN KEY(generated_by) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_reports_generated_by ON reports (generated_by);

-- ---------------------------------------------------------------- vehicles
CREATE TABLE vehicles (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	vehicle_number VARCHAR(15) NOT NULL, 
	owner_name VARCHAR(120) NOT NULL, 
	owner_phone VARCHAR(20), 
	owner_email VARCHAR(160), 
	vehicle_type_id INTEGER NOT NULL, 
	model VARCHAR(80), 
	manufacturer VARCHAR(80), 
	color VARCHAR(30), 
	rc_number VARCHAR(40), 
	fastag_id VARCHAR(40), 
	fastag_balance NUMERIC(12, 2) NOT NULL, 
	insurance_number VARCHAR(40), 
	insurance_expiry DATE, 
	registration_date DATE, 
	is_blacklisted BOOL NOT NULL, 
	is_stolen BOOL NOT NULL, 
	updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
	created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_vehicles_fastag_nonneg CHECK (fastag_balance >= 0), 
	FOREIGN KEY(vehicle_type_id) REFERENCES vehicle_types (id) ON DELETE RESTRICT, 
	UNIQUE (rc_number), 
	UNIQUE (fastag_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_vehicles_is_blacklisted ON vehicles (is_blacklisted);
CREATE INDEX ix_vehicles_is_stolen ON vehicles (is_stolen);
CREATE UNIQUE INDEX ix_vehicles_vehicle_number ON vehicles (vehicle_number);
CREATE INDEX ix_vehicles_vehicle_type_id ON vehicles (vehicle_type_id);

-- ---------------------------------------------------------------- transactions
CREATE TABLE transactions (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	txn_id VARCHAR(40) NOT NULL, 
	vehicle_id INTEGER, 
	vehicle_number VARCHAR(15) NOT NULL, 
	owner_name VARCHAR(120) NOT NULL, 
	vehicle_type_code VARCHAR(20) NOT NULL, 
	camera_id INTEGER, 
	toll_amount NUMERIC(10, 2) NOT NULL, 
	tax_amount NUMERIC(10, 2) NOT NULL, 
	fine_amount NUMERIC(10, 2) NOT NULL, 
	total_amount NUMERIC(10, 2) NOT NULL, 
	payment_method VARCHAR(10) NOT NULL, 
	status VARCHAR(10) NOT NULL, 
	balance_after NUMERIC(12, 2), 
	speed_kmph FLOAT, 
	plate_image_path VARCHAR(255), 
	vehicle_image_path VARCHAR(255), 
	confidence FLOAT, 
	qr_code VARCHAR(255), 
	created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_txn_status CHECK (status IN ('SUCCESS', 'PENDING', 'FAILED')), 
	CONSTRAINT ck_txn_payment_method CHECK (payment_method IN ('FASTAG', 'WALLET', 'CASH', 'UPI', 'PENDING')), 
	CONSTRAINT ck_txn_total_nonneg CHECK (total_amount >= 0), 
	UNIQUE (txn_id), 
	FOREIGN KEY(vehicle_id) REFERENCES vehicles (id) ON DELETE SET NULL, 
	FOREIGN KEY(camera_id) REFERENCES cameras (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_transactions_camera_id ON transactions (camera_id);
CREATE INDEX ix_transactions_created_at ON transactions (created_at);
CREATE INDEX ix_transactions_status_created ON transactions (status, created_at);
CREATE INDEX ix_transactions_vehicle_id ON transactions (vehicle_id);
CREATE INDEX ix_transactions_vehicle_number ON transactions (vehicle_number);

-- ---------------------------------------------------------------- wallets
CREATE TABLE wallets (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	vehicle_id INTEGER NOT NULL, 
	balance NUMERIC(12, 2) NOT NULL, 
	updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
	created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_wallets_balance_nonneg CHECK (balance >= 0), 
	UNIQUE (vehicle_id), 
	FOREIGN KEY(vehicle_id) REFERENCES vehicles (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------- violations
CREATE TABLE violations (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	violation_id VARCHAR(40) NOT NULL, 
	vehicle_id INTEGER, 
	vehicle_number VARCHAR(15) NOT NULL, 
	owner_name VARCHAR(120) NOT NULL, 
	type VARCHAR(20) NOT NULL, 
	description TEXT, 
	speed_kmph FLOAT, 
	speed_limit FLOAT, 
	fine_amount NUMERIC(10, 2) NOT NULL, 
	status VARCHAR(10) NOT NULL, 
	severity VARCHAR(10) NOT NULL, 
	evidence_image_path VARCHAR(255), 
	camera_id INTEGER, 
	transaction_id INTEGER, 
	paid_at DATETIME, 
	created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_violation_type CHECK (type IN ('OVERSPEED', 'DUPLICATE_PLATE', 'BLACKLISTED', 'STOLEN', 'MANUAL')), 
	CONSTRAINT ck_violation_status CHECK (status IN ('UNPAID', 'PAID', 'WAIVED')), 
	CONSTRAINT ck_violation_severity CHECK (severity IN ('LOW', 'MEDIUM', 'HIGH')), 
	CONSTRAINT ck_violation_fine_nonneg CHECK (fine_amount >= 0), 
	UNIQUE (violation_id), 
	FOREIGN KEY(vehicle_id) REFERENCES vehicles (id) ON DELETE SET NULL, 
	FOREIGN KEY(camera_id) REFERENCES cameras (id) ON DELETE SET NULL, 
	FOREIGN KEY(transaction_id) REFERENCES transactions (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_violations_camera_id ON violations (camera_id);
CREATE INDEX ix_violations_created_at ON violations (created_at);
CREATE INDEX ix_violations_transaction_id ON violations (transaction_id);
CREATE INDEX ix_violations_type ON violations (type);
CREATE INDEX ix_violations_vehicle_id ON violations (vehicle_id);
CREATE INDEX ix_violations_vehicle_number ON violations (vehicle_number);

-- ---------------------------------------------------------------- wallet_transactions
CREATE TABLE wallet_transactions (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	wallet_id INTEGER NOT NULL, 
	type VARCHAR(10) NOT NULL, 
	amount NUMERIC(12, 2) NOT NULL, 
	balance_after NUMERIC(12, 2) NOT NULL, 
	reference VARCHAR(120), 
	created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_wallet_txn_type CHECK (type IN ('RECHARGE', 'DEBIT', 'REFUND')), 
	CONSTRAINT ck_wallet_txn_amount_nonneg CHECK (amount >= 0), 
	FOREIGN KEY(wallet_id) REFERENCES wallets (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE INDEX ix_wallet_transactions_wallet_id ON wallet_transactions (wallet_id);
