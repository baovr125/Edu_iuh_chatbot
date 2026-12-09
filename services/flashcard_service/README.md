# Flashcard Service

Dịch vụ **học từ vựng bằng thẻ ghi nhớ lặp lại ngắt quãng**: quản lý sổ thẻ theo 10 ngôn ngữ, lập lịch ôn tập bằng thuật toán **FSRS**, nhiều chế độ học (lật thẻ, chọn đáp án, nghe, gõ chính tả), trò chơi ôn từ, thư viện bộ từ hệ thống, nhập Excel/CSV, và **sinh từ vựng bằng AI** theo pipeline 3 bước. Chạy tại cổng `8005`, **không publish cổng ra máy chủ**; truy cập qua [Kong](../../gateway/README.md) (`/api/v1/flashcards/*`, kèm `/api/v1/decks`, `/api/v1/cards`).

| Tài liệu liên quan | Nội dung |
|---|---|
| [evaluation/README.md](evaluation/README.md) | Quy trình đánh giá chất lượng sinh từ bằng AI |
| [evaluation/results/REPORT.md](evaluation/results/REPORT.md) | Số liệu đo thật (nguồn số liệu cho Chương 5) |
| [db/README.md](../../db/README.md) | Các bảng `flashcard_*`, `review_logs`, `vocab_generation_usage` |
| [realtime-translation README](../realtime_translation_service/README.md) | Sinh âm thanh phát âm (event `flashcard.created`) |

## 1. Vấn đề giải quyết và chức năng

Người học quên từ vựng theo đường cong quên lãng; ôn quá sớm thì lãng phí, quá muộn thì phải học lại. Dịch vụ tính **thời điểm ôn kế tiếp cho từng thẻ** dựa trên phản hồi của người học, đồng thời giảm công sức nhập liệu (AI sinh thẻ, nhập hàng loạt, lưu từ từ trang Dịch thuật) và tăng động lực (trò chơi, chuỗi ngày học).

| Nhóm | Chức năng |
|---|---|
| Sổ & thẻ | CRUD sổ (deck) và thẻ; mỗi người dùng chỉ truy cập dữ liệu của mình |
| Lập lịch | FSRS 4 mức đánh giá (Again/Hard/Good/Easy); hàng đợi học theo lịch; thống kê và heatmap chuỗi ngày |
| Chế độ học | `flip`, `choice` (trắc nghiệm 4 đáp án), `listening`, `spelling` (gõ từ có chấm điểm), câu đục lỗ (Cloze) |
| Đa ngôn ngữ | 10 ngôn ngữ (`en, de, zh, ja, ko, fr, es, ru, th, vi`); sổ là đơn vị ngôn ngữ; lưu từ trực tiếp từ Dịch thuật |
| AI sinh từ | Theo chủ đề, theo đoạn văn, hoặc theo ảnh; có hạn mức theo ngày |
| Thư viện bộ từ | Bộ từ hệ thống, "thêm vào sổ của tôi" bằng sao chép |
| Nhập liệu | Excel/CSV nhập hàng loạt, file mẫu |
| Trò chơi | Ghép cặp, Đua 60 giây (speed), Xếp chữ (builder), Bắn bóng nghĩa (shooter) |
| Âm thanh | Phát hành event để sinh MP3 phát âm nền; nhận lại URL âm thanh |

## 2. Kiến trúc

