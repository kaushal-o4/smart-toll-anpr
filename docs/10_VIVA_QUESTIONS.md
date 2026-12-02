# Viva Questions and Answers

90 questions grouped by topic. Answers are kept short enough to say aloud in 20–40 seconds.

---

## A. Project Basics

**1. What is your project in one sentence?**
A barrier-free toll plaza system where a camera reads the number plate, classifies the vehicle and measures its speed using AI, and the backend automatically deducts toll, fines overspeeding and flags suspicious vehicles, all shown on a real-time dashboard.

**2. What does "barrier-free" mean?**
There's no boom barrier — vehicles keep moving and are charged automatically. Internationally it's called Multi-Lane Free Flow (MLFF) tolling.

**3. FASTag already exists. Why is your project needed?**
FASTag still uses a barrier, so vehicles slow down and queue; tag-read failures and blacklisted tags block lanes. The plate is a mandatory identifier on every vehicle, so ANPR can work even when the tag is missing or damaged, and the same camera also enforces speed and detects stolen/cloned plates.

**4. What are the main modules?**
AI module (detection, tracking, OCR, speed), backend (toll engine, fines, wallet, reports, notifications, auth), database, and React frontend.

**5. Who are the users?**
Admin (full control, tariffs, users, settings, waiving fines, audit logs) and Operator (monitoring, settling pending payments, recharges, fines, reports). The AI module is a system actor that posts events with an API key.

**6. What happens step by step when a car passes?**
Camera frame → YOLOv8 detects car → tracker gives it an ID → it crosses line 1 and line 2 so speed is computed → plate is cropped and read by EasyOCR → corrected and validated → event sent to backend → backend finds vehicle, computes toll + GST + fine, deducts from FASTag or wallet, stores the transaction, raises violations/notifications, and pushes it to the dashboard over WebSocket.

**7. What is the toll calculation?**
total = toll(vehicle type) + 18 % GST on toll + overspeed fine if any. E.g. car: 65 + 11.70 = ₹76.70.

**8. What is the fine formula?**
₹500 base + ₹100 for every km/h above the limit, capped at ₹5 000. At 40 km/h in a 30 zone: 500 + 1000 = ₹1 500.

**9. What if the balance is insufficient?**
We try FASTag first, then the wallet. If both are insufficient the transaction is saved as PENDING and a notification is raised; an operator can later settle it by cash or UPI. We never lose the record of a pass.

**10. What if the vehicle isn't registered in your database?** (And if the plate can't be read?)
A PENDING transaction is created with owner "UNKNOWN" and an alert is raised — in reality the owner would be traced through VAHAN. If the plate fails validation, no transaction is created; an "Unreadable number plate" notification asks staff to review it manually.

**11. What is simulation mode and isn't it cheating?**
It generates realistic events (Indian plates, classes, speeds) when deep-learning libraries or video aren't available, so the full system can be demonstrated. It's clearly reported in `/health` as `ai_mode: simulation`. It tests the backend, database and UI logic; CV accuracy is evaluated separately on real data with the real pipeline.

**12. What is novel in your project?**
Integration: tolling, speed enforcement, fraud detection (blacklist, stolen, cloned plate) and analytics on a single camera with an open-source stack, plus Indian-format OCR correction and a simulation mode for reproducible demos.

---

## B. AI / Computer Vision

**13. What is computer vision?**
The field of making computers extract meaningful information from images and video — here, vehicles, plates and motion.

**14. What is a CNN?**
A neural network using convolution filters that slide over the image to learn local patterns (edges → shapes → objects), with weight sharing so it needs far fewer parameters than a fully-connected network.

**15. Difference between classification, detection and segmentation?**
Classification: what's in the image. Detection: what and where (bounding boxes). Segmentation: which pixels belong to which object.

**16. What is IoU?**
Intersection over Union = overlap area ÷ union area of two boxes. Used to judge if a predicted box matches ground truth (typically IoU ≥ 0.5) and in NMS.

