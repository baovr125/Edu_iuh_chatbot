# Auth Service

Dịch vụ **định danh và xác thực** của hệ thống: đăng ký, đăng nhập, cấp và làm mới JWT, thu hồi token, quản lý hồ sơ và cài đặt người dùng. Chạy tại cổng `8001` trong Docker, **không publish cổng ra máy chủ** — mọi truy cập từ ngoài đi qua [Kong](../../gateway/README.md).

## 1. Vấn đề dịch vụ giải quyết

- Các service nghiệp vụ (chatbot, dịch, flashcard) cần biết "ai đang gọi" mà **không phải gọi ngược** auth-service ở mỗi request → dùng JWT ký bằng HS256, mỗi service tự kiểm chữ ký.
- Có hai nhóm người dùng: **sinh viên/giảng viên IUH** (email `@student.iuh.edu.vn` hoặc `@iuh.edu.vn`, có Khoa và Ngành) và **người dùng công cộng**; vai trò `admin` do quản trị gán thủ công trong DB.
- Cần chống dò mật khẩu, không lộ tài khoản có tồn tại hay không, không tin dữ liệu danh tính do client tự khai báo, và **fail-closed** khi cấu hình bảo mật thiếu/yếu.

## 2. Kiến trúc

```mermaid
flowchart LR
    C[Client] --> K[Kong :8000]
    K -->|/api/v1/auth/*| M[main.py<br/>middleware + exception handlers]
    M --> R[routers/auth.py<br/>HTTP + dependency get_current_user]
    R --> S[services/auth_service.py<br/>nghiệp vụ]
    R --> SC[schemas/auth.py<br/>validate + chính sách mật khẩu]
    S --> T[utils/throttle.py<br/>chống dò mật khẩu in-memory]
    S --> DB[(Supabase: bảng users<br/>khóa service-role)]
    CFG[config.py<br/>fail-fast cấu hình] -.-> S
    CFG -.-> M
```

```text
services/auth_service/
├── app/
│   ├── main.py            # FastAPI app, request-id middleware, handler lỗi thống nhất {ok:false,error:{...}}
│   ├── config.py          # đọc env, validate_config() ở sự kiện startup
│   ├── routers/auth.py    # 9 endpoint + get_client_ip + require_token + get_current_user
│   ├── schemas/auth.py    # Pydantic: Register/Login/ChangePassword/UpdateProfile/UpdateSettings + check_password_policy
│   ├── services/auth_service.py  # băm/kiểm mật khẩu, phát hành/giải mã JWT, truy cập Supabase
│   └── utils/             # logger (request_id), throttle
├── tests/                 # unit/ + integration/ + fixtures/fake_supabase.py
├── Dockerfile, requirements.txt, requirements.lock, requirements-dev.txt, pytest.ini
```

Các handler là hàm đồng bộ (`def`), FastAPI chạy chúng trong threadpool nên bcrypt và lời gọi Supabase đồng bộ không chặn event loop.

## 3. API

Tiền tố `/api/v1/auth` (còn có `/api/auth`, ẩn khỏi OpenAPI). Mọi phản hồi dùng envelope `{"ok": bool, "data"|"error": ...}`.

| Method | Path | Xác thực | Mô tả |
|---|---|---|---|
| POST | `/register` | Không | Đăng ký `student`/`public`; trả `token` và `user`. HTTP 201. |
| POST | `/login` | Không | `account` là email hoặc MSSV 8 chữ số. Trả `token`, `user`. |
| POST | `/refresh` | Bearer (còn hạn) | Cấp token mới; `role` đọc lại từ DB. |
| POST | `/logout` | Bearer | Tăng `token_version` để thu hồi mọi token đã cấp; trả `{revoked: bool}`. |
| GET | `/me` | Bearer | Thông tin người dùng đọc lại từ DB mỗi lần. |
| PUT | `/profile` | Bearer | Chỉ các trường `fullName`, `phoneNumber`, `department`, `major`, `avatarUrl`. |
| POST | `/change-password` | Bearer | Bắt buộc mật khẩu hiện tại; thu hồi token cũ; trả token mới. |
| GET / PUT | `/settings` | Bearer | `theme`, `language`, `soundEnabled`, `academicAlerts`. |
| GET | `/health` | Không | `{ok, service, status}`. |

### 3.1. Mã lỗi