```mermaid
flowchart LR
    FE[Frontend] -->|JWT| K[Kong]
    K --> API

    subgraph API["flashcard-service (FastAPI)"]
        direction TB
        RT["routers/<br/>flashcards · vocabulary · catalog · languages · games"]
        FS["services/flashcard_service.py<br/>sổ, thẻ, ôn tập, hàng đợi, thống kê"]
        FR["services/fsrs_algorithm.py<br/>(gói fsrs ≥ 6)"]
        VP["services/vocab_pipeline.py<br/>SELECT → ENRICH → VERIFY"]
        LC["services/llm_client.py<br/>Groq → Gemini → OpenAI-compatible"]
        VQ["services/vocab_quota.py"]
        VL["services/vocab_languages.py<br/>cấu hình theo ngôn ngữ"]
        CT["services/catalog_service.py"]
        LS["services/language_service.py"]
        GM["services/game_logic.py · game_service.py"]
        XI["services/excel_importer.py"]
        MQ["rabbitmq_consumer.py"]
        RT --> FS --> FR
        RT --> VP --> LC
        VP --> VL
        RT --> VQ
        RT --> CT
        RT --> LS
        RT --> GM
        RT --> XI
        FS --> MQ
    end

    FS --> DB[("Supabase PostgreSQL")]
    CT --> DB
    GM --> DB
    VQ --> DB
    LC --> G1["Groq"] & G2["Gemini"] & G3["vLLM / OpenAI-compatible"]
    MQ <--> BR{{"RabbitMQ<br/>exchange chatbot_events"}}
    BR <--> RTS["realtime-translation-service<br/>(TTS → MinIO)"]
```

```text
services/flashcard_service/
├── app/
│   ├── main.py                 # lifespan (kết nối RabbitMQ nền có retry), request-id, ApiError, /health
│   ├── routers/                # flashcards.py, vocabulary.py, catalog.py, languages.py, games.py
│   ├── schemas/                # Pydantic cho thẻ, từ vựng AI, ngôn ngữ, trò chơi
│   ├── services/
│   │   ├── flashcard_service.py   # lõi: deck/card/review/study-queue/spelling/streak
│   │   ├── fsrs_algorithm.py      # ánh xạ DB ↔ fsrs.Card, calculate_fsrs()
│   │   ├── vocab_pipeline.py      # pipeline AI 3 bước, prompt, kiểm tra bằng mã
│   │   ├── vocab_languages.py     # VocabLang cho 9 ngôn ngữ: hệ chữ, mạo từ, phiên âm, tìm từ khóa
│   │   ├── llm_client.py          # gọi JSON qua Groq/Gemini/OpenAI-compatible, circuit breaker
│   │   ├── vocab_quota.py         # hạn mức lượt/ngày theo vai trò
│   │   ├── catalog_service.py     # thư viện bộ từ (clone-on-start)
│   │   ├── language_service.py    # tổng hợp theo ngôn ngữ, lưu từ từ bản dịch
│   │   ├── game_logic.py / game_service.py   # chọn thẻ, chấm điểm, kế hoạch ôn, XP
│   │   ├── excel_importer.py      # nhận diện tiêu đề, khử trùng lặp, bulk insert, file mẫu
│   │   └── normalization.py       # POS, IPA, khóa chống trùng, câu đục lỗ
│   ├── rabbitmq_consumer.py    # publish flashcard.created; consume flashcard.audio_ready
│   └── utils/                  # security (JWT), languages (nguồn sự thật 10 ngôn ngữ), errors, cors, logger
├── scripts/seed_catalog.py     # nạp bộ từ hệ thống bằng chính pipeline AI
├── evaluation/                 # công cụ + kết quả đo chất lượng AI
├── tests/                      # unit/ integration/ fixtures/ (Supabase giả, LLM giả)
└── Dockerfile · requirements.txt · pytest.ini
```

## 3. Chức năng và thuật toán chi tiết

### 3.1. Lập lịch FSRS (`fsrs_algorithm.py`)

**FSRS** (Free Spaced Repetition Scheduler) mô hình hóa trí nhớ bằng hai đại lượng cho mỗi thẻ: **Stability** (độ bền; số ngày để xác suất nhớ giảm xuống 90%) và **Difficulty** (độ khó 1–10), cùng **Retrievability** (xác suất nhớ tại thời điểm hiện tại). Sau mỗi lần ôn, `Rating` (Again/Hard/Good/Easy) cập nhật Stability và Difficulty và quyết định `due` kế tiếp. Dịch vụ dùng gói Python `fsrs` phiên bản 6.x (`Scheduler`); công thức nội bộ nằm trong thư viện, mã dự án chỉ ánh xạ dữ liệu.

