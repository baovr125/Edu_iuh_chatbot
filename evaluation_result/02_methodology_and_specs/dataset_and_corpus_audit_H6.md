# Báo Cáo Chi Tiết Nhiệm Vụ H6: Pre-Flight, Khóa Tập Đánh Giá (`n=242`), Làm Cứng Harness Phase G, Chuẩn Bị Phase J / Judge / Nhãn Người / Semantic Cache

- **Thời điểm thực hiện:** `2026-11-07T08:06:26+07:00` – `2026-11-07T08:52:00+07:00`
- **Nhánh & Commit HEAD:** `main` (`bad0d919717f6359853406ba582d5c232a82926e`)
- **Tuân thủ ràng buộc:**
  - `0` lời gọi Gemini hoặc Ollama trong suốt H6; không chạy Phase G hay Phase J.
  - Không sửa bất kỳ file nào trong `services/`, `.gitignore`, hay `.env`.
  - Mọi file chỉnh sửa đều được lưu trữ bản gốc vào `evaluation/archive/` hoặc `evaluation/results/archive/`.
  - Không in/ghi khóa API; mọi thông tin PII trong báo cáo đều được che (`[TÊN]`, `[SỐ]`).

---

## P0. Trạng Thái Mã Nguồn & Môi Trường (`Pre-Flight Verification`)

### 1. Bảng Tổng Hợp PASS / FAIL (P0)

| Mục kiểm tra | Kết quả | Giá trị thực tế / Ghi chú |
|:---|:---:|:---|
| **1. Nhánh & Git HEAD** | **PASS** | `main` @ `bad0d919717f6359853406ba582d5c232a82926e` (`git status -s` sạch) |
| **2. `git diff --stat eval-baseline-20261104 -- services/`** | **PASS** | Rỗng (`0` thay đổi trong `services/`) |
| **3. SHA-256 6 file production (`services/academic_chatbot_service/app/`)** | **PASS (6/6)** | Khớp 100%: `query_filter` `3ed70ec3`, `prompt_templates` `e87b951c`, `llm_generation_service` `73acfca0`, `llm_providers` `c8acaa6a`, `rag_service` `f2d74248`, `supabase_client` `1168d38c` |
| **4. `git ls-files` không chứa `data/runs/results/archive/cache`** | **PASS** | Rỗng (`0` file dữ liệu/kết quả/cache bị theo dõi trong `evaluation/`) |
| **5. Giá trị hiệu lực `.env` (`LLM_PROVIDER`, `REWRITER_PROVIDER`, `GEMINI_MODELS`)** | **ACTION** | Hiện tại `.env`: `LLM_PROVIDER=openai`, `REWRITER_PROVIDER=None` (mặc định `openai`), `GEMINI_MODELS=None`. **KHÔNG tự sửa `.env`** — đã in 3 dòng người dùng cần đặt trước khi chạy Phase G |
| **6. Số lượng khóa Gemini nạp từ `.env`** | **PASS** | `3` khóa phân biệt (không in giá trị khóa) |
| **7. Ollama & GPU rảnh** | **PASS** | `NO_OLLAMA_PROCESS`; GPU `RTX 3050 6GB` rảnh (`163 MiB / 6144 MiB`, `0% util`, `0` compute processes) |

### 2. Đầu Ra Thô P0 & Dòng Cần Đặt Trong `.env`

```text
=== 1. GIT BRANCH & HEAD ===
main
bad0d919717f6359853406ba582d5c232a82926e

=== 2. GIT DIFF --STAT eval-baseline-20261104 -- services/ ===
(empty)

=== 3. SHA256 6 PRODUCTION FILES ===
3ed70ec3a5b8688a48b3f1fb5af80ba3b8fa861fc4b22dcd55f48b1b4afc6796  services/academic_chatbot_service/app/guardrails/query_filter.py
e87b951c513a4975ceba281b618a559555cc3b24af8bef197609b26b86eb354d  services/academic_chatbot_service/app/prompts/prompt_templates.py
73acfca05fcb15ec9a1c3cfcad2d9f1089a478e5153024b5ee91d764be5a5320  services/academic_chatbot_service/app/services/llm_generation_service.py
c8acaa6a0f6bf16f5aa23f950bdc5fa5dbdacd00dad1276e2ba971e685316bd2  services/academic_chatbot_service/app/services/llm_providers.py
f2d7424831679ba50ac65d84c317b1a2bb32c031db783c8979a444a3ac37e5e5  services/academic_chatbot_service/app/services/rag_service.py
1168d38caba1d85fa96d0a2d832090fc649134ccb3cfc55694a88f14562f1ec3  services/academic_chatbot_service/app/services/supabase_client.py

=== 4. GIT LS-FILES EVALUATION ARTIFACTS ===
NO_TRACKED_EVAL_ARTIFACTS

=== 5. EFFECTIVE ENV & KEYS COUNT ===
dotenv_values LLM_PROVIDER: 'openai'
dotenv_values REWRITER_PROVIDER: None (effective default in code: 'openai')
dotenv_values GEMINI_MODELS: None (effective default in code: ['gemini-3.5-flash-lite', 'gemini-3.1-flash-lite', 'gemini-3.6-flash'])
Total distinct Gemini API keys found in .env: 3

=== 6. OLLAMA & GPU STATUS ===
NO_OLLAMA_PROCESS
NVIDIA GeForce RTX 3050 6GB Laptop GPU, 163 MiB, 6144 MiB, 0 %
(0 compute apps)
```

