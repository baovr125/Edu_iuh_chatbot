# Realtime Translation Service

Dịch vụ **dịch thời gian thực** cho sinh viên IUH: dịch từ/câu/đoạn văn giữa 10 ngôn ngữ, tự nhận diện ngôn ngữ nguồn, dịch theo chuyên ngành có từ điển thuật ngữ, phân tích nghĩa của từ trong ngữ cảnh, và tổng hợp giọng đọc (Text-to-Speech) kèm kho âm thanh dùng chung. Chạy tại cổng `8003`, truy cập qua [Kong](../../gateway/README.md) (`/api/v1/translate/*`).

**Tài liệu chuyên sâu trong thư mục này** (không lặp lại ở đây, README này chỉ tóm tắt và dẫn đường):

| Tài liệu | Nội dung |
|---|---|
| [LANGUAGE_DETECTION.md](LANGUAGE_DETECTION.md) | Chính sách, đường xử lý, cấu hình `DETECT_*`, hiệu chỉnh, số đo nhận diện ngôn ngữ |
| [DOMAIN_DETECTION.md](DOMAIN_DETECTION.md) | Dịch theo chuyên ngành, hợp đồng SSE, `decide_domain`, số đo chọn model |
| [MESSAGES_REVIEW.md](MESSAGES_REVIEW.md) | Danh sách thông báo/cảnh báo hiển thị cho người dùng |
| [tests/test_results/README.md](tests/test_results/README.md) | Báo cáo unit test và benchmark đã chạy (nguồn số liệu cho Chương 5) |
| [evaluation/probes/README.md](evaluation/probes/README.md) | Các script thăm dò dùng khi hiệu chỉnh |

## 1. Vấn đề giải quyết và chức năng

Sinh viên đọc tài liệu chuyên ngành bằng ngoại ngữ cần dịch nhanh, đúng thuật ngữ, nghe được phát âm và lưu từ vào sổ học. Dịch vụ đáp ứng:

| Chức năng | Endpoint chính |
|---|---|
| Dịch văn bản một lần, dịch **streaming** (SSE) | `POST /text`, `POST /stream` |
| Tự động nhận diện ngôn ngữ nguồn (`source_lang="auto"`) | `POST /detect` (và dùng chung trong `/text`, `/stream`) |
| Dịch theo 6 chuyên ngành + "Tự động nhận diện chuyên ngành" | `domain` trong `/text`, `/stream` |
| Phân tích từ trong ngữ cảnh (lemma, từ loại, nghĩa theo ngữ cảnh) | `POST /analyze_word` |
| Tra nhanh từ tiếng Anh; trích xuất thông tin thẻ từ vựng bằng LLM | `POST /lookup`, `POST /flashcard` |
| Phát âm TTS với kho âm thanh nội dung-định-địa-chỉ (CAS) | `GET /tts`, `GET /audio/{object}` |
| Quản trị từ điển thuật ngữ chuyên ngành | `/admin/dictionary*` |
| Sinh âm thanh nền khi có thẻ flashcard mới | Event RabbitMQ `flashcard.created` |

Ngôn ngữ hỗ trợ (cả nguồn lẫn đích): `en, de, zh, ja, ko, fr, es, ru, th, vi`.

## 2. Kiến trúc

```mermaid
flowchart TB
    FE[Frontend] -->|JWT| K[Kong]
    K --> RT

    subgraph RT["realtime-translation-service (FastAPI)"]
        direction TB
        R["routers/translation.py · admin_dictionary.py"]
        TS["translation_service.py<br/>điều phối dịch thường"]
        LD["language_detection.py<br/>fastText + Lingua + fusion"]
        DT["domain_translation.py<br/>domain_detection · domain_index · domain_llm"]
        LL["llm_service.py<br/>NLLB (CTranslate2) · Groq · Gemini"]
        WA["word_analysis_service.py<br/>spaCy · WordNet · Lesk"]
        TT["tts_service.py<br/>edge-tts"]
        CA["cache_service.py"]
        RC["rabbitmq_consumer.py"]
        R --> TS --> LD
        TS --> LL
        TS --> DT
        DT --> LL
        R --> WA --> LL
        R --> TT
        TS --> CA
        RC --> TT
    end

    CA --> RD[("Redis")]
    TT --> MN[("MinIO<br/>bucket flashcard-audios")]
    RC <--> MQ{{"RabbitMQ<br/>exchange chatbot_events"}}
    DT --> DB[("Supabase<br/>domain_dictionaries")]
    LL --> G1["Groq API"]
    LL --> G2["Gemini API"]
    TT --> EDGE["Microsoft Edge TTS"]
    MQ <--> FS[flashcard-service]
```

