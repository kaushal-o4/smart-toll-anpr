"""Static reference data shared by the Python seeder and database/seed.sql.

Keeping it in one place guarantees the SQL seed and the startup seeder agree.
"""
from __future__ import annotations

USERS = [
    # username, password, full name, email, role, phone
    ("admin", "Admin@123", "System Administrator", "admin@tollvision.in", "ADMIN", "+919800000001"),
    ("operator", "Operator@123", "Ravi Kumar", "operator@tollvision.in", "OPERATOR", "+919800000002"),
    ("priya", "Operator@123", "Priya Sharma", "priya.sharma@tollvision.in", "OPERATOR", "+919800000003"),
]

VEHICLE_TYPES = [
    # code, name, toll, exempt
    ("CAR", "Car / Jeep / Van", 65, False),
    ("SUV", "SUV", 95, False),
    ("AUTO_RICKSHAW", "Auto Rickshaw", 35, False),
    ("BUS", "Bus", 220, False),
    ("TRUCK", "Truck", 330, False),
    ("BIKE", "Two Wheeler", 0, True),
    ("EMERGENCY", "Emergency Vehicle", 0, True),
]

CAMERAS = [
    # code, name, location, lane, status, fps, resolution
    ("CAM-01", "Entry Lane 1", "NH48 Smart Plaza - Northbound", "L1", "ONLINE", 30, "1920x1080"),
    ("CAM-02", "Entry Lane 2", "NH48 Smart Plaza - Northbound", "L2", "ONLINE", 30, "1920x1080"),
    ("CAM-03", "Speed Zone A", "NH48 km 112 - Speed enforcement gantry", "SZ-A", "ONLINE", 60, "2560x1440"),
    ("CAM-04", "Exit Lane", "NH48 Smart Plaza - Southbound exit", "L3", "OFFLINE", 25, "1280x720"),
]

SETTINGS = {
    "SPEED_LIMIT_KMPH": "30",
    "GST_PERCENT": "18",
    "PLAZA_NAME": "TollVision Smart Plaza - NH48",
    "OVERSPEED_BASE_FINE": "500",
    "OVERSPEED_PER_KMPH": "100",
    "OVERSPEED_FINE_CAP": "5000",
    "LOW_BALANCE_THRESHOLD": "200",
    "CURRENCY": "INR",
}

# Hand-written vehicles that also appear in seed.sql (the rest are generated).
FIXED_VEHICLES = [
    # number, owner, phone, email, type, model, maker, color, fastag_bal, wallet_bal, blacklisted, stolen
    ("MH12AB1234", "Aarav Patil", "+919822011111", "aarav.patil@example.com", "CAR", "City", "Honda", "White", 1850, 500, False, False),
    ("MH14CD5678", "Sneha Kulkarni", "+919822022222", "sneha.k@example.com", "SUV", "XUV700", "Mahindra", "Black", 3200, 1000, False, False),
    ("KA05MN4321", "Rahul Nair", "+919845033333", "rahul.nair@example.com", "CAR", "Baleno", "Maruti Suzuki", "Blue", 60, 40, False, False),
    ("DL3CAF9090", "Vikram Singh", "+919811044444", "vikram.singh@example.com", "TRUCK", "Signa 4825", "Tata Motors", "Yellow", 9500, 2000, False, False),
    ("GJ01BX7777", "Hetal Shah", "+919825055555", "hetal.shah@example.com", "BUS", "Viking", "Ashok Leyland", "Red", 5400, 800, False, False),
    ("MH01ZZ0001", "Unknown Holder", "+919800099999", None, "CAR", "Swift", "Maruti Suzuki", "Grey", 700, 0, True, False),
    ("UP16XY4545", "Imran Qureshi", "+919839066666", "imran.q@example.com", "SUV", "Creta", "Hyundai", "Silver", 1200, 300, False, True),
    ("22BH1234AA", "Ananya Iyer", "+919884077777", "ananya.iyer@example.com", "CAR", "Nexon EV", "Tata Motors", "Teal", 2500, 750, False, False),
    ("MH12RT2468", "Ganesh Jadhav", "+919822088888", None, "AUTO_RICKSHAW", "RE Compact", "Bajaj", "Green", 150, 80, False, False),
    ("MH12KP1357", "Pooja Deshmukh", "+919822099999", "pooja.d@example.com", "BIKE", "Activa 6G", "Honda", "Red", 300, 100, False, False),
    ("MH12EM0108", "PMC Ambulance Services", "+919822000108", "ems@pmc.gov.in", "EMERGENCY", "Traveller Ambulance", "Force Motors", "White", 1000, 0, False, False),
]