- **Ánh xạ DB ↔ `fsrs.Card`:** `flashcards.state` 0 New, 1 Learning, 2 Review, 3 Relearning. Gói 6.x không có trạng thái New, nên thẻ chưa có `stability`/`difficulty`/`last_review` hợp lệ được dựng bằng `Card()` mới.
- **Cấu hình:** `Scheduler(learning_steps=(), relearning_steps=(), enable_fuzzing=True)`. DB không lưu `step` nên bỏ các bước học trong ngày: thẻ ra khỏi trạng thái mới sau lần ôn đầu và khoảng cách luôn tính bằng ngày; `enable_fuzzing` thêm nhiễu nhỏ để các thẻ cùng ngày không dồn về cùng một hạn.
- **Tự tính:** `reps`, `lapses` (cộng 1 khi thẻ đang Review mà bị Again), `elapsed_days`, `scheduled_days` — vì `Card` mới không giữ các trường này.
- **Dự phòng:** nếu không nạp được `fsrs`, module chuyển sang bộ lập lịch đơn giản cố định và ghi log cảnh báo; `HAS_FSRS` báo nhánh đang chạy, được phơi ra ở `GET /health` (`fsrs: true|false`) và có test chặn tái diễn. Không dùng SM-2 ở bất kỳ đâu trong mã.
- **Ôn một thẻ** (`review_card`, `POST /review`): kiểm tra quyền sở hữu → `calculate_fsrs` → `UPDATE flashcards` (các cột FSRS) + `INSERT review_logs` (grade, state, stability, difficulty, elapsed/scheduled days). Lỗi ghi DB trả lỗi, không im lặng.

### 3.2. Hàng đợi học và chế độ ôn (`get_study_queue`)

`GET /decks/{id}/study-queue?limit=50&new_limit=20&weak_only=false`:

1. Thẻ **đến hạn** (`due ≤ now`) xếp trước, quá hạn lâu nhất trước; sau đó thẻ **mới** (cũ nhất trước), tối đa `new_limit`.
2. `weak_only=true` chỉ lấy thẻ hay quên (`lapses > 0` hoặc `difficulty ≥ 7`).
3. Mỗi thẻ được gán `recommended_mode` bằng `choose_study_mode`:

   | Thẻ | Phân bố ngẫu nhiên |
   |---|---|
   | Mới | luôn `flip` (giới thiệu từ) |
   | Khó (`lapses>0` hoặc `difficulty≥5` hoặc state Learning/Relearning) | `spelling` 35% (nếu từ ≤ 3 chữ), `listening` 25%, còn lại `flip` |
   | Bình thường | `spelling` 20%, `choice` 35%, `listening` 15%, `flip` 30% |

   `choice`/`listening` cần ≥ 3 đáp án nhiễu lấy từ thẻ cùng sổ (ưu tiên cùng từ loại); `choices` là 4 phương án đã xáo trộn.
4. **Cloze:** `build_cloze` đục lỗ từ câu ví dụ, chịu được dạng biến hình (`polluted` ~ `pollute`).
5. `GET /decks/{id}/study-stats`: số thẻ mới / đến hạn / đang học / đã thuộc (`stability ≥ 21 ngày`, hằng `MASTERED_STABILITY_DAYS`) / hay quên. `GET /stats/streak?days=84`: heatmap và chuỗi ngày học tính từ `review_logs` theo giờ Việt Nam (UTC+7), kèm `today_reviews`, `today_cards`.

### 3.3. Chấm chính tả (`verify_spelling`)

`POST /cards/{id}/verify-spelling`: chuẩn hóa chữ thường, tính độ tương đồng bằng `difflib.SequenceMatcher.ratio()` (đối sánh chuỗi con chung dài nhất, **không phải** khoảng cách Levenshtein thuần), rồi gợi ý mức đánh giá:

| Kết quả | `suggested_grade` |
|---|---|
| Khớp hoàn toàn | 4 (Easy) |
| Tương đồng ≥ 0,75 (`is_close`) | 2 (Hard) |
| Còn lại | 1 (Again) |

`auto_apply_review=true` sẽ gọi luôn `review_card` với mức gợi ý.

### 3.4. Pipeline sinh từ vựng bằng AI (`vocab_pipeline.py`)