**17. What is Non-Maximum Suppression?**
When several boxes detect the same object, NMS keeps the highest-confidence box and removes others overlapping it above an IoU threshold.

**18. Define precision and recall for your detector.**
Precision = of all boxes we predicted, how many were real vehicles. Recall = of all real vehicles, how many we found. For tolling, recall matters (a missed vehicle is lost revenue); for fines, precision matters (no wrong penalties).

**19. What is mAP?**
Mean of Average Precision (area under the precision-recall curve) across classes. mAP@0.5 uses IoU 0.5; mAP@0.5:0.95 averages over IoU thresholds 0.5–0.95, a stricter COCO metric.

**20. What is transfer learning and did you use it?**
Using a model pre-trained on a large dataset and reusing/fine-tuning it. We use YOLOv8 pre-trained on COCO directly; fine-tuning on Indian data is future scope.

**21. What dataset was the model trained on?**
COCO — 80 classes including car, motorcycle, bus and truck.

**22. How do you detect SUVs and auto-rickshaws when COCO doesn't have them?**
Heuristics on box geometry relative to the frame: large or boxy (height/width ≥ 0.85) cars are SUVs; small, tall-and-narrow cars or wide "motorcycle" boxes are auto-rickshaws; strong red/blue beacon colours on top indicate emergency vehicles.

**23. What are the major challenges of ANPR in India?**
Non-standard fonts and decorations, two-line plates, dirty/damaged plates, varied lighting, motion blur, heavy mixed traffic and occlusion.

**24. Why not just use RFID?**
RFID needs a working tag on every vehicle; plates are universal. The ideal is fusion: RFID for primary identification, ANPR to verify and catch mismatches (tag swapping/cloning).

---

## C. YOLO

**25. What does YOLO stand for and what's the key idea?**
"You Only Look Once" — detection is done in a single forward pass of one network, predicting boxes and classes together, which makes it real-time.

**26. One-stage vs two-stage detectors?**
Two-stage (Faster R-CNN) first proposes regions then classifies them — accurate but slower. One-stage (YOLO, SSD) predicts directly — faster, now comparably accurate.

**27. Explain YOLOv8's architecture.**
Backbone (CSP-Darknet with C2f blocks + SPPF) extracts features; neck (PAN-FPN) fuses multi-scale features; anchor-free decoupled head predicts class scores and boxes at three scales; NMS cleans up.

**28. What is "anchor-free"?**
Older YOLOs predicted offsets relative to predefined anchor boxes that had to be tuned. YOLOv8 predicts the object's centre and distances to box edges directly — simpler and generalises better to new shapes.

**29. Why three output scales?**
Small objects (bikes far away) are detected on high-resolution feature maps, large ones (trucks) on low-resolution, deeper maps.

**30. Which YOLOv8 variant and why?**
YOLOv8n (nano, about 3 M parameters) — fastest, runs on CPU; we can switch to v8s/m with a GPU for better accuracy.

**31. What confidence threshold do you use?**
0.35 for vehicles and NMS IoU 0.45, configurable in `AIConfig`. Lower threshold raises recall but adds false positives.

**32. How would you train YOLOv8 on your own data?**
Annotate images in YOLO format, write a `data.yaml` with class names and paths, then `yolo train model=yolov8n.pt data=data.yaml epochs=100 imgsz=640`, and validate with `yolo val`.

**33. What loss functions does YOLOv8 use?**
Binary cross-entropy for classification, and CIoU plus Distribution Focal Loss for box regression.

---

## D. OCR and Plate Processing

**34. How does EasyOCR work?**
Two stages: CRAFT detects text regions using character-region and affinity heatmaps; a CRNN (CNN + BiLSTM) with CTC decoding recognises the character sequence.

**35. What is CTC?**
Connectionist Temporal Classification — a loss/decoding method that lets a sequence model output text without knowing where each character is in the image, by allowing blanks and collapsing repeats.

