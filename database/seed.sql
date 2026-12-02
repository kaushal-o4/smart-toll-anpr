-- TollVision seed data (MySQL 8). Run after schema.sql.
-- Passwords are bcrypt hashes: admin/Admin@123, operator/Operator@123, priya/Operator@123.
-- The backend generates ~30 days of history (transactions, violations, notifications)
-- automatically on first start when the transactions table is empty.
USE tollvision;

INSERT INTO users (full_name, email, username, hashed_password, role, is_active, phone, created_at, updated_at) VALUES
  ('System Administrator', 'admin@tollvision.in', 'admin', '$2b$12$JvOLtBznDT3IZWrOMfFzuOF4Zo46VQlnIz2ts26mzuMp.n11tP2ga', 'ADMIN', 1, '+919800000001', UTC_TIMESTAMP(), UTC_TIMESTAMP()),
  ('Ravi Kumar', 'operator@tollvision.in', 'operator', '$2b$12$MiKS7GopLKqUkbkxC2C63eW.c9p2dAOT.UL7ZRbMTnjmkUkRZ8u7C', 'OPERATOR', 1, '+919800000002', UTC_TIMESTAMP(), UTC_TIMESTAMP()),
  ('Priya Sharma', 'priya.sharma@tollvision.in', 'priya', '$2b$12$wNkocDxbFFGHkK8YJSifs.JuhiWPv0coFhtnTZBJB3bCDgFlsGi/C', 'OPERATOR', 1, '+919800000003', UTC_TIMESTAMP(), UTC_TIMESTAMP());

INSERT INTO vehicle_types (code, name, toll_amount, is_exempt, created_at) VALUES
  ('CAR', 'Car / Jeep / Van', 65.00, 0, UTC_TIMESTAMP()),
  ('SUV', 'SUV', 95.00, 0, UTC_TIMESTAMP()),
  ('AUTO_RICKSHAW', 'Auto Rickshaw', 35.00, 0, UTC_TIMESTAMP()),
  ('BUS', 'Bus', 220.00, 0, UTC_TIMESTAMP()),
  ('TRUCK', 'Truck', 330.00, 0, UTC_TIMESTAMP()),
  ('BIKE', 'Two Wheeler', 0.00, 1, UTC_TIMESTAMP()),
  ('EMERGENCY', 'Emergency Vehicle', 0.00, 1, UTC_TIMESTAMP());

INSERT INTO cameras (code, name, location, lane, status, fps, resolution, stream_url, last_heartbeat, created_at) VALUES
  ('CAM-01', 'Entry Lane 1', 'NH48 Smart Plaza - Northbound', 'L1', 'ONLINE', 30, '1920x1080', '/api/v1/cameras/1/stream', UTC_TIMESTAMP(), UTC_TIMESTAMP()),
  ('CAM-02', 'Entry Lane 2', 'NH48 Smart Plaza - Northbound', 'L2', 'ONLINE', 30, '1920x1080', '/api/v1/cameras/2/stream', UTC_TIMESTAMP(), UTC_TIMESTAMP()),
  ('CAM-03', 'Speed Zone A', 'NH48 km 112 - Speed enforcement gantry', 'SZ-A', 'ONLINE', 60, '2560x1440', '/api/v1/cameras/3/stream', UTC_TIMESTAMP(), UTC_TIMESTAMP()),
  ('CAM-04', 'Exit Lane', 'NH48 Smart Plaza - Southbound exit', 'L3', 'OFFLINE', 25, '1280x720', '/api/v1/cameras/4/stream', UTC_TIMESTAMP(), UTC_TIMESTAMP());

INSERT INTO settings (`key`, value, created_at) VALUES
  ('SPEED_LIMIT_KMPH', '30', UTC_TIMESTAMP()),
  ('GST_PERCENT', '18', UTC_TIMESTAMP()),
  ('PLAZA_NAME', 'TollVision Smart Plaza - NH48', UTC_TIMESTAMP()),
  ('OVERSPEED_BASE_FINE', '500', UTC_TIMESTAMP()),
  ('OVERSPEED_PER_KMPH', '100', UTC_TIMESTAMP()),
  ('OVERSPEED_FINE_CAP', '5000', UTC_TIMESTAMP()),
  ('LOW_BALANCE_THRESHOLD', '200', UTC_TIMESTAMP()),
  ('CURRENCY', 'INR', UTC_TIMESTAMP());