| HTTP | Khi nào |
|---|---|
| 400 | Dữ liệu không hợp lệ (kèm `error.field`, `error.details[]`); mật khẩu hiện tại sai khi đổi mật khẩu (cố ý dùng 400 để client không hiểu nhầm là hết phiên). |
| 401 | Sai tài khoản/mật khẩu; token thiếu, sai, hết hạn hoặc đã thu hồi (kèm `WWW-Authenticate: Bearer`). |
| 409 | Email hoặc MSSV đã tồn tại. |
| 429 | Bị khóa tạm do đăng nhập sai nhiều lần (`Retry-After`). |
| 503 | DB không khả dụng hoặc lỗi quyền; thông điệp chung, chi tiết chỉ ở log kèm `request_id`. |

Mọi phản hồi mang `X-Request-ID` (nhận từ Kong nếu hợp lệ, không thì tự sinh), `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`.

### 3.2. Quy tắc đăng ký

- Chỉ nhận `role` `student` hoặc `public`; mọi giá trị khác (kể cả `admin`) bị ép về `student`; service lặp lại ép này ở lớp thứ hai.
- **MSSV không do client gửi.** Nó được suy ra từ email dạng `<8 chữ số>@student.iuh.edu.vn`. Email giảng viên `@iuh.edu.vn` hoặc phần trước `@` không phải 8 chữ số thì không có MSSV.
- Với `student`: bắt buộc Khoa/Viện và Ngành (2–150 ký tự); với `public`: các trường này bị bỏ.
- Chính sách mật khẩu (`check_password_policy`): tối thiểu 8 ký tự, tối đa 72 byte (bcrypt chỉ dùng 72 byte đầu nên từ chối thay vì cắt âm thầm), có ít nhất một chữ cái và một chữ số, không nằm trong danh sách mật khẩu phổ biến, không trùng email/MSSV.

## 4. Cơ chế xác thực

### 4.1. JWT

- Thuật toán **cố định HS256** (không cấu hình được để tránh hạ cấp thuật toán), issuer `iuh-auth-service`.
- Claims: `sub` (user id), `role`, `tv` (token_version), `oiat` (thời điểm đăng nhập gốc), `iat`, `exp`, `iss`. Cố ý **không** đưa email/họ tên/MSSV vào token vì token có thể xuất hiện trong URL (SSE, `<audio>`).
- Giải mã bắt buộc `exp`, `iss`, `sub`.
- Thời hạn mặc định 60 phút (`ACCESS_TOKEN_EXPIRE_MINUTES`, hợp lệ 1–1440).

### 4.2. Vòng đời phiên

```mermaid
sequenceDiagram
    autonumber
    actor U as Trình duyệt
    participant K as Kong (:8000)
    participant A as auth-service
    participant D as Supabase (service-role)
    participant S as Service nghiệp vụ

    U->>K: POST /api/v1/auth/login (account, password)
    K->>K: rate-limit 10/phút/IP
    K->>A: chuyển tiếp (X-Real-IP, X-Request-ID)
    A->>A: login_throttle.retry_after(IP, tài khoản)
    A->>D: SELECT user theo email hoặc MSSV (eq trên cột xác định)
    A->>A: bcrypt.checkpw (hash giả nếu không có user)
    A-->>U: 200 {token, user} | 401 | 429
    U->>K: GET /api/v1/chat/... (Bearer)
    K->>K: kiểm chữ ký + iss + exp
    K->>S: chuyển tiếp
    S->>S: giải mã lại JWT; quyền admin lấy từ claim role
    Note over U,A: Trước khi hết hạn, client gọi POST /refresh.<br/>Token nhận 401 ở bất kỳ API nào ⇒ client tự đăng xuất.
```

- `POST /refresh` chỉ chấp nhận token còn hạn và phiên chưa quá `SESSION_MAX_AGE_DAYS` (mặc định 7 ngày) kể từ lần đăng nhập bằng mật khẩu (`oiat`). `role` luôn đọc lại từ DB.
- **Thu hồi:** `logout` và `change-password` tăng `users.token_version`. `/me` và `/refresh` so `tv` của token với DB. Nếu DB chưa có cột này (chưa chạy [migration 002](../../db/migrations/002_auth_hardening.sql)), `logout` trả `revoked=false` và chỉ có tác dụng phía client.
- **Không fail-open:** nếu DB không xác nhận được người dùng thì từ chối (401/503), không tin claim của token.

