# API Gateway (Kong)

Điểm vào duy nhất của hệ thống cho mọi lời gọi API. Kong chạy ở chế độ **DB-less / declarative** (`KONG_DATABASE=off`), nhận cấu hình từ một file YAML sinh ra lúc khởi động. Vai trò:

- **Định tuyến** `path` → microservice.
- **Xác thực chữ ký JWT** (plugin `jwt`) trước khi chuyển tiếp.
- **Giới hạn tốc độ**, **CORS**, **gắn mã truy vết** `X-Request-ID`, và **xóa header danh tính do client tự khai báo**.
- **Cân bằng tải và kiểm tra sức khỏe** cho chatbot (upstream).

> Kong chỉ *xác thực* (token hợp lệ, còn hạn, đúng issuer). Việc *phân quyền* (ví dụ `role=admin`) do từng service tự kiểm tra từ claim `role` đã được ký.

## 1. Thành phần

| File | Vai trò |
|---|---|
| [kong.template.yml](kong.template.yml) | Template cấu hình khai báo. **Không chứa bí mật**: dùng hai placeholder `__JWT_SECRET_KEY__` và `__PUBLIC_ORIGIN__`. |
| [kong-entrypoint.sh](kong-entrypoint.sh) | Kiểm tra biến môi trường, thay placeholder bằng `sed`, ghi ra `/tmp/kong.yml`, đặt `KONG_DECLARATIVE_CONFIG` rồi khởi động Kong. |

Trong [docker-compose.yml](../docker-compose.yml), service `kong-gateway` dùng image `kong:3.9.3`, mount hai file trên ở chế độ chỉ đọc, publish cổng `8000` (và `8443` SSL), giới hạn tài nguyên 0.5 CPU / 256 MB.

### 1.1. Entrypoint từ chối khởi động khi

- `JWT_SECRET_KEY` chưa đặt hoặc ngắn hơn 32 ký tự;
- `JWT_SECRET_KEY` là một trong các giá trị mẫu đã lộ (`super-secret-key-iuh-chatbot-2026`, `changeme`, `secret`);
- `JWT_SECRET_KEY` hoặc `PUBLIC_ORIGIN` chứa ký tự `|`, `&`, `\` hay `"` (an toàn cho `sed`).

`PUBLIC_ORIGIN` mặc định `http://localhost`; giá trị này được thêm vào whitelist CORS.

## 2. Sơ đồ luồng một request

```mermaid
sequenceDiagram
    autonumber
    actor B as Trình duyệt
    participant N as nginx (frontend :5173→80)
    participant K as Kong (:8000)
    participant S as Microservice

    B->>N: GET/POST /api/...
    N->>K: proxy_pass http://kong-gateway:8000 (buffering off, read timeout 600s)
    K->>K: correlation-id: gắn X-Request-ID (nếu chưa có)
    K->>K: rate-limiting (toàn cục hoặc theo route)
    K->>K: jwt: kiểm chữ ký HS256, iss, exp (bắt buộc), tuổi tối đa 24h
    K->>K: request-transformer: xóa X-User-ID, X-User-Role, X-Consumer-*
    K->>S: chuyển tiếp (strip_path=false)
    S->>S: giải mã lại JWT, kiểm role nếu là API admin
    S-->>B: phản hồi (có X-Request-ID)
```

Frontend trong Docker dùng nginx để chuyển `/api` sang Kong (xem [frontend/nginx.conf](../frontend/nginx.conf)). Ở chế độ dev, trình duyệt có thể gọi thẳng `http://localhost:8000`.

## 3. Bảng route

Mọi route đều có `strip_path: false` (đường dẫn gốc được giữ nguyên khi chuyển tiếp). Hầu hết route có cả tiền tố `/api/v1/...` và `/api/...`; ngoại lệ: `admin-routes` chỉ có `/api/admin`, còn `/api/v1/decks` và `/api/v1/cards` của flashcard chỉ có bản `/api/v1`. Khi hai đường dẫn chồng lấn (ví dụ `/api/admin` và `/api/admin/dictionary`), Kong chọn đường dẫn dài hơn.

| Route (tên) | Đường dẫn | Service đích | JWT | Ghi chú |
|---|---|---|---|---|
| `auth-routes` | `/api/v1/auth`, `/api/auth` | auth-service `:8001` | Không (service tự kiểm cho `/me`, `/refresh`…) | |
| `auth-credential-routes` | `/api/(v1/)auth/login`, `/api/(v1/)auth/register` | auth-service | Không | Rate-limit riêng: **10 req/phút, 100 req/giờ** |
| `admin-routes` | `/api/admin` | academic-chatbot `:8002` (qua upstream) | Có | API nạp tri thức (`/api/admin/ingest/*`); service kiểm `role=admin` |
| `chat-routes` | `/api/v1/chat`, `/api/chat` | academic-chatbot (qua upstream) | Có | Chấp nhận `?token=` / `?jwt=` cho SSE |
| `translation-routes` | `/api/v1/translate`, `/api/translate` | realtime-translation `:8003` | Có | |
| `tts-routes` | `/api/(v1/)translate/tts`, `/api/(v1/)translate/audio` | realtime-translation | **Không** | Phát bằng thẻ `<audio>` nên không gắn được header; bù bằng rate-limit **100 req/phút** |
| `dictionary-admin-routes` | `/api/v1/admin/dictionary`, `/api/admin/dictionary` | realtime-translation | Có | Từ điển chuyên ngành; service kiểm `role=admin` |
| `flashcard-routes` | `/api/v1/flashcards`, `/api/flashcards`, `/api/v1/decks`, `/api/v1/cards` | flashcard-service `:8005` | Có | Chấp nhận `?token=` / `?jwt=` |
| `flashcard-vocabulary-routes` | `/api/(v1/)flashcards/vocabulary` | flashcard-service | Có | Sinh từ vựng bằng AI tốn quota LLM: **6 req/phút, 60 req/giờ**. Đường dẫn dài hơn nên Kong khớp trước `flashcard-routes`. |