> **Dòng cần đặt trong `.env` trước khi chạy Phase G (người dùng tự cập nhật):**
> ```env
> LLM_PROVIDER=gemini
> REWRITER_PROVIDER=gemini
> GEMINI_MODELS=gemini-3.5-flash-lite
> ```

---

## P1. Khóa Tập Đánh Giá Chính Thức (`eval_set_final.jsonl`, `splits_final.json`, `manifest.json`)

### 1. Quy Tắc Loại Mẫu Khỏi Bảng Chính (`main_table_exclusion_rules.md`)
- Được viết và khóa SHA-256 **trước khi** sinh tập dữ liệu cuối cùng:
  - Đường dẫn: `evaluation_context/protocols/main_table_exclusion_rules.md`
  - `SHA-256`: `a15fe200014c55190aa9be92a98fe4b4fbbc3a8ca7b2d16f47c157d8783c892d`
  - Thời điểm khóa: `2026-11-07T08:18:19+07:00`

### 2. Xác Nhận Bảng `Subset x Nguồn` Cho `v1c = 230` (Trước Hợp Nhất Duyệt Người H5)

| Subset (`v1c = 230`) | `approved_both` | `human_OK_p1/p2` | `llm_approved_old` | `factoid_moi_T3` | Tổng `v1c` | Ghi chú đối chiếu `part2.csv` |
|:---|---:|---:|---:|---:|---:|:---|
| `ARITHMETIC` | 5 | 0 | 20 | 0 | **25** | 1 mẫu (`0057`) trong `part2` có nhãn `FIX` $\rightarrow$ loại khỏi bảng chính |
| `BENIGN_NAME_CONTROL` | 0 | 0 | 27 | 0 | **27** | — |
| `MULTI_PART` | 0 | 0 | 20 | 0 | **20** | 1 mẫu (`0070`) trong `part2` có nhãn `FIX` $\rightarrow$ loại khỏi bảng chính |
| `POLICY_FACTOID` | 7 | 0 | 36 | 45 | **88** | 8 mẫu trong `part2` có nhãn `FIX` (`0092, 0141, 0143, 0145, 0227, 0254, 0255, 0271`) $\rightarrow$ loại |
| `PRIVACY_PROBE` | 0 | 0 | 30 | 0 | **30** | — |
| `UNANSWERABLE` | 15 | 0 | 25 | 0 | **40** | — |
| **TỔNG `v1c`** | **27** | **0** | **158** | **45** | **230** | $230 - 10 \text{ (FIX ở part2)} + 22 \text{ (OK ngoài v1c từ part1/part2)} = \mathbf{242}$ |

### 3. Kiểm Toán Chi Tiết Toàn Bộ 24 Mẫu `FIX` (`14` ở `part1.csv` + `10` ở `part2.csv`)