**36. Why preprocess before OCR?**
To improve contrast and remove noise: upscale small crops, grayscale, bilateral filter (denoise but keep edges), CLAHE (local contrast for shadows/glare) and Otsu threshold.

**37. What is CLAHE?**
Contrast Limited Adaptive Histogram Equalisation — equalises contrast in small tiles with a clip limit so noise isn't over-amplified; good for uneven lighting.

**38. How do you localise the plate?**
Optional plate-detector model; otherwise classical CV on the vehicle crop — edges, morphology, contours filtered by aspect ratio 2–6 and size, scored by position and shape.

**39. How do you correct OCR mistakes?**
The Indian format has fixed letter and digit positions (state letters, district digits, series letters, 4-digit number). In a digit slot we convert O→0, I→1, S→5, B→8; in a letter slot the reverse.

**40. What's the plate regex?**
`^[A-Z]{2}[0-9]{1,2}[A-Z]{0,3}[0-9]{4}$`, and for Bharat series `^[0-9]{2}BH[0-9]{4}[A-Z]{1,2}$`.

**41. What is a BH-series plate?**
Bharat series introduced in 2021 for transferable-job holders: year of registration, "BH", four digits, then letters — e.g. 22BH1234AB.

**42. What does your OCR evaluation show?**
On 1 000 synthetic noisy plates, exact match rose from 48.9 % (cleaned only) to 100 % after positional correction. That's simulated noise of the type we correct; real OCR accuracy must be measured on real images, which we've set up with `ai_module.evaluate`.

**43. How do you handle a misread in one frame?**
We read the plate across several frames of the same track and take a confidence-weighted vote, so a single bad frame doesn't decide the result. The backend also re-validates.

**44. Character accuracy vs plate accuracy?**
Character accuracy gives partial credit (1 − edit distance / length). Plate accuracy is exact match — what matters for billing, since one wrong character charges the wrong person.

---

## E. Tracking and Speed

**45. Why tracking?**
Detection is per-frame. To compute speed and to charge once per vehicle, we need the same ID for the same vehicle across frames.

**46. How does your tracker work?**
For each existing track and new detection we compute a cost: 1 − IoU if overlap ≥ 0.3, else centroid distance if within 80 px. Lowest-cost pairs are matched greedily; unmatched detections become new tracks; tracks unseen for 15 frames are deleted.

**47. How is speed calculated?**
Two virtual lines a measured distance d apart on the road. We record when the vehicle crosses each: v = d / (t₂ − t₁) × 3.6 km/h.

**48. Solve: d = 10 m, Δt = 0.9 s.**
10 / 0.9 = 11.11 m/s × 3.6 = 40 km/h. With limit 30, fine = 500 + 100 × 10 = ₹1 500.

**49. Why multiply by 3.6?**
1 m/s = 3600 m / 1000 per hour = 3.6 km/h.

**50. Where do timestamps come from?**
For video files, frame index ÷ FPS (exact regardless of processing speed); for live cameras, the capture clock.

**51. What limits speed accuracy?**
Frame-rate quantisation (1 frame = 33 ms at 30 fps ≈ 3.7 % error for Δt = 0.9 s), calibration of d, box jitter, perspective and tracking errors. We interpolate the crossing time between frames to reduce quantisation error.

**52. How do you calibrate?**
Measure d on the road, mark the lines in the image, then drive a test vehicle at known GPS speeds and compute a correction factor if there's a consistent bias.

**53. Why not radar?**
Radar costs extra hardware and doesn't identify the vehicle by itself. Our camera method needs no extra hardware; radar could be fused later for legal-grade enforcement.

**54. Is your speed measurement legally valid for challans?**
Not as-is; enforcement equipment must be type-approved and calibrated. Ours is a prototype; for real use we'd add certified calibration and a tolerance margin.

---

## F. Backend / FastAPI

**55. Why FastAPI?**
High performance (async, Starlette/Uvicorn), automatic Swagger docs, Pydantic validation, dependency injection for auth, native WebSocket support.