```mermaid
flowchart TD
    U["Người dùng: chủ đề / đoạn văn (≤2000 ký tự) / ảnh JPG-PNG-WEBP ≤5MB<br/>lang_code, level CEFR, count 5–50, purpose, instruction"] --> Q["Kiểm tra đầu vào + giữ chỗ hạn mức<br/>(hoàn lại nếu thất bại)"]
    Q --> L{"deck_id đích cùng ngôn ngữ?"}
    L -- lệch --> E409["409 LANG_MISMATCH (trước khi trừ lượt)"]
    L -- ok --> S1["Bước 1 SELECT<br/>LLM chọn từ gốc (hỏi dư ~10%)"]
    S1 --> C1["Kiểm tra bằng mã:<br/>hệ chữ hợp lệ, trùng, đã có trong sổ"]
    C1 --> S2["Bước 2 ENRICH (song song, lô 25)<br/>phiên âm, nghĩa tiếng Việt, từ loại,<br/>câu ví dụ + bản dịch"]
    S2 --> C2["Kiểm tra bằng mã:<br/>từ loại chuẩn, phiên âm hợp lệ, ví dụ chứa từ khóa"]
    C2 --> S3["Bước 3 VERIFY (temperature 0)<br/>LLM kiểm duyệt: ok / fix / reject<br/>(best-effort theo ngân sách thời gian)"]
    S3 --> T{"đủ ≥ 80% số lượng?"}
    T -- "chưa, mode=topic, còn ≥ 22 s" --> S1
    T -- "đủ / hết thời gian" --> P["Trả bản xem trước + dropped + stages + usage"]
    P --> CM["POST /decks/from-generated<br/>(lưu thành sổ mới hoặc vào sổ có sẵn, idempotent)"]
```

- **Lý do 3 bước:** tách việc chọn từ, làm giàu thông tin và kiểm duyệt để mỗi lời gọi ngắn, dễ kiểm tra bằng mã và giảm lỗi định dạng. Ngân sách tổng `PIPELINE_BUDGET_SECONDS = 50` (dưới `read_timeout` 60 s của Kong); bước VERIFY chỉ chạy nếu còn ≥ 8 s, nếu không thẻ được trả kèm cảnh báo chưa kiểm duyệt. Tối đa 2 vòng (vòng bù khi thiếu nhiều).
- **Cấu hình theo ngôn ngữ** (`vocab_languages.py`, một nguồn sự thật cho 9 ngôn ngữ học được): dạng từ gốc (de/fr/es kèm mạo từ để học giống; ja dạng từ điển; zh chữ giản thể…), hệ chữ cho phép (lọc theo tên Unicode của ký tự, không tốn LLM), kiểu phiên âm (IPA cho en/de/fr/es/ru; pinyin cho zh; hiragana + romaji cho ja; romaja cho ko; RTGS cho th), cách tìm từ khóa trong câu có biến hình, và hệ số token cho chữ không phải Latin. Nghĩa và bản dịch ví dụ **luôn là tiếng Việt**; IELTS/TOEIC chỉ dành cho tiếng Anh.
- **Chống prompt injection:** dữ liệu người dùng đặt trong khối `<user_input>` (đã bỏ thẻ đóng/mở bên trong), đầu ra bị ép đúng JSON schema, chỉ các trường định nghĩa mới được giữ.
- **Nhà cung cấp LLM** (`llm_client.py`): thứ tự `VOCAB_LLM_PROVIDERS` (mặc định `groq,gemini,openai`), bỏ qua provider chưa có khóa. Mặc định `openai/gpt-oss-120b` trên Groq, `gemini-2.5-flash`, và endpoint tương thích OpenAI (`OPENAI_BASE_URL`, ví dụ vLLM). **Circuit breaker:** lỗi quota nghỉ 60 s, timeout 10 s, không khả dụng 15 s, sai model/khóa 600 s, quá lớn 300 s. JSON không hợp lệ thì thử lại một lần với `temperature=0`. Chỉ Gemini (và OpenAI-compatible khi `VOCAB_OPENAI_VISION=1`) xử lý ảnh.
- **Hạn mức/ngày** (`vocab_quota.py`, theo giờ Việt Nam, bảng `vocab_generation_usage`): `admin` 50 (`VOCAB_DAILY_LIMIT_ADMIN`), `student` 10 (`VOCAB_DAILY_LIMIT_STUDENT`), còn lại 3 (`VOCAB_DAILY_LIMIT_NORMAL`). Giữ chỗ trước khi sinh, hoàn lại nếu thất bại. Chưa chạy migration 003 thì hạn mức đếm trong bộ nhớ tiến trình. Kong còn giới hạn route này 6 req/phút, 60 req/giờ. Số lần sinh chạy đồng thời giới hạn bởi `VOCAB_MAX_CONCURRENT` (mặc định 4).
- **Số liệu đo** (Groq `gpt-oss-120b`, 20 chủ đề × 10 từ, đối chiếu một lời gọi (A) và pipeline 3 bước (B)): xem [evaluation/results/REPORT.md](evaluation/results/REPORT.md). Một vài số: B có 100% thẻ đúng schema trên ứng viên (A: 97,3%), ví dụ chứa từ khóa xấp xỉ nhau (98,0% so với 98,5%), reviewer sửa 18,6% thẻ; B tốn ~3,4 lần token/thẻ (379 so với 111) và ~2,3 lần thời gian (p50 5,2 s so với 2,2 s). Prompt injection thật: 19/20 payload đạt. Báo cáo ghi rõ mẫu nhỏ, một người chấm, và LLM-judge chỉ là tham khảo.