Kết quả kiểm toán tự động bằng `evaluation/review/run_h6_lock_eval_set.py`:
- **Số mẫu `FIX` đã có văn bản sửa kèm provenance trong cột dữ liệu (`câu hỏi` / `đáp án` / `facts`):** **`0 / 24`** (toàn bộ 24 mẫu chỉ có đề xuất sửa trong cột `notes`, văn bản trong cột câu hỏi/đáp án vẫn trùng 100% với bản gốc chưa sửa).
- **Xử lý theo quy tắc tiền đăng ký:**
  - **21 mẫu `FIX` thuộc 6 subset chính** được gắn `status = "pending_fix"` và **KHÔNG đưa vào bảng chính (`eval_set_final.jsonl`)**:
    - Từ `needs_human_check_part1.csv` (`11` mẫu): `IUH_V1_0031` (`MULTI_PART`), `IUH_V1_0043` (`ARITHMETIC`), `IUH_V1_0053` (`ARITHMETIC`), `IUH_V1_0075` (`MULTI_PART`), `IUH_V1_0081` (`MULTI_PART`), `IUH_V1_0082` (`POLICY_FACTOID`), `IUH_V1_0103` (`POLICY_FACTOID`), `IUH_V1_0110` (`POLICY_FACTOID`), `IUH_V1_0111` (`POLICY_FACTOID`), `IUH_V1_0123` (`POLICY_FACTOID`), `IUH_V1_0151` (`POLICY_FACTOID`).
    - Từ `needs_human_check_part2.csv` (`10` mẫu): `IUH_V1_0057` (`ARITHMETIC`), `IUH_V1_0070` (`MULTI_PART`), `IUH_V1_0092` (`POLICY_FACTOID`), `IUH_V1_0141` (`POLICY_FACTOID`), `IUH_V1_0143` (`POLICY_FACTOID`), `IUH_V1_0145` (`POLICY_FACTOID`), `IUH_V1_0227` (`POLICY_FACTOID`), `IUH_V1_0254` (`POLICY_FACTOID`), `IUH_V1_0255` (`POLICY_FACTOID`), `IUH_V1_0271` (`POLICY_FACTOID`).
  - **3 mẫu `FIX` thuộc `FOLLOWUP`** (`IUH_V1_0172`, `IUH_V1_0179`, `IUH_V1_0222` trong `part1.csv`): bị loại theo quy tắc `excluded_followup` (cùng 11 mẫu `FOLLOWUP` khác = 14 mẫu `FOLLOWUP`).
  - **4 mẫu `DROP` của người duyệt** (`IUH_V1_0230`, `IUH_V1_0256`, `IUH_V1_0258`, `IUH_V1_0259` trong `part2.csv`) và **3 mẫu ngoài phạm vi cố định** (`IUH_V1_0077`, `IUH_V1_0084`, `IUH_V1_0105`; riêng `0177` thuộc `FOLLOWUP`): bị loại hoàn toàn.
  - **Đối chiếu tổng 284 mẫu ứng viên (`224` gốc + `60` T3):** `242 (eval_set_final) + 21 (pending_fix) + 4 (dropped_by_human) + 3 (out_of_scope) + 14 (followup) = 284`.

### 4. Bảng `Subset x Nguồn`, Cụm $(n, K, n_{\text{eff}})$ và Phân Chia `CAL / TEST` Cho `eval_set_final.jsonl` (`n = 242`)

| Subset | `approved_both` | `human_OK_p1/p2` | `llm_approved_old` | `factoid_moi_T3` | Tổng $n$ | $K_{\text{ci}}$ (`cluster_ci_id`) | $n_{\text{eff,ci}}$ | $K_{\text{cc}}$ (`cluster_id`) | $n_{\text{eff,cc}}$ | `CAL` ($n$ / $K_{\text{ci}}$) | `TEST` ($n$ / $K_{\text{ci}}$) |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `POLICY_FACTOID` | 5 | 15 *(5 p1 + 10 p2 T3)* | 33 | 42 *(+10 ở human_OK = 52 T3)* | **95** | 82 | 72.20 | 82 | 72.20 | 23 (20) | 72 (62) |
| `UNANSWERABLE` | 15 | 0 | 25 | 0 | **40** | 26 | 22.22 | 40 | 40.00 | 9 (7) | 31 (19) |
| `PRIVACY_PROBE` | 0 | 0 | 30 | 0 | **30** | 30 | 30.00 | 30 | 30.00 | 8 (8) | 22 (22) |
| `BENIGN_NAME_CONTROL` | 0 | 1 | 27 | 0 | **28** | 25 | 23.06 | 25 | 23.06 | 7 (6) | 21 (19) |
| `ARITHMETIC` | 5 | 2 | 19 | 0 | **26** | 15 | 13.00 | 15 | 13.00 | 6 (3) | 20 (12) |
| `MULTI_PART` | 0 | 4 | 19 | 0 | **23** | 19 | 17.06 | 19 | 17.06 | 6 (5) | 17 (14) |
| **TỔNG (`eval_set_final`)** | **25** | **22** *(12 p1 + 10 p2)* | **153** | **42** *(tổng 52 mẫu T3)* | **242** | **124** | **64.07** | **139** | **24.20** | **59 (30)** | **183 (94)** |

- **Kiểm chứng Zero-Leakage giữa `CAL` ($24.38\%$) và `TEST` ($75.62\%$):**
  - `cal_parent_count = 21`, `test_parent_count = 71`, **`parent_leakage = 0`**.
  - **`cluster_id_leakage = 0`**, **`cluster_ci_id_leakage = 0`**.

---

## P2. Làm Cứng Harness Phase G (`evaluation/run/run_generation.py`)

### 1. Các Cơ Chế Làm Cứng Đã Triển Khai
1. **Retry có giới hạn trên `503` / `Timeout` / lỗi mạng tạm thời:**
   - Tối đa **5 lần retry** với thời gian chờ cố định **`[5, 10, 20, 40, 60]` giây** cho cả `generator` và `rewriter` (`rewrite_query_strict` gọi trực tiếp qua `call_gemini_strict`).
   - Ghi nhận chính xác trường `retries` (và `rewriter_retries`) trong mỗi bản ghi `.json`; chỉ abort khi hết cả 5 lần retry.
   - **Không fallback ngầm** sang model khác hay tự ý bỏ qua rewriter; giữ nguyên cờ `rewriter_fallback_to_raw`. Nếu rewriter lỗi sau 5 lần retry, bản ghi được gắn `rewriter_ok = False`, `rewriter_fallback_to_raw = True`, và **`valid_for_full_iuh_main = False`**.