```text
services/realtime_translation_service/
├── app/
│   ├── main.py                   # lifespan (preload model, warm-up, sync từ điển, consumer), health
│   ├── routers/translation.py    # /text /stream /detect /analyze_word /lookup /flashcard /tts /audio
│   ├── routers/admin_dictionary.py   # CRUD + import từ điển (admin)
│   ├── schemas/translation.py    # request/response, LanguageDetectionDetails, DomainDetails
│   ├── services/
│   │   ├── translation_service.py    # dịch thường: nhận diện → cache → NLLB → Groq → Gemini
│   │   ├── llm_service.py            # nạp NLLB, stream_translation, extract_flashcard, LANG_MAP
│   │   ├── language_detection.py     # nhận diện ngôn ngữ (xem LANGUAGE_DETECTION.md)
│   │   ├── fasttext_detector.py      # bọc fastText lid.176
│   │   ├── domain_translation.py     # điều phối dịch chuyên ngành (xem DOMAIN_DETECTION.md)
│   │   ├── domain_detection.py       # prompt, parser giao thức, decide_domain
│   │   ├── domain_index.py           # chỉ mục từ điển trong RAM
│   │   ├── domain_llm.py             # stream Groq/Gemini + circuit breaker
│   │   ├── domain_service.py / domain_dict_service.py   # danh sách domain, đồng bộ từ điển → Redis
│   │   ├── word_analysis_service.py  # lemma/POS/WSD/WordNet
│   │   ├── dictionary_service.py     # Free Dictionary API (phiên âm tiếng Anh/Đức)
│   │   ├── tts_service.py            # bảng giọng, thử lại, health
│   │   ├── cache_service.py          # Redis: bản dịch, domain, URL âm thanh, version từ điển
│   │   ├── flashcard_extract.py      # prompt + chuẩn hóa kết quả thẻ từ vựng
│   │   ├── audio_generator.py / minio_client.py   # âm thanh từ điển (bucket dictionary-audio)
│   ├── utils/                    # minio_client (bucket flashcard-audios), html_parser, text_normalizer, security
│   ├── rabbitmq_consumer.py      # consume flashcard.created → TTS → publish flashcard.audio_ready
│   └── resources/vi_toneless_syllables.txt   # từ vựng tiếng Việt không dấu cho nhận diện
├── models/                       # lid.176.ftz, detect_calibration.json, nllb-200-distilled-600M-ct2-int8/
├── evaluation/                   # dataset, dev-gate, benchmark, probes, kết quả đo
├── tests/                        # unit/ integration/ e2e/ fixtures/ test_results/
├── scripts/                      # build_vi_lexicon.py, fit_detection_calibrator.py
├── Dockerfile · requirements.txt · requirements-dev.txt · download_model.py · verify_models.py
```

## 3. Luồng xử lý chi tiết

### 3.1. Dịch thường — `POST /text`

```mermaid
flowchart TD
    A["POST /text {text ≤ 1000 ký tự, source_lang, target_lang, domain}"] --> B["aresolve_source_language<br/>(auto → nhận diện; thủ công → dùng luôn)"]
    B -- "status ≠ detected" --> X["HTTP 400 LANG_UNCERTAIN / LANG_UNSUPPORTED /<br/>LANG_UNKNOWN / INVALID_INPUT (kèm ứng viên)"]
    B -- detected --> D{"domain khác rỗng và khác<br/>'Dịch thông thường (Mặc định)'?"}
    D -- có --> DM["dịch chuyên ngành (mục 3.3)"]
    D -- không --> C{"Redis: translation_v2_… (trans:)"}
    C -- HIT --> RET1["trả bản dịch, cached=true"]
    C -- MISS --> N["NLLB-200 (CTranslate2)<br/>bóc HTML → dịch các nút văn bản theo lô → ghép lại"]
    N -- lỗi --> GQ["Groq (GROQ_TRANSLATE_MODEL)"]
    GQ -- lỗi --> GM["Gemini (GEMINI_TRANSLATE_MODEL)"]
    GM -- lỗi --> E503["HTTP 503 Tất cả dịch vụ dịch tạm thời gián đoạn"]
    N --> W["ghi cache (TTL 24 giờ)"]
    GQ --> W
    GM --> W
    W --> RET2["trả bản dịch, cached=false, latency_ms"]
```