### 3.5. Thư viện bộ từ (clone-on-start)

Bộ hệ thống là một dòng `flashcard_decks` có `is_system=TRUE`, `user_id NULL`. Vì thẻ mang trạng thái FSRS riêng (`stability`, `due`) nên **không thể dùng chung thẻ giữa nhiều người**: khi người dùng bấm "Thêm vào sổ của tôi" (`POST /catalog/decks/{id}/clone`), dịch vụ **sao chép** thẻ sang một sổ riêng với trạng thái FSRS mới và `origin_deck_id` trỏ về bộ gốc. Chỉ mục UNIQUE `(user_id, origin_deck_id)` làm thao tác idempotent. Các API cá nhân không cho đọc/ghi bản ghi không có chủ (`_is_owner`); bộ hệ thống chỉ đọc qua `/catalog`, chỉ script `scripts/seed_catalog.py` mới ghi được. Nội dung bộ từ do chính pipeline AI sinh và **chưa có biên tập viên duyệt** (mô tả bộ ghi rõ điều này). Thư viện hiện chỉ có tiếng Anh.

### 3.6. Sổ là đơn vị ngôn ngữ

- Mọi thẻ cùng ngôn ngữ với sổ chứa nó (lệch → `409 LANG_MISMATCH`); không bao giờ đoán ngôn ngữ (thiếu/`auto` → `422 LANG_REQUIRED`, ngoài danh sách → `422 LANG_UNSUPPORTED`).
- Mỗi người tối đa một "sổ mặc định" mỗi ngôn ngữ (chỉ mục UNIQUE một phần), nơi lưu từ khi dịch mà chưa chọn sổ.
- `POST /cards/from-translation`: lưu từ Dịch thuật với `source_lang` bắt buộc, nghĩa tiếng Việt, chống trùng (`DUPLICATE_CARD`; `on_duplicate=update`), idempotent theo `client_request_id` (bộ nhớ, TTL 10 phút).
- `GET /languages` tổng hợp theo ngôn ngữ (số sổ, số thẻ, mới, đến hạn, hay quên, đã thuộc, sổ mặc định); `GET /languages/{code}/cards` lọc, sắp xếp, phân trang ở máy chủ; `POST /decks/{id}/language` xác nhận/đổi ngôn ngữ cả sổ (tính lại URL âm thanh).
- Dữ liệu cũ không bị gán ngôn ngữ: `lang_confirmed=FALSE` đến khi người dùng xác nhận.

### 3.7. Trò chơi ôn từ (`game_logic.py`, `game_service.py`)

Bốn trò (`match`, `speed`, `builder`, `shooter`), mỗi trò hai chế độ `relax` / `challenge`. Client chỉ gửi kết quả từng câu (`card_id`, đúng/sai, số lần sai, số gợi ý); **điểm, sao, XP do máy chủ tính**, ngôn ngữ lấy từ sổ.