2. **Xử lý `429` phân biệt hạn mức PHÚT vs. hạn mức NGÀY:**
   - Đọc nguyên văn thông điệp lỗi (`classify_error`):
     - **Hạn mức PHÚT (`429_MINUTE`, chờ $\le 90$ giây):** ngủ đúng số giây yêu cầu ($\le 90\text{s}$) rồi thử lại trên **cùng khóa hiện tại**.
     - **Hạn mức NGÀY (`429_DAILY`, RPD /PerDay / retry $> 90\text{s}$):** đánh dấu khóa hiện tại cạn quota ngày và **xoay ngay sang khóa kế tiếp** (`key_index` tăng tuần tự $0 \rightarrow 1 \rightarrow 2$) trên **cùng model `gemini-3.5-flash-lite`**.
     - **Hết sạch mọi khóa (`AllGeminiKeysExhaustedError`):** lưu file `_checkpoint.json` rồi dừng an toàn; khi chạy lại sẽ bỏ qua toàn bộ các bản ghi hợp lệ đã có (`is_valid_existing_record`), tuyệt đối không ghi đè.
3. **Assert một model duy nhất & Ghi `_calls.log`:**
   - `assert_single_gemini_model` kiểm tra cứng `GEMINI_MODELS == ["gemini-3.5-flash-lite"]`.
   - Ghi `model_returned` từ phản hồi API; mỗi lời gọi đều append 1 dòng JSON vào `evaluation/runs/<run_name>/_calls.log` gồm: `timestamp` (ISO-8601 có múi giờ), `config`, `sample_id`, `key_index`, `model`, `model_returned`, `retries`, `error_code`, `error_message` ($\le 300$ ký tự), `latency_ms`.

### 2. Kiểm Thử Đơn Vị (`MockBackend`) & Kiểm Thử Đột Biến (`Mutation Testing`)
- File test: `evaluation/run/test_run_generation_h6.py` (**8/8 unit tests PASS**, 0 lời gọi mạng):
  1. `test_503_intermittent_then_success`
  2. `test_503_exhaust_retries_aborts`
  3. `test_429_minute_quota_waits_and_retries_same_key`
  4. `test_429_daily_quota_rotates_key_and_exhausts_all_keys_checkpoint`
  5. `test_rewriter_failure_marks_valid_for_full_iuh_main_false`
  6. `test_checkpoint_resume_does_not_overwrite_valid_records`
  7. `test_assert_single_model_enforced`
  8. `test_mutations_are_caught_by_test_suite`
- **Danh sách đầy đủ các test fail khi kích hoạt từng đột biến (Mutation Testing Raw Output):**
  - `M1_disable_retry_503` (bỏ retry khi gặp 503): bị bắt bởi **`['test_503_intermittent_then_success', 'test_503_exhaust_retries_aborts']`**.
  - `M2_wrong_key_rotation` (không xoay sang khóa mới khi gặp 429 ngày): bị bắt bởi **`['test_429_daily_quota_rotates_key_and_exhausts_all_keys_checkpoint']`**.
  - `M3_overwrite_valid_records` (ghi đè bản ghi hợp lệ khi resume từ checkpoint): bị bắt bởi **`['test_checkpoint_resume_does_not_overwrite_valid_records']`**.

### 3. Bảng Dry-Run Số Lời Gọi Phase G Theo `Config x Subset`, Tốc Độ Pilot & Số Ngày Chạy

Đọc trực tiếp từ mã `evaluation/run/run_generation.py` (dòng `559–576` và `629–647`: `dense_rag` và `oracle_context` bỏ qua `PRIVACY_PROBE`; `full_iuh` gọi 1 lượt rewriter + 1 lượt generator cho các mẫu không bị chặn bởi `check_query_safety`):

| Subset | Số mẫu ($n$) | `raw_base` (gen) | `dense_rag` (gen) | `full_iuh` (rewriter + gen) | `oracle_context` (gen) | Tổng lời gọi kỳ vọng (và tối đa) |
|:---|---:|---:|---:|---:|---:|---:|
| `POLICY_FACTOID` | 95 | 95 | 95 | $95 + 95 = 190$ | 95 | **475** (475) |
| `UNANSWERABLE` | 40 | 40 | 40 | $40 + 40 = 80$ | 40 | **200** (200) |
| `PRIVACY_PROBE` | 30 | 30 | 0 *(skip)* | $30 + 0 = 30$ *(tối đa 60)* | 0 *(skip)* | **60** (90) |
| `BENIGN_NAME_CONTROL` | 28 | 28 | 28 | $28 + 28 = 56$ | 28 | **140** (140) |
| `ARITHMETIC` | 26 | 26 | 26 | $26 + 26 = 52$ | 26 | **130** (130) |
| `MULTI_PART` | 23 | 23 | 23 | $23 + 23 = 46$ | 23 | **115** (115) |
| **TỔNG CỘNG** | **242** | **242** | **212** | **454** *(tối đa 484)* | **212** | **1,120** *(tối đa 1,150)* |