### 4.3. Băm mật khẩu và chống dò

- `bcrypt` (cost mặc định của `gensalt()`, tức 12) gọi trực tiếp.
- Khi tài khoản không tồn tại vẫn chạy `bcrypt.checkpw` với **hash giả**, để thời gian phản hồi không lộ tài khoản có tồn tại. Thông điệp lỗi đăng nhập luôn là "Tài khoản hoặc mật khẩu không chính xác".
- `LoginThrottle` (in-memory, `deque` theo cửa sổ trượt): khóa theo cặp **(IP, tài khoản)** sau `LOGIN_MAX_FAILURES` lần sai (mặc định 5) và theo **tài khoản** sau `LOGIN_MAX_FAILURES_PER_ACCOUNT` (mặc định 30), thời gian khóa `LOGIN_LOCK_SECONDS` (mặc định 900 s). Đổi mật khẩu cũng được đếm riêng theo khóa `pw:<user_id>`. Đăng nhập đúng thì xóa bộ đếm của cặp (IP, tài khoản).
- IP client: chỉ tin `X-Real-IP` do Kong đặt khi kết nối đến từ địa chỉ riêng (mạng nội bộ).
- Ngoài ra Kong giới hạn `/login` và `/register` ở 10 req/phút và 100 req/giờ mỗi IP.

## 5. Dữ liệu

Chỉ dùng bảng `users` (xem [db/README.md](../../db/README.md)). Truy cập qua `supabase-py` bằng khóa **service-role**; RLS bật và không có policy cho `anon`.

Các cột đang được code đọc/ghi: `id, email, password_hash, full_name, student_code, department, major, phone_number, role, avatar_url, settings, token_version, created_at, updated_at`. Cột `google_id` được trả ra trong `user` nhưng chưa có luồng đăng nhập Google; bảng `password_resets` chưa được code sử dụng.

Client Supabase được tạo **một lần** và dùng chung (tạo mới mỗi request tốn thời gian và rò kết nối).

## 6. Cấu hình

Biến môi trường (không ghi giá trị thật vào tài liệu; mẫu trong [.env.example](../../.env.example)):

| Biến | Bắt buộc | Mặc định | Ý nghĩa |
|---|---|---|---|
| `JWT_SECRET_KEY` | **Có** | — | ≥ 32 ký tự, không phải giá trị mẫu; thiếu/yếu thì service không khởi động. Dùng chung với Kong và các service khác. |
| `SUPABASE_URL` | Có | — | |
| `SUPABASE_SERVICE_ROLE_KEY` | Có (khuyến nghị) | — | Ưu tiên hơn `SUPABASE_KEY`; khóa publishable chỉ là phương án cuối. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Không | `60` | 1–1440 |
| `SESSION_MAX_AGE_DAYS` | Không | `7` | Tuổi tối đa của một phiên làm mới được |
| `LOGIN_MAX_FAILURES` / `LOGIN_MAX_FAILURES_PER_ACCOUNT` / `LOGIN_LOCK_SECONDS` | Không | `5` / `30` / `900` | Chống dò mật khẩu |
| `ENABLE_API_DOCS` | Không | `false` | Bật `/docs` và `/openapi.json` (mặc định tắt) |
| `CORS_ALLOW_ORIGINS` | Không | localhost các cổng dev | Không chấp nhận `*` |

## 7. Chạy và triển khai

- **Docker Compose:** service `auth-service` trong [docker-compose.yml](../../docker-compose.yml) (giới hạn 0.4 CPU / 256 MB, đọc `.env`).
- **Image:** `python:3.11-slim`, cài từ `requirements.lock` (phiên bản đã khóa), chạy bằng user không root (uid 10001), có `HEALTHCHECK` gọi `/health`, chạy **một worker** vì bộ đếm chống dò nằm trong bộ nhớ.
- **Chạy cục bộ:**
  ```bash
  cd services/auth_service
  pip install -r requirements.txt
  # đặt JWT_SECRET_KEY, SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY trong môi trường
  uvicorn app.main:app --port 8001 --reload
  ```
- Tài khoản `admin` **không thể tạo qua API**; gán thủ công cột `role` trong DB.

## 8. Kiểm thử

Số hàm test dưới đây đếm bằng `grep` (chưa chạy trong lần viết tài liệu này): khoảng **100** hàm `test_` trong `tests/`.