| Trò | Điểm (rút gọn) | Điều kiện tối thiểu |
|---|---|---|
| Ghép cặp | mỗi cặp đúng `max(25, 100 − 15·min(lần sai,5))`; thưởng tốc độ ở chế độ challenge, tối thiểu 0,8 s/cặp | ≥ 4 thẻ |
| Đua 60 giây | `10 × hệ số combo` (×1 cho 3 câu đúng đầu, rồi ×2 … tối đa ×5) | ≥ 4 thẻ |
| Xếp chữ | `max(20, 100 − 25·gợi ý − 10·lần sai)`; chỉ ngôn ngữ chữ cái `en, de, fr, es, ru` | ≥ 4 thẻ |
| Bắn bóng nghĩa | đúng ngay `10 × combo`; đúng sau khi bắn sai `max(5, 10 − 3·lần sai)`; trôi mất 0 | ≥ 5 thẻ |

- XP = `10·đúng + 10·sao` (×1,5 ở challenge); cấp n cần `100·(n−1)²` XP.
- **Lịch ôn từ trò chơi (thận trọng):** chỉ thẻ *đã học và đã đến hạn*, mỗi thẻ tính lần xuất hiện đầu tiên; đúng ngay không gợi ý → Good(3); đúng nhưng thử lại/xem gợi ý → Hard(2); sai → Again(1); **không bao giờ Easy** (đoán trúng trong trò chơi chưa chứng minh nhớ lâu). Người chơi có công tắc "Tính vào lịch ôn" (`apply_review`).
- **Idempotent:** UNIQUE `(user_id, client_request_id)`; gửi lại thì phát lại kết quả cũ, không ghi/đổi lịch ôn lần hai. Ván được ghi **trước** khi đổi lịch ôn.
- Thiếu bảng (chưa chạy migration 006/007) → `503 MIGRATION_REQUIRED`.

### 3.8. Nhập Excel/CSV (`excel_importer.py`)

`POST /decks/{id}/import-excel` (`.xlsx .xls .csv .xlsm`): nhận diện tiêu đề cột theo bảng bí danh (Term/Từ vựng/Word…, Definition/Nghĩa/Meaning…, Phonetic/IPA, Part of speech/Từ loại, Example/Ví dụ…), khớp chính xác trước dấu `(` rồi bí danh dài nhất; không có tiêu đề thì ánh xạ theo vị trí cột. Khử trùng lặp hai cấp (trong file; so với sổ trong DB), `bulk_insert` theo lô 200, rồi publish `flashcard.created` cho từng thẻ mới. `GET /template` trả file mẫu `.xlsx`.

### 3.9. Tích hợp sự kiện (RabbitMQ)

| Hướng | Routing key | Nội dung | Ghi chú |
|---|---|---|---|
| Phát | `flashcard.created` | `{card_id, term, lang_code, user_id, phonetic}` | Khi tạo thẻ (API, import, lưu từ bản dịch…); `delivery_mode=PERSISTENT` |
| Nhận | `flashcard.audio_ready` | `{card_id, audio_url, term}` | Queue `flashcard_service_audio_ready` (durable); cập nhật `flashcards.audio_url` |

Exchange `chatbot_events` (topic, durable). Kết nối chạy ở nền với **vòng thử lại** (backoff 5 → 30 s) vì `depends_on` của Docker Compose chỉ đợi container; `RABBITMQ_DISABLED=1` bỏ qua broker (test/demo, khi đó không có âm thanh nền). Khi tạo thẻ, đường dẫn âm thanh được suy ra sẵn theo CAS (`/api/v1/translate/audio/terms/{lang}_{md5}.mp3`), file thật được sinh bất đồng bộ nên thẻ mới có thể chưa phát được ngay.

## 4. API

Tiền tố `/api/v1/flashcards` (cũng có `/api/flashcards`, `/api/v1`, `/api`: cùng router được gắn nhiều tiền tố cho tương thích). **Mọi route yêu cầu JWT** (qua Kong), kiểm quyền sở hữu theo `user_id` trong token.