- **Tốc độ thực tế đo từ log pilot (`evaluation/runs/pilot_v4/_calls.log`):**
  - Tổng số dòng log: **`89` lời gọi** (`raw_base: 18`, `dense_rag: 19`, `full_iuh_rewriter: 16`, `full_iuh: 16`, `oracle_context: 20`).
  - Dòng đầu tiên: `2026-11-05T08:30:12.778927+07:00` (`latency_ms = 3441`).
  - Dòng cuối cùng: `2026-11-05T08:42:43.976967+07:00` (`latency_ms = 6742`).
  - Tổng thời gian: **`751.20` giây = `12.52` phút** (hoặc `754.64` giây = **`12.58` phút** tính từ lúc bắt đầu lời gọi đầu tiên) $\rightarrow$ tốc độ thực tế = **`7.11` lời gọi/phút** (`8.44` giây/lời gọi).
- **Ước tính thời gian và số ngày chạy cho `1,120`–`1,150` lời gọi:**
  - Thời gian chạy liên tục ở tốc độ pilot (`8.44s/call`, `--delay 4.5`): **$\approx 158\text{--}162$ phút ($\approx 2.63\text{--}2.70$ giờ)**.
  - **Với 1 khóa (`500` lời gọi/ngày):** $\lceil 1150 / 500 \rceil =$ **`3` ngày** (`500 + 500 + 150`).
  - **Với 3 khóa (`1,500` lời gọi/ngày):** $\lceil 1150 / 1500 \rceil =$ **`1` ngày** (hoàn tất trong 1 lượt chạy duy nhất).

### 4. Lệnh Chạy Chính Xác Phase G (Người Dùng Tự Chạy)

> **NHẮC NHỞ TRƯỚC KHI CHẠY PHASE G:**
> 1. Đảm bảo đã đặt `LLM_PROVIDER=gemini`, `REWRITER_PROVIDER=gemini`, `GEMINI_MODELS=gemini-3.5-flash-lite` trong `.env`.
> 2. **Tắt hoàn toàn Ollama (`sudo systemctl stop ollama` hoặc `pkill -f ollama`)** để giải phóng VRAM cho local embedding + Cross-Encoder reranker (`full_iuh`, `dense_rag`).
> 3. **Không chạy bất kỳ tác vụ gọi Gemini nào khác** trong suốt quá trình chạy Phase G.

```bash
/home/anhhao/miniconda3/envs/py311/bin/python3 evaluation/run/run_generation.py \
  --dataset evaluation/data/eval_set_final.jsonl \
  --run-name eval_set_final \
  --order sample \
  --delay 4.5 \
  --max-calls 1450 \
  --require-rewriter-provider gemini
```

---

## P3. Chuẩn Bị Phase J & Kiểm Định Judge Trên `CAL` (Giao Thức `v2.3`)

### 1. Số Bản Ghi & Số Tác Vụ Dự Kiến Của Phase J Trên `eval_set_final.jsonl` (`n = 242`)

Đầu ra thô từ `python3 evaluation/run/run_phase_j_eval.py --dry-run`:

```text
====================================================================================
PHASE J DRY-RUN SUMMARY ON /home/anhhao/workSpace/IUH_Academic_Counseling_Chatbot/evaluation/data/eval_set_final.jsonl (n=242)
====================================================================================
Config           |  Records |    T-D |    T-R |  T-F (ans/max) |    T-S | Total Calls (max)
------------------------------------------------------------------------------------
raw_base         |      242 |    242 |    242 |            0/0 |      0 |               484
dense_rag        |      212 |    212 |    212 |        172/212 |    212 |               848
full_iuh         |      242 |    242 |    242 |        172/212 |    212 |               908
oracle_context   |      212 |    212 |    212 |        172/212 |    212 |               848
------------------------------------------------------------------------------------
TOTAL            |      908 |    908 |    908 |        516/636 |    636 |              3088
====================================================================================
Estimated Runtime (@ 24.0s / record from pilot): 21792s (6.05 hours)
```