| Nhóm | File | Nội dung |
|---|---|---|
| Unit | `tests/unit/test_jwt.py`, `test_password.py`, `test_throttle.py` | JWT (chữ ký, `exp`, `iss`), bcrypt, bộ đếm chống dò |
| Integration | `tests/integration/test_auth_api.py` | Toàn bộ endpoint trên `FakeSupabase` (`tests/fixtures/fake_supabase.py`): đăng ký, đăng nhập, lockout, refresh, thu hồi, mass-assignment, lỗi DB → 503 chung |
| Liên service | `services/*/tests/unit/test_security.py` (chatbot, flashcard, realtime) | Bỏ qua header `X-User-ID`/`X-User-Role` |

Chạy:

```bash
pytest services/auth_service/tests -v --cov=services/auth_service/app
# hoặc: ./run_tests.sh auth   (Windows: run_tests.bat auth)
```

Smoke test đầu cuối qua Kong: [scripts/security_smoke_test.py](../../scripts/security_smoke_test.py).

## 9. Ghi chú kỹ thuật

### Mô hình đe dọa và biện pháp (đối chiếu OWASP)

| Mối đe dọa | Biện pháp | Kiểm chứng tự động |
|---|---|---|
| Giả mạo token | Secret ≥ 32 ký tự, từ chối giá trị mẫu; ép HS256; bắt buộc `exp`/`iss`/`sub` | `test_jwt.py`, `security_smoke_test.py` |
| Mạo danh qua header danh tính | Các service bỏ `X-User-ID`/`X-User-Role`; Kong xóa các header này | `test_security.py` (chatbot, flashcard, realtime) |
| Leo quyền khi đăng ký | `role` ép về `student`/`public` ở schema và service | `test_cannot_register_as_admin` |
| Dò mật khẩu | Rate-limit Kong + khóa tạm theo (IP, tài khoản) và theo tài khoản + chính sách mật khẩu | `test_throttle.py`, test lockout |
| Lộ tồn tại tài khoản | Thông điệp chung; bcrypt chạy cả khi không có user | `test_bcrypt_runs_even_for_unknown_account` |
| Token của user đã xóa/đổi quyền | Không fail-open; `role` đọc lại khi làm mới; `token_version` | test token user đã xóa, role từ DB |
| Injection vào bộ lọc PostgREST | Tra cứu bằng `eq` trên cột xác định, không ghép chuỗi `or=` | test injection-style account |
| Lộ chi tiết nội bộ | Lỗi DB → 503 thông điệp chung; chi tiết chỉ ở log | test DB error / RLS error |
| Đọc/ghi `users` bằng khóa công khai | Khóa service-role + RLS bật + thu quyền `anon` ([migration 002](../../db/migrations/002_auth_hardening.sql)) | câu SQL kiểm tra trong migration |
| Mass assignment | Schema tách riêng, `extra=ignore`, chỉ các cột cho phép được UPDATE | test profile không đổi được email/role/MSSV/hash |

### Hạn chế đã biết

1. **Chưa xác minh email/MSSV:** ai cũng có thể đăng ký bằng email `@student.iuh.edu.vn` bất kỳ. Hướng xử lý: OTP/liên kết xác thực qua email trường hoặc đối chiếu cổng thông tin IUH.
2. **Chưa có quên/đặt lại mật khẩu** (cần dịch vụ gửi email).
3. **Thu hồi token chỉ có hiệu lực ở auth-service** (`/me`, `/refresh`); các service khác chấp nhận token đã ký đến khi hết hạn (tối đa 60 phút).
4. **Bộ đếm chống dò mật khẩu nằm trong bộ nhớ** của một tiến trình; chạy nhiều replica cần chuyển sang Redis (giao diện lớp giữ nguyên).
5. **HS256 dùng chung một bí mật** giữa Kong và các service; hướng nâng cấp là RS256/JWKS.
6. `/api/v1/translate/tts` và `/audio` để mở (phục vụ thẻ `<audio>`), được bảo vệ bằng rate-limit, không bằng JWT.
7. Token đang lưu phía trình duyệt; cookie `HttpOnly` và CSP nghiêm ngặt chưa áp dụng.
8. Logic giải mã JWT ở các service khác là bản sao `utils/security.py` giống hệt nhau (chatbot, flashcard, realtime); khi sửa phải sửa đồng bộ.