| Nhóm | Endpoint |
|---|---|
| Sổ | `POST/GET /decks`, `PUT/DELETE /decks/{id}`, `POST /decks/{id}/language` |
| Thẻ | `GET /decks/{id}/cards`, `POST /cards`, `PUT/DELETE /cards/{id}`, `POST /cards/from-translation`, `POST /cards/{id}/verify-spelling` |
| Ôn tập | `POST /review`, `GET /decks/{id}/study-queue`, `GET /decks/{id}/study-stats`, `GET /stats/streak` |
| Ngôn ngữ | `GET /languages`, `GET /languages/{code}/cards` |
| AI sinh từ | `GET /vocabulary/quota`, `POST /vocabulary/generate`, `POST /vocabulary/generate-image`, `POST /decks/from-generated` |
| Thư viện | `GET /catalog/decks`, `GET /catalog/decks/{id}/preview`, `POST /catalog/decks/{id}/clone` |
| Nhập liệu | `GET /template`, `POST /decks/{id}/import-excel` |
| Trò chơi | `GET /games/stats`, `GET /games/{game}/cards`, `POST /games/sessions` |
| Âm thanh | `GET /tts` (sinh trực tiếp bằng edge-tts, không cache) |
| Sức khỏe | `GET /health` → `{fsrs, llm_providers[], supabase, rabbitmq}` (không trả giá trị khóa) |

Lỗi nghiệp vụ dùng `ApiError` → `{"ok": false, "error": {"code", "message", "data"?}}`. Các mã thường gặp: `LANG_MISMATCH` 409, `LANG_REQUIRED`/`LANG_UNSUPPORTED` 422, `DUPLICATE_CARD`, `MIGRATION_REQUIRED` 503, `INVALID_TOPIC` 400, `NO_CONTENT` 422, `LLM_BAD_OUTPUT` 502, `IMAGE_TOO_LARGE` 413, `UNSUPPORTED_IMAGE` 415.

> Nếu thiếu cột/bảng của migration, các API mới trả `503 MIGRATION_REQUIRED` kèm tên file cần chạy, API cũ vẫn hoạt động (xem [db/README.md](../../db/README.md)).

## 5. Dữ liệu