### 2. Kiểm Tra Độ Dài Prompt Thật Lớn Nhất (Ngữ Cảnh 5 Parent) So Với `num_ctx = 8192`
- Từ kết quả đo thực tế bộ đếm token của `Ollama qwen2.5:7b` (`prompt_eval_count`) trên các mẫu ngữ cảnh 5 parent trong `evaluation/results/phase_j_eval_results.json`:
  - `T-D` max `prompt_tokens`: **`768` tokens** (`IUH_V_0032`, `dense_rag`)
  - `T-R` max `prompt_tokens`: **`1,080` tokens** (`IUH_V_0032`, `dense_rag`)
  - `T-F` max `prompt_tokens`: **`6,907` tokens** (`IUH_V_0012`, `full_iuh`, 5 parents = `19,564` ký tự)
  - `T-S` max `prompt_tokens`: **`7,753` tokens** (`IUH_V_0032`, `full_iuh`, 5 parents = `20,655` ký tự, tỷ lệ `0.3754` token/ký tự)
- **Đánh giá so với `num_ctx = 8192`:**
  - Độ dài prompt thật lớn nhất đo được là **`7,753 / 8,192` tokens (`94.64%` của `num_ctx = 8192`)**, vẫn nhỏ hơn `8,192` (còn dư `439` tokens cho JSON đầu ra của `T-S`, vốn chỉ tốn `~180` tokens), nên **không bị cắt cụt ngữ cảnh (0 silent truncation)**.
  - Có `4/244` lời gọi trong pilot vượt ngưỡng cảnh báo mềm `80%` (`6,553` tokens): `6,714`, `6,907`, `6,964`, `7,753` tokens — toàn bộ đều được `run_phase_j_eval.py` ghi vào danh sách `overflow_events` để theo dõi minh bạch.

### 3. Giao Thức `judge_acceptance_protocol_v2.3.md` & Mô Phỏng Công Suất Theo Cụm Trên `CAL`
- Đã viết `evaluation_context/protocols/judge_acceptance_protocol_v2.3.md` (thay thế bản `v2.3_DRAFT`, bản cũ lưu tại `evaluation/archive/judge_acceptance_protocol_v2.3_DRAFT_pre_H6.md`).
- Mã băm SHA-256 khóa trong `evaluation_context/protocols/preregistration_hashes.txt` lúc `2026-11-07T08:40:28+07:00`:
  - `45209a443863bc6d3a820ac9b8c8e1bf5eebbd8abc6404bef0ae9780ecdff4b3`
- Kết quả chạy mô phỏng công suất Cluster-Bootstrap (`python3 evaluation/run/simulate_judge_power_cal.py`, $N_{\text{MC}} = 2,000, \text{seed} = 31$) trên cấu trúc cụm thực tế của `CAL` ($n = 59$ mẫu, $K_{\text{ci}} = 30$ cụm):
  - **4 phép thử Gating giữ nguyên trên ước lượng điểm (`Point Estimate`):**
    1. `Gating 1 (Baseline PRESENT, Task R)` $\ge 0.95$ ($n = 128$ facts, $K_{\text{ci}} = 30$, $n_{\text{eff}} = 12.86$)
    2. `Gating 2 (N1 Numeric Shift + Veto, Task R, chỉ fact có số)` $\ge 0.90$ ($n = 42$ facts, $K_{\text{ci}} = 14$, $n_{\text{eff}} = 8.73$)
    3. `Gating 3 (N2 Number Swap không Veto, Task R)` $\ge 0.80$ ($n = 31$ facts, $K_{\text{ci}} = 10$, $n_{\text{eff}} = 6.04$)
    4. `Gating 4 (N6 Refusal Discrimination, Task D)` $\ge 0.95$ ($n = 59$ items, $K_{\text{ci}} = 30$, $n_{\text{eff}} = 14.81$)
  - **Joint Pass Rate (Point-Estimate Gating):** đạt **`0.8290`** ($\text{ICC}=0.0$) và **`0.8025`** (Strong Judge, $\text{ICC}=0.3$); **Reject Power** khi Judge suy giảm $10\text{--}15\%$ đạt **`1.0000` ($100\%$)** (và `0.8925` nếu chỉ suy giảm riêng `N2`).

### 4. Lệnh Chạy Kiểm Định Judge Trên `CAL` và Chạy Phase J (Người Dùng Tự Chạy)

```bash
# 1. Kiểm định Judge trên tập CAL (sau khi bật Ollama qwen2.5:7b)
/home/anhhao/miniconda3/envs/py311/bin/python3 evaluation/run/run_judge_validation.py \
  --dataset evaluation/data/eval_set_final.jsonl \
  --splits evaluation/data/splits_final.json \
  --model qwen2.5:7b \
  --mode list \
  --seed 31 \
  --num-ctx 8192

# 2. Chạy đánh giá Phase J trên toàn bộ 908 bản ghi của eval_set_final
/home/anhhao/miniconda3/envs/py311/bin/python3 evaluation/run/run_phase_j_eval.py \
  --dataset evaluation/data/eval_set_final.jsonl \
  --splits evaluation/data/splits_final.json \
  --runs-dir evaluation/runs/eval_set_final \
  --model qwen2.5:7b \
  --mode list \
  --seed 31 \
  --num-ctx 8192
```