- **Khóa cache** `translation_v2_{src}_{tgt}_{domain}_{auto|direct}_v{phiên bản từ điển}_{SHA-256(NFC(text).strip())}`; lưu ở Redis với tiền tố `trans:`. Phân biệt chữ hoa/thường; phiên bản từ điển tăng khi admin sửa từ điển nên cache tự vô hiệu.
- **NLLB-200 distilled 600M** chạy bằng **CTranslate2**: tokenizer HuggingFace đặt `src_lang` (mã FLORES như `eng_Latn`, `vie_Latn`, bảng `LANG_MAP`), `translate_batch` với `target_prefix=[mã ngôn ngữ đích]`, bỏ token ngôn ngữ đầu rồi `decode`. Chạy trong `asyncio.to_thread` để không chặn event loop.
- **Thiết bị:** `NLLB_DEVICE` (`auto|cuda|cpu`). Trên GPU `compute_type=float16`, trên CPU `int8` (thư mục model là bản lượng tử hóa INT8; trên GPU CTranslate2 tải lên với kiểu tính toán float16). Nạp GPU lỗi thì thử lại trên CPU INT8. Model được nạp và chạy thử một câu ("Hello") ở `preload_models()` lúc khởi động.
- **Giữ nguyên HTML:** `HTMLTranslator` thay mỗi nút văn bản bằng chỗ giữ chỗ, chỉ dịch nội dung chữ, bỏ qua `script/style/code/pre`, rồi dựng lại HTML.
- Lỗi nhận diện ngôn ngữ trả mã có cấu trúc để UI cho người dùng chọn tay (chi tiết các `status` ở [LANGUAGE_DETECTION.md](LANGUAGE_DETECTION.md)).

### 3.2. Dịch streaming — `POST /stream` (SSE, tối đa 3000 ký tự)