Bảng: `flashcard_decks`, `flashcards`, `review_logs`, `vocab_generation_usage`, `flashcard_game_sessions` ([ERD](../../db/README.md#4-sơ-đồ-quan-hệ-erd)). Client Supabase dùng chung (HTTP/1.1, pool) để tránh bắt tay TLS lại mỗi truy vấn. Truy vấn lớn phân trang theo `PAGE = 1000` do giới hạn của PostgREST.

## 6. Cấu hình

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `JWT_SECRET_KEY` | bắt buộc | ≥ 32 ký tự |
| `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` | — | DB |
| `RABBITMQ_HOST/PORT`, `RABBITMQ_DEFAULT_USER/PASS` | `rabbitmq`, `5672`, `guest/guest` (dev) | Broker |
| `RABBITMQ_DISABLED` | — | `1` = không dùng broker |
| `VOCAB_LLM_PROVIDERS` | `groq,gemini,openai` | Thứ tự provider |
| `GROQ_API_KEY`, `GEMINI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL_NAME` | — | Khóa/endpoint (không ghi vào tài liệu) |
| `VOCAB_GROQ_MODEL`, `VOCAB_GEMINI_MODEL` | `openai/gpt-oss-120b`, `gemini-2.5-flash` | Model |
| `VOCAB_LLM_TIMEOUT_SECONDS`, `VOCAB_MAX_CONCURRENT`, `VOCAB_OPENAI_VISION`, `VOCAB_VERIFY_ENABLED` | xem `.env.example` | Giới hạn thời gian/đồng thời, ảnh, bật tắt VERIFY |
| `VOCAB_DAILY_LIMIT_ADMIN/STUDENT/NORMAL` | `50/10/3` | Hạn mức AI/ngày |
| `CORS_ALLOW_ORIGINS` | localhost dev | Không dùng `*` |

## 7. Chạy và triển khai

- Service `flashcard-service` trong [docker-compose.yml](../../docker-compose.yml): giới hạn 0.4 CPU / 512 MB, `restart: unless-stopped`, phụ thuộc `rabbitmq`, không publish cổng.
- Image: `python:3.11-slim`; `uvicorn app.main:app --port 8005`; chưa có `HEALTHCHECK` trong Dockerfile.
- Chạy cục bộ: `cd services/flashcard_service && pip install -r requirements.txt && uvicorn app.main:app --port 8005 --reload` (đặt `RABBITMQ_DISABLED=1` nếu không có broker).
- Nạp bộ từ hệ thống: `python -m scripts.seed_catalog --list | (không tham số) | --only a,b | --replace | --draft | --publish` (cần migration 004 và khóa LLM).

## 8. Kiểm thử và đánh giá

Khoảng **442** hàm `test_` ở backend (đếm bằng `grep`; số ca chạy thực tế lớn hơn do tham số hóa; chưa chạy khi viết tài liệu) và các bộ test frontend liên quan trong `frontend/tests/` (ví dụ `StudySession`, `FlashcardDeckView`, `GenerateVocabModal`, `GamesHub`, `ShooterGame`, `useStudyQueue`, `gameLogic`).

| Nhóm | Nội dung |
|---|---|
| `tests/unit/` | FSRS (kèm `HAS_FSRS`), logic trò chơi, chuẩn hóa, hạn mức, LLM client (Groq/Gemini/OpenAI, circuit breaker), pipeline AI (kể cả 9 ngôn ngữ), tầng dữ liệu, ngôn ngữ, bảo mật |
| `tests/integration/` | API flashcard, vocabulary, catalog, languages, games, hồi quy |
| `tests/fixtures/` | `fake_supabase.py` (giới hạn 1000 dòng, ràng buộc UNIQUE/FK, cột thiếu do chưa migrate, tiêm lỗi), `fake_llm.py` |
| `evaluation/` | Đo chất lượng AI (thủ công, tốn quota LLM, không nằm trong CI) |

```bash
pytest services/flashcard_service/tests -v --cov=services/flashcard_service/app
# hoặc ./run_tests.sh flashcard   (Windows: run_tests.bat flashcard)
```

Kiểm chứng đầu-cuối qua Kong (script Playwright/HTTP): [scripts/e2e_flashcard/](../../scripts/e2e_flashcard/README.md).

## 9. Ghi chú kỹ thuật và giới hạn

- **Hạn mức nhà cung cấp LLM** là nút cổ chai thực tế (Groq/Gemini gói miễn phí giới hạn token/phút và yêu cầu/ngày); một lần sinh pipeline cần 3 lời gọi. Báo cáo đánh giá ghi nhận điều này.
- **Chất lượng AI chưa đo hàng loạt cho 8 ngôn ngữ ngoài tiếng Anh**; phiên âm do LLM sinh nên cho người dùng sửa tay; ngôn ngữ ít tài nguyên (Thái, Nga) có thể kém chính xác hơn.
- **Từ tiếng Anh lẫn trong bộ thẻ cùng chữ Latin** (de/fr/es) chỉ được chặn bằng bước kiểm duyệt LLM, không có kiểm tra bằng mã.
- **Bộ từ hệ thống do AI sinh, chưa biên tập viên duyệt** và chỉ có tiếng Anh.
- **Chưa có số thẻ cần ôn theo từng sổ** (`GET /decks` chỉ trả `cards_count`).
- **`/tts` riêng của flashcard-service** sinh âm thanh bằng edge-tts trực tiếp và không dùng kho CAS; đường chính cho âm thanh thẻ là event + MinIO của realtime-translation (cùng cơ chế voice map bản sao).
- **Bộ nhớ trong tiến trình** dùng cho idempotency của `from-translation`/`from-generated` (TTL 10 phút) và `in_memory_cards` dự phòng — không dùng chung giữa nhiều replica.
- **Edge-TTS là dịch vụ không chính thức**; khi Microsoft đổi cơ chế xác thực, âm thanh nền có thể ngừng (xem realtime-translation, `/health` báo `degraded`).
- Bản sao `utils/security.py` giống hệt ở chatbot, flashcard và realtime; sửa phải đồng bộ.