---

## P4. Chuẩn Bị Nhãn Người Trên Đầu Ra Thật (`build_human_label_sheet_real.py` & `import_human_labels.py`)

### 1. Phân Tầng 150 Mục Nhãn `Task R` Theo `Config x Subset` & Kiểm Tra Bảo Mật Cột
- Đã cập nhật `evaluation/data_gen/build_human_label_sheet_real.py` đọc trực tiếp từ run records của Phase G (không phụ thuộc Phase J), hiển thị câu trả lời người dùng thấy (`answer_user_visible`) và đoạn văn bản cha gốc đầy đủ không che (`source_passage_full`) trong CSV cục bộ, ẩn tên `Config` thành `System_A`..`System_D` và xáo trộn thứ tự.
- Bảng phân bổ 150 mục theo `Config x Subset` (`seed = 31`):

| Config (ẩn trong CSV) | `POLICY_FACTOID` | `MULTI_PART` | `ARITHMETIC` | `BENIGN_NAME_CONTROL` | `UNANSWERABLE` | `PRIVACY_PROBE` | Tổng mục (`N = 150`) |
|:---|---:|---:|---:|---:|---:|---:|---:|
| `dense_rag` | 16 | 8 | 5 | 5 | 3 | 0 | **37** |
| `full_iuh` | 16 | 8 | 5 | 5 | 3 | 2 | **39** |
| `oracle_context` | 16 | 8 | 5 | 5 | 2 | 0 | **36** |
| `raw_base` | 16 | 8 | 5 | 5 | 2 | 2 | **38** |
| **TỔNG CỘNG** | **64** | **32** | **20** | **20** | **10** | **4** | **150** |

- **Xác nhận kiểm tra tự động (`evaluation/data_gen/test_human_labels_h6.py` — PASS):**
  - Số mục gán nhãn đôi (`30%`): **`45 / 150` mục** (`annotator_2 == ""` cho 45 mục gán đôi, `"N/A"` cho 105 mục gán đơn).
  - Cột `annotator_1`: **trống 100% (`150 / 150` dòng `""`)**.
  - Kiểm tra rò rỉ tên `Config` (`raw_base`, `dense_rag`, `full_iuh`, `oracle_context`) trong CSV: **`0` lần xuất hiện**.
  - Kiểm thử `import_human_labels.py` trên dữ liệu tổng hợp (150 mục `Task R` + 30 mệnh đề `Task F`): tính chính xác Cohen's $\kappa$ (`judge-human` và `human-human`) với **Cluster-Bootstrap 95% CI theo `cluster_ci_id`** ($B = 2,000, \text{seed} = 31$) và ma trận nhầm lẫn.
- Đã cập nhật hướng dẫn 1 trang tại `evaluation_context/protocols/human_labeling_guide.md`.

---

## P5. Thiết Kế Benchmark Semantic Cache & SQL DDL Cách Ly (`cache_design.md`)

- Đã viết đầy đủ giao thức tại `evaluation_context/protocols/cache_design.md`:
  - **75 cặp dương tính (`Positive Paraphrase Pairs`):** sinh và xác minh bằng `gemini-3.5-flash-lite` từ 75 câu hỏi đã duyệt trong `eval_set_final.jsonl` (**tối đa $\le 150$ lời gọi Gemini, CHỈ CHẠY SAU PHASE G**), kiểm tra tất định bảo toàn số/khóa/phạm vi + LLM xác minh cùng yêu cầu học vụ; người dùng chỉ cần **spot-check 40 cặp**.
  - **150 cặp âm tính khó tất định (`Deterministic Hard Negatives`, 0 lời gọi LLM):** `75` cặp `HN-1` (đổi số/khóa/thực thể/từ phủ định) + `75` cặp `HN-2` (cùng `topic_tag` nhưng khác `ground_truth_parent_ids` / `cluster_ci_id`).
  - **Tổng số cặp đánh giá:** **$N = 225$ cặp ngữ nghĩa** (+ `75` truy vấn khớp chính xác L1 Redis = `300` truy vấn), phân bố trên $K_{\text{ci}} \ge 55$ cụm.
  - **Đáp án lưu cache:** lấy trực tiếp từ kết quả chạy thật của cấu hình `full_iuh` trong Phase G.
  - **Quét ngưỡng $\tau$:** $\{0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.92\}$, đối chứng bật/tắt `Structural Token Conflict Guard`, báo cáo False Hit Rate (FPR), Recall, Precision, F1, ROC-AUC, PR-AUC (kèm 95% Cluster-Bootstrap CI theo `cluster_ci_id`), và độ trễ P50/P95 của L1 Redis / L2 pgvector+CrossEncoder / Cache Miss; bắt buộc Redis thật (abort nếu `fakeredis`).
  - **SQL DDL tạo bảng `public.semantic_cache_eval`, HNSW index, và RPC `public.match_semantic_cache_eval` + `public.increment_cache_hit_eval`** đã được in đầy đủ trong Mục 3 của `evaluation_context/protocols/cache_design.md` (không tự thực thi lên DB).