Cấu hình `jwt` chung: `claims_to_verify: [exp]`, `maximum_expiration: 86400` (24 giờ). Secret của consumer `auth-issuer` (key `iuh-auth-service`, thuật toán HS256) lấy từ `JWT_SECRET_KEY`.

> Vì `chat-routes` yêu cầu JWT nên các endpoint health đặt dưới `/api/v1/chat/health` cũng cần token khi đi qua Kong. Health check của upstream dùng `/health` gọi **trực tiếp** vào container.

## 4. Plugin toàn cục

| Plugin | Cấu hình | Mục đích |
|---|---|---|
| `rate-limiting` | 1000 req/phút (`policy: local`) | Giới hạn chung (theo IP thật khi có `X-Forwarded-For` từ nginx) |
| `cors` | origins: `localhost`, `127.0.0.1` (cổng 80/3000/5173) và `PUBLIC_ORIGIN`; methods `GET POST PUT PATCH DELETE OPTIONS`; headers `Authorization, Content-Type, Accept, X-Request-ID`; `credentials: false`; `max_age: 3600` | Whitelist origin, không dùng `*` |
| `correlation-id` | header `X-Request-ID`, generator `uuid`, `echo_downstream: true` | Truy vết xuyên Kong → service |
| `request-transformer` | xóa `X-User-ID`, `X-User-Role`, `X-Consumer-ID`, `X-Consumer-Custom-ID`, `X-Consumer-Username` | Không bao giờ chuyển tiếp header danh tính do client tự khai báo; các service cũng không tin các header này |

Trong [docker-compose.yml](../docker-compose.yml): `KONG_TRUSTED_IPS=172.16.0.0/12`, `KONG_REAL_IP_HEADER=X-Forwarded-For`, `KONG_REAL_IP_RECURSIVE=on` để rate-limit theo IP thật phía sau nginx của frontend.

## 5. Upstream, timeout và health check

Chỉ chatbot đi qua upstream `chatbot-upstream` (thuật toán `least-connections`, một target `academic-chatbot-service:8002`, weight 100):

- Active check: `GET /health` mỗi 10 giây khi khỏe (2 lần thành công để coi là healthy), mỗi 5 giây khi lỗi (3 lần thất bại để coi là unhealthy).
- Passive check: 5 lần thành công / 3 lần thất bại.

Timeout theo service (`connect/read/write`, mili-giây):

| Service | connect | read / write | Lý do |
|---|---|---|---|
| auth | 60 000 | 60 000 | |
| academic-chatbot | 60 000 | 600 000 | Luồng SSE và LLM chậm |
| realtime-translation | 60 000 | 180 000 | Dịch chuyên ngành stream bằng LLM |
| flashcard | 60 000 | 60 000 | |

## 6. Mạng và triển khai

- Chỉ Kong (`8000`) và frontend (`5173`) được publish ra máy chủ trong `docker-compose.yml`; auth, flashcard… không mở cổng ra ngoài.
- RabbitMQ, Redis, MinIO chỉ bind `127.0.0.1`.
- Lớp phủ [docker-compose.prod.yml](../docker-compose.prod.yml) bỏ luôn cổng của Kong (`ports: !reset []`); chỉ frontend nghe `127.0.0.1:5173` và nginx chuyển `/api` sang Kong. Xem [DEPLOY.md](../DEPLOY.md).

## 7. Kiểm thử và giới hạn

- Smoke test bảo mật cổng vào: [scripts/security_smoke_test.py](../scripts/security_smoke_test.py) và [scripts/deploy_smoke.py](../scripts/deploy_smoke.py) (mô tả trong [scripts/README.md](../scripts/README.md)). Gateway không có bộ test tự động riêng trong CI.
- `rate-limiting` dùng `policy: local` (bộ đếm nằm trong bộ nhớ của tiến trình Kong, `KONG_NGINX_WORKER_PROCESSES=1`); nhiều replica Kong sẽ không dùng chung bộ đếm.
- HS256 dùng **một bí mật chung** giữa Kong và các service; hướng nâng cấp là RS256/JWKS để chỉ auth-service giữ khóa riêng.
- Token thu hồi (đăng xuất, đổi mật khẩu) chỉ được kiểm ở auth-service; Kong chỉ kiểm chữ ký và hạn, nên token cũ vẫn qua được Kong đến khi hết hạn.