INSERT INTO vehicles (vehicle_number, owner_name, owner_phone, owner_email, vehicle_type_id, model, manufacturer, color, rc_number, fastag_id, fastag_balance, insurance_number, insurance_expiry, registration_date, is_blacklisted, is_stolen, created_at, updated_at) VALUES
  ('MH12AB1234', 'Aarav Patil', '+919822011111', 'aarav.patil@example.com', (SELECT id FROM vehicle_types WHERE code='CAR'), 'City', 'Honda', 'White', 'RCMH12AB1234', 'FT34161000', 1850.00, 'INS2026000', DATE_ADD(CURDATE(), INTERVAL 200 DAY), '2019-01-01', 0, 0, UTC_TIMESTAMP(), UTC_TIMESTAMP()),
  ('MH14CD5678', 'Sneha Kulkarni', '+919822022222', 'sneha.k@example.com', (SELECT id FROM vehicle_types WHERE code='SUV'), 'XUV700', 'Mahindra', 'Black', 'RCMH14CD5678', 'FT34161001', 3200.00, 'INS2026001', DATE_ADD(CURDATE(), INTERVAL 210 DAY), '2020-02-02', 0, 0, UTC_TIMESTAMP(), UTC_TIMESTAMP()),
  ('KA05MN4321', 'Rahul Nair', '+919845033333', 'rahul.nair@example.com', (SELECT id FROM vehicle_types WHERE code='CAR'), 'Baleno', 'Maruti Suzuki', 'Blue', 'RCKA05MN4321', 'FT34161002', 60.00, 'INS2026002', DATE_ADD(CURDATE(), INTERVAL 220 DAY), '2021-03-03', 0, 0, UTC_TIMESTAMP(), UTC_TIMESTAMP()),
  ('DL3CAF9090', 'Vikram Singh', '+919811044444', 'vikram.singh@example.com', (SELECT id FROM vehicle_types WHERE code='TRUCK'), 'Signa 4825', 'Tata Motors', 'Yellow', 'RCDL3CAF9090', 'FT34161003', 9500.00, 'INS2026003', DATE_ADD(CURDATE(), INTERVAL 230 DAY), '2022-04-04', 0, 0, UTC_TIMESTAMP(), UTC_TIMESTAMP()),
  ('GJ01BX7777', 'Hetal Shah', '+919825055555', 'hetal.shah@example.com', (SELECT id FROM vehicle_types WHERE code='BUS'), 'Viking', 'Ashok Leyland', 'Red', 'RCGJ01BX7777', 'FT34161004', 5400.00, 'INS2026004', DATE_ADD(CURDATE(), INTERVAL 240 DAY), '2023-05-05', 0, 0, UTC_TIMESTAMP(), UTC_TIMESTAMP()),
  ('MH01ZZ0001', 'Unknown Holder', '+919800099999', NULL, (SELECT id FROM vehicle_types WHERE code='CAR'), 'Swift', 'Maruti Suzuki', 'Grey', 'RCMH01ZZ0001', 'FT34161005', 700.00, 'INS2026005', DATE_ADD(CURDATE(), INTERVAL 250 DAY), '2024-06-06', 1, 0, UTC_TIMESTAMP(), UTC_TIMESTAMP()),
  ('UP16XY4545', 'Imran Qureshi', '+919839066666', 'imran.q@example.com', (SELECT id FROM vehicle_types WHERE code='SUV'), 'Creta', 'Hyundai', 'Silver', 'RCUP16XY4545', 'FT34161006', 1200.00, 'INS2026006', DATE_ADD(CURDATE(), INTERVAL 260 DAY), '2019-07-07', 0, 1, UTC_TIMESTAMP(), UTC_TIMESTAMP()),
  ('22BH1234AA', 'Ananya Iyer', '+919884077777', 'ananya.iyer@example.com', (SELECT id FROM vehicle_types WHERE code='CAR'), 'Nexon EV', 'Tata Motors', 'Teal', 'RC22BH1234AA', 'FT34161007', 2500.00, 'INS2026007', DATE_ADD(CURDATE(), INTERVAL 270 DAY), '2020-08-08', 0, 0, UTC_TIMESTAMP(), UTC_TIMESTAMP()),
  ('MH12RT2468', 'Ganesh Jadhav', '+919822088888', NULL, (SELECT id FROM vehicle_types WHERE code='AUTO_RICKSHAW'), 'RE Compact', 'Bajaj', 'Green', 'RCMH12RT2468', 'FT34161008', 150.00, 'INS2026008', DATE_ADD(CURDATE(), INTERVAL 280 DAY), '2021-09-09', 0, 0, UTC_TIMESTAMP(), UTC_TIMESTAMP()),
  ('MH12KP1357', 'Pooja Deshmukh', '+919822099999', 'pooja.d@example.com', (SELECT id FROM vehicle_types WHERE code='BIKE'), 'Activa 6G', 'Honda', 'Red', 'RCMH12KP1357', 'FT34161009', 300.00, 'INS2026009', DATE_ADD(CURDATE(), INTERVAL 290 DAY), '2022-10-10', 0, 0, UTC_TIMESTAMP(), UTC_TIMESTAMP()),
  ('MH12EM0108', 'PMC Ambulance Services', '+919822000108', 'ems@pmc.gov.in', (SELECT id FROM vehicle_types WHERE code='EMERGENCY'), 'Traveller Ambulance', 'Force Motors', 'White', 'RCMH12EM0108', 'FT34161010', 1000.00, 'INS2026010', DATE_ADD(CURDATE(), INTERVAL 300 DAY), '2023-11-11', 0, 0, UTC_TIMESTAMP(), UTC_TIMESTAMP());