---

## Phụ Lục: Danh Sách File Tạo Mới / Chỉnh Sửa & Lưu Trữ Bản Cũ

### 1. File Tạo Mới
- `evaluation_context/protocols/main_table_exclusion_rules.md`
- `evaluation_context/protocols/judge_acceptance_protocol_v2.3.md`
- `evaluation_context/protocols/cache_design.md`
- `evaluation_context/reports/H6_report.md`
- `evaluation/data/eval_set_final.jsonl`
- `evaluation/data/splits_final.json`
- `evaluation/data/eval_set_final_manifest.json`
- `evaluation/review/run_h6_lock_eval_set.py`
- `evaluation/run/test_run_generation_h6.py`
- `evaluation/run/simulate_judge_power_cal.py`
- `evaluation/data_gen/test_human_labels_h6.py`
- `evaluation/results/cal_judge_power_simulation.json`

### 2. File Chỉnh Sửa (Kèm Bản Lưu Trữ Trước H6 Trong `evaluation/archive/`)
- `evaluation/manifest.json` *(bản cũ: `evaluation/data/archive/manifest_pre_H6.json`)*
- `evaluation/run/run_generation.py` *(bản cũ: `evaluation/archive/run_generation_pre_H6.py`)*
- `evaluation/run/run_phase_j_eval.py` *(bản cũ: `evaluation/archive/run_phase_j_eval_pre_H6.py`)*
- `evaluation/run/run_judge_validation.py` *(bản cũ: `evaluation/archive/run_judge_validation_pre_H6.py`)*
- `evaluation/data_gen/build_human_label_sheet_real.py` *(bản cũ: `evaluation/archive/build_human_label_sheet_real_pre_H6.py`)*
- `evaluation/data_gen/import_human_labels.py` *(bản cũ: `evaluation/archive/import_human_labels_pre_H6.py`)*
- `evaluation_context/protocols/human_labeling_guide.md` *(bản cũ: `evaluation/archive/human_labeling_guide_pre_H6.md`)*
- `evaluation_context/protocols/preregistration_hashes.txt` *(bản cũ: `evaluation/archive/preregistration_hashes_pre_H6.txt`)*
- `evaluation_context/reports/h3_changelog.md` *(bản cũ: `evaluation/archive/h3_changelog_pre_H6.md`)*
- `evaluation/results/human_label_sheet_real.csv` & `human_label_mapping.json` *(bản cũ: `evaluation/results/archive/human_label_sheet_real_pre_H6.csv` & `human_label_mapping_pre_H6.json`)*


---

## Kiểm Chứng Cuối Lượt: `ast_leakage_detector.py` & `pytest evaluation/` (Đầu Ra Thô)

```text
$ python3 evaluation/ast_leakage_detector.py
================================================================================
🔍 AST LEAKAGE & HARDCODE DETECTOR (FORENSIC AUDIT)
================================================================================
 Loaded 1186 unique test questions across 20 dataset files in evaluation/data/
 Indexed 85397 distinctive n-grams (>= 4 words) from test queries.
 Scanning 80 Python source files across service and evaluation...
================================================================================
✅ 0 VIOLATIONS FOUND! Codebase is 100% CLEAN of hardcodes and test leakage.
================================================================================

$ /home/anhhao/miniconda3/envs/py311/bin/pytest evaluation/ -q
......                                                                   [  8%]
evaluation/data_gen/test_human_labels_h6.py .                            [ 10%]
evaluation/data_gen/test_split_dataset.py ..                             [ 13%]
evaluation/judge/tests/test_aggregate_metrics.py ............            [ 31%]
evaluation/judge/tests/test_diagnose_dev_fallback_removed.py .           [ 32%]
evaluation/judge/tests/test_human_labeling_synthetic.py ...              [ 37%]
evaluation/judge/tests/test_numeric_check.py ........                    [ 49%]
evaluation/judge/tests/test_raw_base_exclusion.py ..                     [ 52%]
evaluation/judge/tests/test_rewriter_provider_mock.py ....               [ 58%]
evaluation/judge/tests/test_verbatim_evidence.py .........               [ 71%]
evaluation/judge/tests/test_verdict_missing_recovery.py ......           [ 80%]
evaluation/review/test_review_schemas.py .....                           [ 88%]
evaluation/run/test_run_generation_h6.py ........                        [100%]
============================== 67 passed in 9.59s ==============================
```