Thứ tự sự kiện: `detection` → `resolved_source_lang` → (chế độ chuyên ngành) `domain` → `text`… → `warnings`; lỗi là `{"error", "code"}`; `{"event":"reset"}` xóa phần đã stream khi bản dịch LLM hỏng. Hợp đồng đầy đủ: [DOMAIN_DETECTION.md §2](DOMAIN_DETECTION.md#2-hợp-đồng-sse-của-stream).

Với **dịch thường**, nhánh NLLB không phát token mà trả **một sự kiện `text` chứa toàn bộ bản dịch** (NLLB dịch cả lô rồi mới trả); nhánh dự phòng Groq/Gemini mới stream từng đoạn. `/stream` thường **không** dùng cache bản dịch.

### 3.3. Dịch theo chuyên ngành

Sáu lĩnh vực cố định (`domain_service._PREDEFINED_DOMAINS`): Công nghệ Thông tin (IT), Y khoa / Sức khỏe, Kinh tế / Tài chính, Kỹ thuật Cơ khí, Luật / Pháp lý, Marketing; cộng chế độ `auto`.

```mermaid
flowchart TD
    S["nhận diện ngôn ngữ = detected"] --> C{"Redis domtrans:domain_v4_…"}
    C -- HIT --> OUT["phát lại domain + bản dịch + cảnh báo"]
    C -- MISS --> X{"từ/cụm ngắn khớp CHÍNH XÁC từ điển?"}
    X -- "auto: 1 domain" --> DICT["dùng bản dịch từ điển (không gọi LLM)"]
    X -- "auto: ≥ 2 domain" --> AMB["status=ambiguous + candidates (UI cho chọn)"]
    X -- "manual: có trong domain đã chọn" --> DICT
    X -- còn lại --> GL["quét thuật ngữ từ điển trong câu → glossary"]
    GL --> LLM["MỘT lời gọi LLM stream: Groq → Gemini<br/>(first-token timeout 10 s, tổng 40 s, circuit breaker)"]
    LLM -- "auto" --> DD["header 'DOMAIN: tên | CONF: x' → decide_domain"]
    LLM --> CHK{"bản dịch hỏng?<br/>(rỗng / '---' / sao chép nguyên văn)"}
    CHK -- hỏng --> NL["reset + NLLB"]
    LLM -- "mọi LLM lỗi" --> NL2["NLLB + cảnh báo FALLBACK_NLLB"]
```

- **Từ điển thuật ngữ:** bảng `domain_dictionaries(domain, word, translation, …)` trên Supabase; nạp vào Redis (`domain_dict:{domain}`) khi khởi động và dựng **chỉ mục trong RAM** (`DomainIndex`, làm mới sau 300 giây hoặc khi admin sửa). Thuật ngữ dài nhất thắng, không chồng lấn.
- **Glossary injection:** các thuật ngữ khớp được đưa vào system prompt để LLM dùng đúng bản dịch; sau khi dịch, hệ thống kiểm tra thuật ngữ nào thực sự xuất hiện (`applied_terms`).
- **`decide_domain`** không tin confidence tự khai của LLM (đo thấy bão hòa 0,95–1,0 kể cả khi sai): kiểm tra tên domain có trong danh sách, confidence ≥ `AUTO_DOMAIN_MIN_CONFIDENCE` (0,75), và đối chiếu bằng chứng từ điển; chi tiết ở [DOMAIN_DETECTION.md §3](DOMAIN_DETECTION.md#3-quyết-định-domain-decide_domain).
- Model chuyên ngành mặc định `qwen/qwen3.8-27b` trên Groq, dự phòng `gemini-2.5-flash` (`GROQ_DOMAIN_MODEL`, `GEMINI_DOMAIN_MODEL`, `DOMAIN_LLM_PROVIDERS`); số đo chọn model và kết quả nằm ở [DOMAIN_DETECTION.md §6](DOMAIN_DETECTION.md#6-dữ-liệu-đánh-giá-và-kết-quả-đo).

### 3.4. Nhận diện ngôn ngữ

Đường xử lý duy nhất cho `/text`, `/stream`, `/detect`. Tóm tắt (chi tiết và số đo ở [LANGUAGE_DETECTION.md](LANGUAGE_DETECTION.md)):

```mermaid
flowchart LR
    T["văn bản"] --> P["làm sạch: bóc HTML, bỏ URL/email,<br/>NFC, cắt 2000 ký tự"]
    P --> SP["script profile<br/>(Latin/Han/Kana/Hangul/Thai/Cyrillic…)"]
    SP --> R{"luật hệ chữ chắc chắn?"}
    R -- "Hangul→ko, Kana→ja, Thai→th" --> DEC
    R -- không --> FT["fastText lid.176 (top-5)"]
    FT --> LG["Lingua (35 ngôn ngữ)<br/>khi fastText chưa đủ chắc / văn bản ngắn / ngoài phạm vi"]
    LG --> FU["fusion có trọng số + bằng chứng độc lập<br/>(tiếng Việt có/không dấu, marker de/fr/es)"]
    FU --> MC["meta-confidence = sigmoid(Σ hệ số·đặc trưng)<br/>(detect_calibration.json)"]
    MC --> DEC["quyết định theo bucket độ dài<br/>+ lớp bảo vệ (độ tin cậy, margin, khối ngoài phạm vi)"]
    DEC --> ST["detected | uncertain | unsupported | unknown | invalid_input | system_error"]
```

**Chính sách then chốt:** chỉ trạng thái `detected` mới được dịch; mọi trạng thái khác dừng và yêu cầu người dùng chọn ngôn ngữ (kèm ≤ 3 ứng viên thuộc 10 ngôn ngữ hỗ trợ). Ngôn ngữ chọn thủ công luôn thắng. Kết quả được cache LRU trong RAM. Lúc khởi động `warm_up()` nạp fastText và Lingua.

### 3.5. Phân tích từ — `POST /analyze_word`

Input: câu ngữ cảnh `text` + từ được bôi đen `selected_text` (+ `source_lang`, `target_lang`).

1. Cache Redis (`wa_…` theo MD5 ngữ cảnh + từ).
2. Nếu nguồn không phải tiếng Anh, hoặc thiếu mô hình/WordNet → **dự phòng**: chỉ dịch từ bằng NLLB.
3. **spaCy** `en_core_web_sm`: tìm token khớp, lấy **lemma** và **POS**; ánh xạ POS sang WordNet (`a/v/n/r`).
4. **Word Sense Disambiguation** bằng thuật toán **Lesk** (`pywsd.simple_lesk`) trên câu ngữ cảnh → synset phù hợp ngữ cảnh; không xác định được thì lấy synset đầu tiên.
5. Lấy định nghĩa và tối đa 2 ví dụ cho synset ngữ cảnh và các synset còn lại (**WordNet**, NLTK).
6. **Dịch hàng loạt** các định nghĩa/ví dụ sang ngôn ngữ đích bằng NLLB (một `translate_batch`).
7. Trả `contextual_meaning` và `other_meanings`; ghi cache.

### 3.6. Text-to-Speech và kho âm thanh (CAS)

Hai đường sinh âm thanh, cùng dùng `tts_service` (Microsoft **edge-tts**, tốc độ −4%, thử lại `TTS_RETRIES=2` cách `TTS_RETRY_DELAY_S=0.4` giây) và cùng lưu trong bucket MinIO `flashcard-audios`:

```mermaid
flowchart TD
    subgraph A["GET /tts?text=&lang= (tra từ trực tiếp)"]
        A1["voice = resolve_voice(lang)"] --> A2["key = tts/{MD5(text.lower() + '_' + voice)}.mp3"]
        A2 --> A3{"tồn tại trong MinIO?"}
        A3 -- có --> A4["trả MP3 (X-Cache: HIT)"]
        A3 -- không --> A5["edge-tts → upload MinIO → cache URL trong Redis"]
        A5 --> A6["trả MP3 (X-Cache: MISS) · lỗi → 503 TTS_UPSTREAM_FAILED"]
    end
    subgraph B["Event flashcard.created (thẻ mới)"]
        B1["key = terms/{lang[:2]}_{MD5(lang[:2] + '_' + term.strip().lower())}.mp3"] --> B2{"tồn tại?"}
        B2 -- có --> B4["dùng lại (khử trùng lặp)"]
        B2 -- không --> B3["edge-tts → upload"]
        B3 --> B5["publish flashcard.audio_ready {card_id, audio_url, term}"]
        B4 --> B5
    end
```

- **Content-Addressable Storage:** khóa đối tượng được suy ra từ *nội dung* (ngôn ngữ + từ đã chuẩn hóa), không phải `card_id`; nhiều thẻ/nhiều người dùng chia sẻ một tệp âm thanh.
- **Bảng giọng** (`VOICE_MAP`): vi `vi-VN-HoaiMyNeural`, en `en-US-AriaNeural`, de `de-DE-KillianNeural`, zh `zh-CN-XiaoxiaoNeural`, ja `ja-JP-NanamiNeural`, ko `ko-KR-SunHiNeural`, fr `fr-FR-DeniseNeural`, es `es-ES-ElviraNeural`, ru `ru-RU-SvetlanaNeural`, th `th-TH-PremwadeeNeural`; mã vùng như `en-gb` có giọng riêng; ngôn ngữ lạ rơi về `en-US-AriaNeural`.
- `GET /audio/{object_name}` phát tệp trực tiếp từ MinIO (trả 204 nếu không có). Cả `/tts` và `/audio` **không yêu cầu JWT** (phát bằng thẻ `<audio>`), chỉ bị Kong giới hạn 100 req/phút.
- `/health` báo trạng thái TTS gần nhất (lần gọi thật gần nhất, không gọi mạng).

### 3.7. Tích hợp sự kiện (RabbitMQ)

| Thành phần | Giá trị |
|---|---|
| Exchange | `chatbot_events` (topic, durable) |
| Queue của service này | `realtime_tts_flashcard_generation` (durable), `prefetch_count=1` |
| Nhận | routing key `flashcard.created` — payload `{card_id, term, lang_code, user_id, phonetic}` từ [flashcard-service](../flashcard_service/README.md) |
| Phát | routing key `flashcard.audio_ready` — payload `{card_id, audio_url, term}`; flashcard-service nhận và cập nhật `flashcards.audio_url` |
| Chống quá tải | nghỉ 1 giây sau mỗi lần sinh (tránh bị Edge-TTS giới hạn) |

Kết nối RabbitMQ chỉ được thử **một lần** lúc khởi động (timeout `RABBITMQ_CONNECT_TIMEOUT`, mặc định 1,5 s), không có vòng thử lại; nếu broker chưa sẵn sàng thì consumer không chạy cho đến lần khởi động sau. Vì vậy `docker-compose.prod.yml` cho các service đợi RabbitMQ `service_healthy`.

### 3.8. Các endpoint phụ

- `POST /lookup`: dịch tiếng Anh → tiếng Việt cố định bằng đường `translate_text` và lấy phiên âm từ Free Dictionary API (`api.dictionaryapi.dev`).
- `POST /flashcard`: LLM (Groq JSON mode, dự phòng Gemini) trích xuất `word, phonetic, part_of_speech, meaning, …`; có `source_lang` thì dùng quy ước phiên âm theo ngôn ngữ (IPA cho en/de/fr/es/ru; Pinyin cho zh; romaji cho ja; Revised Romanization cho ko; RTGS cho th) và `normalize_result`; phiên âm bổ sung từ từ điển chỉ cho en/de.
- Quản trị từ điển (`/admin/dictionary`, admin): `GET` danh sách, `POST` thêm, `PUT /{id}` sửa, `DELETE /{id}`, `POST /bulk-delete`, `POST /import` (`.csv` hoặc `.json`, cột `domain, word, translation, [phonetic, pos]`). Mỗi thay đổi tăng phiên bản từ điển/domain (vô hiệu cache dịch) và đồng bộ lại Redis; sinh âm thanh cho mục từ điển chạy nền (bucket MinIO riêng `dictionary-audio`).

## 4. API

Tiền tố `/api/v1/translate` (và `/api/translate`). Mọi route yêu cầu JWT hợp lệ (`get_current_user_id`) **trừ** `/tts`, `/audio`.

| Method | Path | Body chính | Ghi chú |
|---|---|---|---|
| POST | `/text` | `text` (1–1000), `source_lang` (`auto` hoặc mã), `target_lang`, `domain?`, `source_lang_hint?` | `data`: `translated_text, cached, latency_ms, warning, resolved_source_lang, detection, domain, warnings[]` |
| POST | `/stream` | như `/text`, `text` tối đa 3000 | SSE (`EventSourceResponse`) |
| POST | `/detect` | `text` (1–3000), `source_lang_hint?` | HTTP 200 với chi tiết; `invalid_input` → 400, `system_error` → 503 |
| POST | `/analyze_word` | `text`, `selected_text`, `source_lang`, `target_lang` | |
| POST | `/lookup` | `word` | EN→VI |
| POST | `/flashcard` | `word`, `context`, `domain?`, `source_lang?` | `target_lang` chỉ `vi` |
| GET | `/tts` | query `text`, `lang` | MP3; `204` nếu văn bản rỗng/chỉ dấu câu |
| GET | `/audio/{object_name}` | — | MP3 từ MinIO |
| GET/POST/PUT/DELETE | `/api/v1/admin/dictionary…` | — | **admin** |
| GET | `/health`, `/health/live`, `/health/ready` | — | readiness: Redis, Supabase, NLLB, fastText, Lingua, providers, TTS |

Cấu trúc lỗi nhận diện ngôn ngữ: `{"ok": false, "detail": "...", "error": {"code", "message", "detection": {...}}}`. `readiness` trả 503 khi vừa không có NLLB vừa không có khóa LLM; `degraded` khi thiếu fastText/Lingua/NLLB nhưng còn đường dịch.

## 5. Dữ liệu và lưu trữ

| Nơi | Dùng cho |
|---|---|
| Redis | `trans:` (bản dịch), `trans_warn:`, `domtrans:` (bản dịch chuyên ngành), `domain_dict:{domain}` (từ điển), `tts_url:` (URL âm thanh, 7 ngày), bộ đếm phiên bản `global_dict_ver`, `domain_ver:{domain}` |
| MinIO `flashcard-audios` | MP3 phát âm: `tts/…`, `terms/…` |
| MinIO `dictionary-audio` | Âm thanh mục từ điển (đọc công khai) |
| Supabase `domain_dictionaries` | Từ điển thuật ngữ (nguồn thật), UNIQUE `(domain, word)` |
| RAM | Chỉ mục từ điển, cache nhận diện ngôn ngữ (LRU), model NLLB/fastText/Lingua/spaCy |

## 6. Cấu hình

Mẫu đầy đủ ở [.env.example](../../.env.example). Không ghi khóa thật vào tài liệu.

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `JWT_SECRET_KEY` | bắt buộc | ≥ 32 ký tự |
| `NLLB_MODEL_DIR`, `NLLB_DEVICE` | `/app/models/nllb-200-distilled-600M-ct2-int8`, `auto` | Model và thiết bị (`cuda`/`cpu`) |
| `FASTTEXT_LID_MODEL` | `models/lid.176.ftz` | Model nhận diện ngôn ngữ |
| `DETECT_*` | xem LANGUAGE_DETECTION.md | Ngưỡng nhận diện |
| `GROQ_API_KEY`, `GEMINI_API_KEY` | — | LLM cho dịch dự phòng và chuyên ngành |
| `GROQ_TRANSLATE_MODEL`, `GEMINI_TRANSLATE_MODEL` | `llama-3.1-8b-instant`, `gemini-2.5-flash` | Dự phòng dịch thường |
| `DOMAIN_LLM_PROVIDERS`, `GROQ_DOMAIN_MODEL`, `GEMINI_DOMAIN_MODEL`, `AUTO_DOMAIN_MIN_CONFIDENCE`, `DOMAIN_LLM_*_TIMEOUT_SECONDS` | xem DOMAIN_DETECTION.md | Chế độ chuyên ngành |
| `TTS_RETRIES`, `TTS_RETRY_DELAY_S` | `2`, `0.4` | edge-tts |
| `REDIS_HOST/PORT`, `MINIO_ENDPOINT`, `MINIO_ACCESS_KEY`, `MINIO_SECRET_KEY`, `MINIO_SECURE`, `MINIO_PUBLIC_URL` | xem compose | Hạ tầng |
| `RABBITMQ_HOST/PORT`, `RABBITMQ_DEFAULT_USER/PASS`, `RABBITMQ_CONNECT_TIMEOUT` | xem compose | Broker |
| `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` | — | Từ điển |
| `TESTING=1` | — | Bỏ qua nạp model/consumer khi chạy test |

## 7. Chạy và triển khai

- Service `realtime-translation-service` trong [docker-compose.yml](../../docker-compose.yml): `gpus: all`, `NLLB_DEVICE=cuda`, giới hạn 2 CPU / 3,5 GB, phụ thuộc `redis`, `minio`, `rabbitmq`.
- Image: `python:3.11-slim` + thư viện CUDA 12 cho CTranslate2; tải model NLLB lúc **build** (`download_model.py`, kiểm bằng `verify_models.py`); cài WordNet/OMW và `en_core_web_sm`. Model nhận diện `lid.176.ftz` được `download_model.py` tải về `models/` của service (tải model NLLB từ Hugging Face `JustFrederik/nllb-200-distilled-600M-ct2-int8`); khi chạy cục bộ, `fasttext_detector` còn tìm thêm bản dùng chung ở `services/models/lid.176.ftz`.
- Máy GPU ~6 GB: lớp phủ [docker-compose.lowvram.yml](../../docker-compose.lowvram.yml) chuyển NLLB sang CPU INT8 (chậm hơn; độ trễ chưa đo trong file đó).
- Chạy cục bộ:
  ```bash
  cd services/realtime_translation_service
  pip install -r requirements.txt
  python download_model.py
  uvicorn app.main:app --port 8003 --reload
  ```
- Khởi động: `validate_security_config` → `init_minio` → nạp & warm-up NLLB → `warm_up` nhận diện ngôn ngữ → nạp spaCy/NLTK → đồng bộ từ điển vào Redis → bật consumer RabbitMQ.

## 8. Kiểm thử và đánh giá

Khoảng **299** hàm `test_` (đếm bằng `grep`, chưa chạy khi viết tài liệu).

| Nhóm | Nội dung |
|---|---|
| `tests/unit/` | nhận diện ngôn ngữ (`test_language_detection`, `test_detection_status`), chuyên ngành (`test_domain_detection`, `test_domain_translation`, `test_domain_support_units`), thuật ngữ (`test_terminology_backend`), TTS (`test_tts_service`, `test_voice_resolver`), CAS (`test_cas_deduplication`), Redis cache, phân tích từ, bảo mật |
| `tests/integration/` | `/text`, `/detect`, `/stream`, domain, flashcard extract, hồi quy dịch |
| `tests/e2e/test_terminology_ui.py` | Kiểm thử giao diện thuật ngữ (kèm ảnh chụp trong `tests/e2e/screenshots/`) |
| `evaluation/` | tạo bộ dữ liệu dev/val/holdout, `dev_gate.py`, `run_detection_benchmark.py`, `run_domain_raw.py`, `analyze_domain_raw.py`, benchmark độ trễ/dự phòng/chất lượng dịch, `locustfile.py` |

```bash
cd services/realtime_translation_service
python -m pytest tests/unit tests/integration -q
# từ gốc repo: ./run_tests.sh realtime   (Windows: run_tests.bat realtime)
```

Số liệu đã đo (độ chính xác nhận diện, F1 chuyên ngành, độ trễ token đầu, …) có file nguồn trong [LANGUAGE_DETECTION.md §5](LANGUAGE_DETECTION.md#5-số-đo-đã-có-chạy-trên-máy-phát-triển-cpu), [DOMAIN_DETECTION.md §6](DOMAIN_DETECTION.md#6-dữ-liệu-đánh-giá-và-kết-quả-đo) và [tests/test_results/](tests/test_results/README.md). Các tài liệu đó tự ghi rõ đây là **tín hiệu phát triển** trên bộ dữ liệu nhỏ, không phải đánh giá chính thức. Một số báo cáo trong `tests/test_results/README.md` còn đang ở trạng thái "đang chạy"/"chưa viết" (chất lượng dịch, độ trễ streaming, dự phòng).

## 9. Ghi chú kỹ thuật và giới hạn

- **Model Groq mặc định cho dịch dự phòng** (`llama-3.1-8b-instant`) được ghi nhận trả 404 với khóa hiện tại ([DOMAIN_DETECTION.md §7](DOMAIN_DETECTION.md#7-giới-hạn-và-việc-chưa-làm)); đường dự phòng thường sẽ rơi tiếp sang Gemini rồi báo 503. Đổi bằng `GROQ_TRANSLATE_MODEL`.
- **Quota LLM** (Groq/Gemini) là trần cứng cho mọi người dùng; circuit breaker chỉ áp dụng cho chế độ chuyên ngành.
- **Nhận diện** chỉ chọn một ngôn ngữ chủ đạo cho cả đoạn; ngôn ngữ họ hàng ngắn (sv/da/nb, bg/uk↔ru, es↔pt↔it) có thể bị nhầm hoặc abstain.
- **Từ điển chuyên ngành** nhỏ (con số 246 mục trong tài liệu chuyên sâu là lúc đo) và chưa có từ nào thuộc hai domain nên nhánh `ambiguous` mới chỉ test bằng dữ liệu giả lập.
- **Hai client MinIO** (`app/services/minio_client.py` cho bucket `dictionary-audio`, `app/utils/minio_client.py` cho `flashcard-audios`) tồn tại song song; client sau tự tạo bucket ngay khi import module.
- **`/tts` và `/audio` công khai** (chỉ giới hạn tốc độ), đánh đổi để dùng thẻ `<audio>`.
- **Consumer RabbitMQ không có vòng thử lại** khi kết nối thất bại lúc khởi động.
- **Bản sao `utils/security.py`** giống hệt ở chatbot, flashcard và realtime; sửa phải đồng bộ.
- `REALTIME_TRANSLATION_AUDIT.md` (08/10/2026) là báo cáo audit tại thời điểm đó; nội dung có thể đã thay đổi theo code và **không** được dùng làm nguồn xác nhận trạng thái hiện tại nếu chưa đối chiếu.