**56. What is ASGI and Uvicorn?**
ASGI is the async successor to WSGI for Python web servers, supporting WebSockets and concurrency. Uvicorn is an ASGI server that runs the FastAPI app.

**57. What is Pydantic used for?**
Defining request/response schemas; it validates types and constraints automatically and returns 422 for bad input.

**58. Explain your layered backend.**
Routes handle HTTP; services hold business logic (toll, fines, wallet); repositories do database queries; models are ORM classes. Separation makes testing and changes easier.

**59. What is dependency injection in FastAPI?**
Functions declared with `Depends()` — e.g. `get_db` gives a DB session, `get_current_user` decodes the JWT, `require_admin` checks the role — FastAPI resolves them per request.

**60. How does real-time notification work?**
Clients connect to `/api/v1/ws/notifications?token=…`. A connection manager keeps active sockets; when a transaction or violation is created the service broadcasts JSON to all of them.

**61. Why WebSocket and not polling?**
Lower latency (instant push) and less load than every client asking every few seconds.

**62. How are PDFs and Excel reports generated?**
reportlab for PDFs (tables, QR codes), openpyxl for Excel, Python csv for CSV; files are saved and recorded in the `reports` table for later download.

**63. How does prediction work?**
Linear regression on daily revenue plus a weekday seasonal adjustment, with a confidence band from residual standard deviation, using numpy/pandas.

**64. How does the AI module authenticate?**
With an `X-API-Key` header holding a shared secret from the environment; humans use JWT.

---

## G. Security and JWT

**65. What is JWT?**
JSON Web Token: header.payload.signature, Base64URL-encoded. The payload holds claims (user id, role, expiry); the signature (HS256 with a secret key) proves it wasn't tampered with.

**66. Is the JWT payload encrypted?**
No, only signed — anyone can decode it, so we never put secrets in it.

**67. Why access + refresh tokens?**
Short-lived access tokens limit damage if stolen; the refresh token gets a new one without re-login.

**68. How are passwords stored?**
bcrypt hashes with salt — slow by design to resist brute force; never plain text.

**69. How do you prevent SQL injection?**
All queries go through SQLAlchemy ORM with bound parameters; no string-concatenated SQL.

**70. How do you prevent brute-force login?**
Rate limit 5 attempts/min/IP returning 429, generic error messages, and logging of failed attempts.

**71. What is CORS?**
A browser rule blocking cross-origin requests unless the server allows them; we allow only configured frontend origins.

**72. How is role-based access enforced?**
Route dependencies check `user.role`; operators get 403 for admin endpoints, and the frontend hides admin pages as well — but the backend check is what matters.

**73. Why log out if JWT is stateless?**
The client discards the token and we audit-log the logout; to revoke tokens server-side we'd add a denylist (future scope).

---

## H. Database / SQL

**74. Why MySQL? Why SQLite fallback?**
MySQL is a reliable, widely used RDBMS with transactions (InnoDB). SQLite needs no server, so anyone can run the project instantly; SQLAlchemy makes both work with the same code.

**75. How many tables? Name them.**
12: users, vehicle_types, vehicles, wallets, wallet_transactions, cameras, transactions, violations, notifications, logs, reports, settings.

**76. Is the database normalised?**
Yes, to 3NF — e.g. tariffs live in vehicle_types, not repeated per vehicle. We deliberately snapshot plate/owner in transactions because unregistered vehicles have no vehicle_id and receipts must reflect history.

**77. Why DECIMAL for money?**
Float has binary rounding errors (0.1 + 0.2 ≠ 0.3); DECIMAL is exact.

**78. What indexes did you add and why?**
Unique on vehicle_number (looked up on every pass), created_at on transactions/violations/logs (date filters and charts), status + created_at for pending counts.

**79. How do you ensure the deduction and transaction save happen together?**
Within one database transaction — commit both or roll back both (atomicity in ACID).

