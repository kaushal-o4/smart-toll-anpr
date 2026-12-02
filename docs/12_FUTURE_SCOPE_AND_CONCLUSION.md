# Future Scope and Conclusion

## 1. Future Scope

### 1.1 Computer vision
| Enhancement | Description | Expected benefit |
|---|---|---|
| Fine-tuned Indian detector | Train YOLOv8/YOLO11 on Indian traffic data (e.g. IDD — India Driving Dataset, plus own plaza footage) with explicit classes: auto-rickshaw, e-rickshaw, tractor, ambulance, mini-truck, SUV | Replaces geometric heuristics with learned classification |
| Dedicated plate detector | Train a YOLO model for Indian single- and two-line plates | Higher plate recall at oblique angles |
| Better OCR | Fine-tune the EasyOCR recogniser or use transformer OCR (e.g. TrOCR / PARSeq) on Indian plate fonts | Higher exact-match accuracy |
| Super-resolution & deblurring | Apply image restoration to small/motion-blurred plates | Better reading at speed and distance |
| Robust tracking | ByteTrack / BoT-SORT with Kalman filter and appearance features | Fewer ID switches in dense traffic |
| Homography-based speed | Calibrate image-to-road mapping from 4 known points | Accurate speed across all lanes and positions, multi-lane free flow |
| Night/adverse weather | IR cameras, low-light enhancement, weather-specific evaluation | All-weather operation |
| Vehicle make/model/colour recognition | Compare with VAHAN registration | Stronger cloned-plate detection |
| Edge AI | TensorRT-optimised models on NVIDIA Jetson at the gantry | Real-time at low power, less bandwidth |

### 1.2 Integration
- **NETC / FASTag fusion** — read RFID and plate together; flag tag–plate mismatches (tag swapping).
- **Real payment rails** — UPI AutoPay / NETC acquirer integration instead of simulated wallet.
- **VAHAN / e-challan integration** — auto-fetch owner details, issue legally valid challans via the national e-challan system.
- **Real SMS / e-mail / WhatsApp** gateways for receipts and dues.
- **Police watch-list API** for stolen vehicles in real time.
- **GNSS-based distance tolling** — charge by distance actually travelled, which the Government has indicated as a future direction.

### 1.3 Platform & scalability
- Redis pub/sub for WebSocket fan-out and distributed rate limiting; multiple API workers behind a load balancer.
- Message queue (Kafka / RabbitMQ) between cameras and backend for burst handling and replay.
- Object storage (S3-compatible) for evidence images with lifecycle-based retention.
- Time-series / OLAP store for long-term analytics; better forecasting (Prophet/LSTM, holiday effects).
- Multi-plaza, multi-tenant support with a central dashboard.
- Token revocation list, 2FA for admins, field-level encryption of personal data.

### 1.4 User-facing
- Mobile app for vehicle owners: balance, passes, receipts, fine payment, dispute raising.
- Public dispute workflow with evidence viewing.
- Multilingual UI (Hindi and regional languages).
- Accessibility (WCAG) audit.

### 1.5 Research directions
- Measuring and publishing a benchmark of Indian plate recognition at toll speeds.
- Privacy-preserving ANPR (on-edge hashing of plates; storing images only for violations).
- Federated learning across plazas without sharing raw images.

## 2. Conclusion

TollVision demonstrates that barrier-free toll collection and speed enforcement can be built as a single, coherent, open-source system:

1. **Perception** — YOLOv8 detects and (with heuristics) classifies vehicles; a contour/YOLO plate localiser and EasyOCR read plates; positional OCR-confusion correction and Indian-format validation (including BH series) turn noisy text into reliable identifiers; an IoU/centroid tracker and the two-virtual-line method (v = d/Δt × 3.6) estimate speed.
2. **Business logic** — a FastAPI toll engine applies tariffs, 18 % GST, FASTag → wallet → pending deduction, overspeed fines with a cap, and detection of blacklisted, stolen, duplicate and unregistered vehicles, atomically and with a full audit trail.
3. **Management** — a secure (JWT, RBAC, rate-limited) React dashboard provides live camera views, real-time WebSocket alerts, CRUD for vehicles/cameras/users, receipts with QR codes, reports in PDF/Excel/CSV, analytics and forecasting.
4. **Engineering** — a binding contract enabled parallel development; a normalised MySQL schema with SQLite fallback, Docker/Render deployment and automated tests make it reproducible; simulation mode makes it demonstrable on any machine.

The main remaining work is empirical: measuring detection, OCR and speed accuracy on real plaza video under varied conditions, and integrating with national payment and enforcement systems. With those steps, the approach can reduce congestion and fuel waste at plazas, increase toll-revenue transparency and improve road safety.
