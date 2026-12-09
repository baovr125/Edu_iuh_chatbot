# Frontend — IUH Portal AI

Ứng dụng web một trang (SPA) của hệ thống, xây dựng bằng **React 18 + TypeScript + Vite + Tailwind CSS**. Giao diện gọi các microservice **thật** qua [Kong API Gateway](../gateway/README.md) (không còn dùng dữ liệu giả cho các chức năng chính; những khối nào vẫn là dữ liệu mẫu được nêu ở [mục 7](#7-giới-hạn-và-dữ-liệu-mẫu)).

## 1. Công nghệ

| Thành phần | Thư viện / phiên bản (theo `package.json`) | Vai trò |
|---|---|---|
| Khung giao diện | React `^18.3.1`, `react-dom`, TypeScript `^5.5.3` | |
| Build / dev server | Vite `^5.3.1`, `@vitejs/plugin-react` | Dev server có proxy `/api` → `http://localhost:8000` |
| Định tuyến | `react-router-dom ^6.26.0` | |
| Dữ liệu bất đồng bộ | `@tanstack/react-query ^5` | `staleTime` 5 phút, `gcTime` 30 phút, `retry: 1`, không refetch khi focus |
| Giao diện | Tailwind CSS `^3.4.4` (`darkMode: "class"`, màu chủ đạo `brand` = blue), `lucide-react` | |
| Markdown | `react-markdown`, `remark-gfm`, `react-syntax-highlighter` | Hiển thị câu trả lời chatbot |
| Danh sách ảo hóa | `react-virtuoso` | Danh sách thẻ từ vựng dài |
| Kiểm thử | Vitest `^4`, Testing Library, jsdom | |

## 2. Cấu trúc thư mục

```text
frontend/
├── src/
│   ├── main.tsx               # áp theme đã lưu, cài interceptor 401, render <App/>
│   ├── App.tsx                # QueryClientProvider → AuthContext → SettingsProvider → ChatProvider → Router
│   ├── config.ts              # VITE_API_BASE_URL, normalizeApiBase
│   ├── queryClient.ts
│   ├── router/AppRouter.tsx   # bảng route + RequireAuth + RequireAdmin
│   ├── pages/                 # Login, Dashboard, Chat, Translation, Flashcard, Profile, Settings, Admin
│   ├── components/
│   │   ├── layout/            # MainLayout, Sidebar, TopBar, MobileNavDrawer
│   │   ├── chat/              # ChatComposer, ChatMessageBubble, ChatHistoryPanel, CitationBadge, FormattedMarkdown…
│   │   ├── translation/       # TranslationBox, DomainSelector, DomainStatus, WordAnalysisPopup, SaveFlashcardModal
│   │   ├── flashcards/        # ui/ (Fc* dùng chung), games/ (4 trò), modals/, StudyMode, CatalogView, LanguageLibrary…
│   │   ├── dashboard/         # FlashcardDueCard, LearningStreakHeatmap, các widget
│   │   ├── admin/             # DictionaryAdmin
│   │   └── auth, ui           # FormField, Modal, Combobox, Alert, BrandLogo
│   ├── services/              # lớp duy nhất gọi backend (xem mục 4)
│   ├── hooks/                 # useAuth, useChat, useTranslation, useDashboard, hooks/flashcards/*
│   ├── context/               # ChatContext, SettingsContext
│   ├── translations.ts        # chuỗi giao diện vi / en
│   ├── data/iuhCatalog.ts     # danh mục Khoa/Ngành IUH cho form đăng ký
│   ├── types/                 # hợp đồng dữ liệu (ApiResult<T>, User, ChatMessage, …)
│   └── mock/mockData.ts       # dữ liệu mẫu cho các khối chưa có nguồn thật
├── tests/                     # 58 file test (Vitest)
├── Dockerfile · nginx.conf · vite.config.ts · tailwind.config.js · vercel.json
└── screenshots-responsive/    # ảnh chụp kiểm tra giao diện
```

## 3. Trang và route

| Route | Trang | Quyền | Chức năng |
|---|---|---|---|
| `/login` | `LoginPage` | công khai | Đăng nhập (email hoặc MSSV), đăng ký sinh viên/giảng viên IUH hoặc người dùng công cộng, chính sách mật khẩu, "ghi nhớ đăng nhập" |
| `/dashboard` | `DashboardPage` | đăng nhập | Tổng quan; thẻ "cần ôn hôm nay" lấy từ API Flashcard thật, heatmap chuỗi ngày học |
| `/chat` | `ChatPage` | đăng nhập | Chatbot tư vấn học vụ: streaming SSE, trích dẫn nguồn, lịch sử phiên, tạo lại câu trả lời, nút thích/không thích |
| `/translation` | `TranslationPage` | đăng nhập | Dịch văn bản (stream), nhận diện ngôn ngữ, chọn chuyên ngành, phân tích từ, phát âm, lưu vào flashcard |
| `/flashcards`, `/flashcards/:lang`, `/flashcards/:lang/decks/:deckId` | `FlashcardPage` | đăng nhập | Lưới 10 ngôn ngữ → bộ sưu tập một ngôn ngữ → chi tiết sổ (thẻ, học, trò chơi, sinh từ bằng AI, thư viện, nhập Excel) |
| `/profile`, `/settings` | `ProfilePage`, `SettingsPage` | đăng nhập | Hồ sơ, đổi mật khẩu, giao diện sáng/tối/hệ thống, ngôn ngữ giao diện, âm thanh |
| `/admin` | `AdminPage` | **admin** (`RequireAdmin`) | Tab thống kê tài liệu tri thức, tải file, nhập URL, từ điển chuyên ngành |
| `*` | — | — | Chuyển về `/dashboard` |

`RequireAdmin` chỉ là tiện ích giao diện; quyền thật được server kiểm tra từ claim `role` trong JWT.

## 4. Tầng dịch vụ (`src/services/`)

Chỉ lớp này gọi backend. Đường dẫn gọi (qua Kong):

| File | Backend | Ghi chú |
|---|---|---|
| `apiClient.ts` | — | Lưu token, `getApiUrl`, interceptor `fetch` toàn cục |
| `authService.ts` | `/api/v1/auth/*` | login, register, me, refresh, logout, profile, đổi mật khẩu, settings |
| `chatService.ts` | `/api/chat/messages`, `/api/chat/messages/stream`, `/api/chat/sessions*` | Đọc luồng SSE bằng `fetch` + `ReadableStream`, tách sự kiện `metadata/delta/done/error`, hỗ trợ `AbortSignal` |
| `translationService.ts` | `/api/v1/translate/{text,stream,detect,analyze_word,flashcard,tts}` | |
| `flashcardService.ts` | `/api/v1/flashcards/*` | Sổ, thẻ, hàng đợi, thống kê, ngôn ngữ, AI sinh từ, thư viện, trò chơi |
| `dashboardService.ts` | `/stats/streak` | Heatmap và streak thật; các chỉ số khác là dữ liệu mẫu |
| `deckStorage.ts` | `localStorage` | Bản lưu tạm sổ khi **không kết nối được** máy chủ; backend vẫn là nguồn sự thật |

### 4.1. Xác thực phía client

- Token JWT lưu ở `sessionStorage` (mặc định) hoặc `localStorage` (khi chọn "ghi nhớ đăng nhập"), khóa `iuh_portal_ai_token`. Mọi thao tác storage được bọc `try/catch` để chịu được trình duyệt chặn lưu trữ.
- `installAuthFetchInterceptor()` (cài trong `main.tsx`): bất kỳ API nào trả **401** khi đang có token (trừ các form đăng nhập/đăng ký/đổi mật khẩu) sẽ đưa ứng dụng về trạng thái đăng xuất.
- Hạn token đọc từ claim `exp`; phiên được làm mới bằng `POST /auth/refresh` trước khi hết hạn.
- Token chỉ gửi ở header `Authorization`; riêng các đường không gắn được header (ví dụ phát âm) dùng endpoint công khai có giới hạn tốc độ ở Kong.

### 4.2. Luồng chat SSE

```mermaid
sequenceDiagram
    participant UI as ChatPage / useChat
    participant S as chatService.sendMessageStream
    participant N as nginx /api (buffering off)
    participant K as Kong
    participant C as chatbot-service
    UI->>S: sendMessageStream(payload, callbacks, AbortSignal)
    S->>N: POST /api/chat/messages/stream (Authorization: Bearer)
    N->>K: proxy (read timeout 600 s)
    K->>C: chuyển tiếp
    C-->>S: data: {type:"metadata", citations, sessionId, cacheStatus?}
    S-->>UI: onMetadata
    loop token
        C-->>S: data: {type:"delta", text}
        S-->>UI: onDelta
    end
    C-->>S: data: {type:"done"}
    S-->>UI: onDone
```

`ChatMessageBubble` bóc khối `<suggested_queries>` (kể cả khối chưa đóng khi đang stream) khỏi nội dung hiển thị. Nút "tạo lại" gửi `bypassCache=true` kèm `replaceMessageIds`.

## 5. Trạng thái và giao diện

- **TanStack Query** cho dữ liệu máy chủ (sổ thẻ, thẻ, hàng đợi học, tổng quan ngôn ngữ…); các custom hook ở `hooks/flashcards/` (`useDecks`, `useCards`, `useCardMutations`, `useStudyQueue`, `useFlashcardAudio`, `useFlashcardShortcuts`, `useLanguageCollections`, `useFlashcardOverview`, `useReviewStreak`).
- **Context:** `AuthContext` (qua `useAuthState`), `SettingsContext` (theme, ngôn ngữ giao diện), `ChatContext` (phiên và tin nhắn).
- **Theme:** `light | dark | system`, lưu `localStorage` khóa `app_theme`, áp ngay khi tải trang (`applyAppTheme`) để tránh nhấp nháy.
- **Chuỗi giao diện:** `translations.ts` có hai bộ `vi` và `en`.
- **Phát âm Flashcard/Dịch:** ưu tiên URL âm thanh đã sinh sẵn (MinIO, qua `/api/v1/translate/audio/...`), dự phòng gọi `/api/v1/translate/tts`, cuối cùng là giọng đọc của trình duyệt (`speechSynthesis`) với đúng locale; nút nghe bị tắt khi chưa biết chắc ngôn ngữ thay vì đọc sai giọng.
- **Phím tắt học thẻ:** Space lật thẻ, `1–4` chấm điểm, `R` phát lại, `Esc` đóng; có bảo vệ khi con trỏ đang ở ô nhập.
- **Chế độ chuyên ngành:** gửi request sau khi ngừng gõ 1,5 giây (dịch thông thường 300 ms); Ctrl/Cmd+Enter dịch ngay.
- **Trợ năng/responsive:** thành phần Flashcard dùng bộ `Fc*` có sẵn dark mode, vòng focus, `role`/`aria` và tôn trọng `prefers-reduced-motion`; ảnh chụp kiểm tra nhiều độ rộng ở `screenshots-responsive/`.

## 6. Cấu hình, build và chạy

| Biến build | Ý nghĩa |
|---|---|
| `VITE_API_BASE_URL` | Gốc URL API. **Rỗng = gọi cùng origin** (nginx hoặc proxy của Vite chuyển `/api` sang Kong). `docker-compose.yml` đặt `http://localhost:8000`; bản triển khai công khai dùng cùng origin. |

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173, proxy /api → http://localhost:8000
npm run build      # tsc -b && vite build
npm test           # vitest run
```

**Docker** ([Dockerfile](Dockerfile)): giai đoạn build bằng `node:22-alpine` (`npm run build`), giai đoạn chạy bằng `nginx:alpine` phục vụ `dist/` ở cổng 80 (publish ra `5173` trong compose).

**nginx** ([nginx.conf](nginx.conf)):
- `/` dùng `try_files … /index.html` (SPA) với `Cache-Control: no-cache` để không giữ bản `index.html` cũ sau khi triển khai; `/assets/` có hash trong tên nên cache 1 năm (`immutable`).
- `/api` được `proxy_pass` tới `http://kong-gateway:8000`, **tắt buffering**, `proxy_read_timeout 600s` (SSE không bị cắt), `client_max_body_size 25m` (ảnh sinh từ vựng ≤ 5 MB, tài liệu admin lớn hơn), đặt `X-Real-IP`/`X-Forwarded-For`/`X-Forwarded-Proto` để Kong rate-limit theo IP thật.
- Header bảo mật: `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`. **Chưa có** `Content-Security-Policy`.

[vercel.json](vercel.json) chỉ có rewrite mọi đường dẫn về `index.html` (nếu triển khai tĩnh trên Vercel thì `VITE_API_BASE_URL` phải trỏ tới Kong công khai).

## 7. Giới hạn và dữ liệu mẫu

- **Lịch sử dịch** (`saveTranslation`, `fetchTranslationHistory`…) là kho trong bộ nhớ (`historyStore`), mất khi tải lại trang; backend không có API lịch sử dịch.
- **Dashboard:** GPA, tín chỉ, lịch học vụ, tin tuyển sinh, tài liệu gần đây… vẫn lấy từ `mock/mockData.ts` và được gắn nhãn "Dữ liệu mẫu" (`SampleDataBadge`). Heatmap và chuỗi ngày chỉ là số thật khi tải được nhật ký ôn tập (`streakSource: "live"`).
- **Mục tiêu ngày** học (`useDailyGoal`) lưu ở `localStorage` theo từng tài khoản, không đồng bộ giữa thiết bị.
- **Thích/không thích** câu trả lời: giao diện gọi `POST /api/chat/messages/{id}/feedback` nhưng chatbot-service hiện **không có** route này.
- Token lưu trong storage của trình duyệt (rủi ro XSS); cookie `HttpOnly` và CSP chưa áp dụng.
- Thẻ lưu tạm khi mất mạng (`pendingSync`) chưa tự đồng bộ lại.

## 8. Kiểm thử

58 file test trong `tests/` (Vitest + jsdom, `fileParallelism: false`), cộng thêm `src/__tests__/`. Nhóm chính:

| Nhóm | Ví dụ file |
|---|---|
| Chat | `ChatComposer`, `ChatMessageBubble`, `ChatHistoryPanel`, `ChatPageHistory`, `CitationBadge`, `chatService`, `chatServiceFull`, `useChat` |
| Dịch thuật | `TranslationBoxDomain`, `TranslationBoxFlashcard`, `TranslationBoxSpeech`, `DomainStatus`, `domainMode`, `translationService`, `translationServiceDomain`, `speech` |
| Flashcard | `FlashcardHome`, `FlashcardLibrary`, `FlashcardDeckView`, `FlashcardModals`, `StudySession`, `StudyModeUi`, `useStudyQueue`, `SaveFlashcardModal`, `GenerateVocabModal`, `CatalogView`, `flashcardDraft`, `flashcardService.vocab` |
| Trò chơi | `GamesHub`, `ShooterGame`, `gameLogic`, `shooterLogic` |
| Dashboard, auth, nền | `DashboardFlashcard`, `DashboardPageRoles`, `LoginPage`, `apiClient`, `config`, `passwordPolicy`, `paletteConsistency`, `themeConsistency`, `themeLock`, `themeBootstrap`, `useMediaQuery` |

```bash
cd frontend && npx vitest run
# hoặc từ gốc repo: ./run_tests.sh frontend   (Windows: run_tests.bat frontend)
```

CI chạy `npx vitest run` ở job `frontend-tests` ([.github/workflows/ci.yml](../.github/workflows/ci.yml)). Chưa có kiểm thử với trình đọc màn hình thật; kiểm tra giao diện bằng trình duyệt nằm ở [tests/e2e/theme_audit/](../tests/e2e/theme_audit/README.md) và [scripts/e2e_flashcard/](../scripts/e2e_flashcard/README.md).