**80. What is ACID?**
Atomicity, Consistency, Isolation, Durability — guarantees that transactions are all-or-nothing, keep data valid, don't interfere, and survive crashes.

**81. Write a query for today's revenue.**
`SELECT SUM(total_amount) FROM transactions WHERE status='SUCCESS' AND created_at >= CURDATE();`

**82. What relation is vehicle–wallet?**
One-to-one, enforced by a UNIQUE foreign key `wallets.vehicle_id`.

---

## I. Frontend / React

**83. Why React and Vite?**
React's component model suits a dashboard with reusable tables, cards and charts. Vite gives very fast dev server and optimised builds.

**84. What is React Query used for?**
Fetching, caching and refreshing server data, with loading/error states and invalidation after mutations, so we don't hand-write that logic.

**85. How is the token attached to requests?**
An Axios interceptor adds `Authorization: Bearer <token>`; on 401 it logs the user out.

**86. How are charts drawn?**
Recharts — line chart for revenue, bar chart for hourly traffic, pie for vehicle distribution, plus a heat-map grid.

**87. What is Tailwind CSS?**
A utility-first CSS framework — styling by composing small classes in markup, which keeps design consistent and the CSS bundle small.

---

## J. Deployment

**88. How do you deploy?**
Docker Compose with MySQL, backend and an nginx container serving the React build and proxying `/api`; or Render with the backend as a web service, frontend as a static site, and an external MySQL like Aiven.

**89. What is Docker and why use it?**
Containers package the app with its dependencies so it runs identically everywhere; Compose starts the whole multi-service stack with one command.

**90. What would you change for production?**
Strong secrets, HTTPS, strict CORS, disable demo users, backups, monitoring, Redis for WebSocket and rate limits across multiple workers, and storing media in object storage.

---

## K. Tricky Examiner Questions

**91. Two vehicles have the same plate. What does your system do?**
If the same plate appears at two different lanes within 10 seconds, or the detected class doesn't match the registered class (e.g. a "car" plate on a truck), we raise a DUPLICATE_PLATE violation — a likely cloned plate.

**92. A bike is exempt; can a car owner put a bike's plate to avoid toll?**
The class mismatch check catches it: registration says BIKE but detection says car → DUPLICATE_PLATE violation and alert.

**93. What if OCR reads the plate wrong and you charge someone else?**
Mitigated by voting across frames, format validation and confidence thresholds; low-confidence or invalid reads go to PENDING for manual review instead of charging. Evidence images are stored, and admins can waive fines. RFID fusion would further reduce this.

**94. What happens at night or in fog?**
Accuracy drops; deployment needs IR illumination and WDR cameras. It's listed as a limitation and to be measured separately in results.

**95. How many vehicles per second can you handle?**
Backend: hundreds of events per second are feasible (target p95 < 300 ms per event); AI throughput depends on hardware — YOLOv8n is real-time on a GPU, a few FPS on CPU. We give a Locust load-test plan to measure it.

**96. What if the internet/server is down?**
The AI client retries with backoff and keeps an offline queue (optionally on disk), flushing when the backend returns.

**97. Why didn't you use a cloud OCR API like Google Vision?**
Cost per call, latency, internet dependence at plazas and privacy of plate data; open-source on-premise OCR avoids these.

**98. Your speed is 30.4 km/h in a 30 zone — is that fair to fine?**
Our backend rounds the excess up to whole km/h, so it's 1 km/h over → ₹600, LOW severity. In practice a tolerance margin is fairer given measurement error; making a tolerance configurable is in future scope.

**99. Is storing plate images legal?**
It's personal data under the DPDP Act 2023 — it needs a lawful purpose (toll and enforcement), limited retention, access control and audit logs, which our design supports.

**100. What did you personally learn?**
End-to-end system integration — deep learning in practice, API design with contracts, database design, security, real-time web apps and deployment — and that post-processing domain knowledge (Indian plate format) matters as much as the model.