INSERT INTO wallets (vehicle_id, balance, updated_at, created_at) VALUES
  ((SELECT id FROM vehicles WHERE vehicle_number='MH12AB1234'), 500.00, UTC_TIMESTAMP(), UTC_TIMESTAMP()),
  ((SELECT id FROM vehicles WHERE vehicle_number='MH14CD5678'), 1000.00, UTC_TIMESTAMP(), UTC_TIMESTAMP()),
  ((SELECT id FROM vehicles WHERE vehicle_number='KA05MN4321'), 40.00, UTC_TIMESTAMP(), UTC_TIMESTAMP()),
  ((SELECT id FROM vehicles WHERE vehicle_number='DL3CAF9090'), 2000.00, UTC_TIMESTAMP(), UTC_TIMESTAMP()),
  ((SELECT id FROM vehicles WHERE vehicle_number='GJ01BX7777'), 800.00, UTC_TIMESTAMP(), UTC_TIMESTAMP()),
  ((SELECT id FROM vehicles WHERE vehicle_number='MH01ZZ0001'), 0.00, UTC_TIMESTAMP(), UTC_TIMESTAMP()),
  ((SELECT id FROM vehicles WHERE vehicle_number='UP16XY4545'), 300.00, UTC_TIMESTAMP(), UTC_TIMESTAMP()),
  ((SELECT id FROM vehicles WHERE vehicle_number='22BH1234AA'), 750.00, UTC_TIMESTAMP(), UTC_TIMESTAMP()),
  ((SELECT id FROM vehicles WHERE vehicle_number='MH12RT2468'), 80.00, UTC_TIMESTAMP(), UTC_TIMESTAMP()),
  ((SELECT id FROM vehicles WHERE vehicle_number='MH12KP1357'), 100.00, UTC_TIMESTAMP(), UTC_TIMESTAMP()),
  ((SELECT id FROM vehicles WHERE vehicle_number='MH12EM0108'), 0.00, UTC_TIMESTAMP(), UTC_TIMESTAMP());
