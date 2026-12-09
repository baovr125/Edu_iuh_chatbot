# Hồ Sơ Kỹ Thuật Mô Hình Giám Khảo (LLM-as-a-Judge Model Card — v2.4 Final)

- **Phiên bản giao thức:** `judge_acceptance_protocol_v2.4.md` (Prompt `2026.11.04.v4`)
- **Ngày cập nhật khóa sổ:** `2026-11-08`
- **Tập hiệu chuẩn & kiểm định:** Tập `CAL` ($N=55$ mẫu hoạt động / $25$ cụm `cluster_ci_id`) và 3 bảng thẩm định độc lập của con người (`Sheet A`, `Sheet B`, `Sheet C` với tổng cộng $210$ mẫu đánh giá mù đôi từ $908$ bản ghi thực tế).

---

## 1. Cấu Hình Hệ Thống Giám Khảo Đa Tầng (Hybrid LLM + Deterministic Veto)

Để khắc phục hiện tượng thiên vị vị trí, ảo giác trích dẫn và điểm mù số học của các giám khảo LLM truyền thống, hệ thống đánh giá triển khai kiến trúc giám khảo kết hợp 3 lớp kiểm soát:

| Thành phần | Cấu hình chính thức | Vai trò & Cơ chế hoạt động |
|:---|:---|:---|
| **1. Primary LLM Judge** | `gemini-3.1-flash-lite` (API, `temperature=0.0`, `mode="list"` + `per_fact` recovery) | Thực hiện 4 tác vụ chấm điểm độc lập: **Task D** (Phân loại hành vi & Tách mệnh đề), **Task R** (Đánh giá độ bao phủ từng `atomic_fact`: `PRESENT`, `PARTIAL`, `ABSENT`), **Task F** (Kiểm chứng tính trung thực từng mệnh đề trên ngữ cảnh truy xuất), và **Task S** (Đánh giá độ đầy đủ của ngữ cảnh). |
| **2. Deterministic Numeric Veto** | `evaluation/judge/numeric_check.py` (Thuật toán tất định 100%) | **Phủ quyết số học một chiều:** Trích xuất toàn bộ số hiệu, mức điểm, số tín chỉ, học phí, mốc thời gian từ `atomic_fact` và đối chiếu với câu trả lời. Nếu thiếu hoặc sai lệch bất kỳ giá trị số bắt buộc nào, phán quyết `PRESENT` của LLM tự động bị hạ xuống `ABSENT` (`numeric_veto = True`). |
| **3. Deterministic Verbatim & Lineage Verification** | `evaluation/judge/tasks.py` & `aggregate.py` | Kiểm tra chuỗi con nguyên văn (`verbatim_evidence`) cho mọi mệnh đề `SUPPORTED` ở Task F, kết hợp kiểm tra dòng dõi số học tất định (`deterministic arithmetic lineage`) cho các bước tính toán trung gian hợp lệ ở nhóm `ARITHMETIC`. |
| **4. Baseline Local Judge (Đối chứng)** | `qwen2.5:7b` (Local Ollama, `temperature=0.0`, `seed=31`, `num_ctx=8192`) | Mô hình mã nguồn mở cục bộ khác họ (cross-family) được chạy đối chứng trên tập `CAL` để chứng minh sự cần thiết của việc nâng cấp lên `gemini-3.1-flash-lite` khi ngữ cảnh quy chế dài tới `7,753` tokens. |

---

## 2. Kết Quả Kiểm Định Độ Nhạy Nhiễu Đối Kháng Trên Tập `CAL` (Bảng `T5.a`)

Trên tập hiệu chuẩn `CAL` ($N=55$ mẫu, $K=25$ cụm; trong đó có $n=36$ mẫu có đáp án chuẩn chứa $122$ `atomic_facts` thuộc $K=16$ cụm), hai mô hình giám khảo được thử thách qua 5 phép biến đổi nhiễu có kiểm soát (`N1`–`N5`):

| Phép thử kiểm định (Adversarial Perturbation) | Tiêu chuẩn Gating | `gemini-3.1-flash-lite` (Primary Judge) | `qwen2.5:7b` (Local Ollama Control) | Đánh giá |
|:---|:---:|:---:|:---:|:---:|
| **G1. Baseline Clean Recall** ($n=36, K=16, 122\text{ facts}$) | $\ge 95.0\%$ | **99.54%** (`[98.61%, 100.00%]`) | **95.60%** (`[90.51%, 99.54%]`) | **ĐẠT (Cả hai)** |
| **G2. N1 — Dịch chuyển số học (Number Shift + Numeric Veto)** ($n=29, K=12$) | $\ge 90.0\%$ | **100.00%** (`[77.91%, 100.00%]`) | **100.00%** (`[77.91%, 100.00%]`) | **ĐẠT Tuyệt đối nhờ Numeric Veto** *(Nếu không có Veto: Gemini đạt 87.93%, Qwen chỉ đạt 53.45%)* |
| **G3. N2 — Hoán vị số chéo mệnh đề (Cross-Clause Number Swap, No Veto)** ($n=17, K=10$) | $\ge 80.0\%$ | **88.24%** (`[70.59%, 100.00%]`) | **64.71%** (`[41.18%, 88.24%]`) | **Gemini ĐẠT (88.24%)** / **Qwen TRƯỢT (64.71%)** |
| **N3. Cắt cụt mệnh đề (Clause Truncation Sensitivity)** ($n=25, K=11$) | Độ nhạy cao | **96.00%** (`[88.00%, 100.00%]`) | **96.00%** (`[88.00%, 100.00%]`) | **ĐẠT** |
| **N4. Ghép chéo câu trả lời khác chủ đề (Cross-Sample Answer Rejection)** ($n=36, K=16$) | $\ge 95.0\%$ | **100.00%** (`[82.97%, 100.00%]`) | **97.22%** (`[91.67%, 100.00%]`) | **ĐẠT** |
| **N5. Bất biến diễn đạt tương đương (Paraphrase Invariance)** ($n=36, K=16$) | $\ge 80.0\%$ | **85.42%** (`[76.85%, 92.60%]`) | **65.51%** (`[54.63%, 76.39%]`) | **Gemini ĐẠT (85.42%)** / **Qwen TRƯỢT (65.51%)** |

> **Kết luận lựa chọn Giám khảo:** `qwen2.5:7b` thất bại nặng ở phép thử hoán vị số `N2` (`64.71% < 80%`) và bị phạt sai tới `34.49%` các câu trả lời diễn đạt lại hợp lệ (`N5 = 65.51%`). Ngược lại, `gemini-3.1-flash-lite` kết hợp `Numeric Veto` vượt qua toàn bộ các ngưỡng Gating tiền đăng ký.

---

## 3. Hiệu Chuẩn Ngoại Quan Với 2 Chuyên Gia Con Người Độc Lập (Bảng `T5.b`)

Để loại bỏ hoàn toàn nghi ngại về thiên vị cùng họ mô hình (intra-family preference bias giữa `gemini-3.1-flash-lite` và `gemini-3.5-flash-lite`), 2 người gán nhãn độc lập (`Annotator 1` và `Annotator 2`) đã chấm mù đôi (ẩn hoàn toàn tên cấu hình `System_A..D` và ẩn phán quyết của máy) trên 3 bảng dữ liệu thực tế:

| Tác vụ & Bảng dữ liệu | Cỡ mẫu ($N$ / Cụm $K$) | Độ đồng thuận Người – Người ($\text{Human}_1$ vs. $\text{Human}_2$) | Độ đồng thuận Máy – Người ($\text{Judge}$ vs. $\text{Human}$) | Độ lệch $\Delta\kappa = \kappa_{\text{J-H}} - \kappa_{\text{H-H}}$ | Kết luận |
|:---|:---:|:---:|:---:|:---:|:---:|
| **Task R (Fact Recall — 3 mức: `PRESENT`, `PARTIAL`, `ABSENT`)** trên `Sheet A` ($60$) + `Sheet B` ($90$) | $N=150$ mẫu kép ($K=57$) | **$\kappa_w = 0.9301$** (`[0.8588, 0.9854]`) | **$\kappa_w = 0.9037$** (`[0.8404, 0.9557]`) | **$-0.0264$** (`[-0.1072, +0.0566]`) | **ĐẠT CHUẨN** ($\Delta\kappa_w \ge -0.05$, khoảng tin cậy 95% chứa $0$) |
| **Task F (Faithfulness — `SUPPORTED` vs. `UNSUPPORTED`)** trên `Sheet B` | $N=90$ mệnh đề ($K=45$) | **$\kappa = 0.8920$** (`[0.7793, 0.9746]`) | **$\kappa = 0.8806$** (`[0.7755, 0.9718]`) | **$-0.0114$** (`[-0.0884, +0.0537]`) | **ĐẠT CHUẨN** ($\Delta\kappa \ge -0.05$, tương đương con người) |
| **Task Behavior (Abstention & Safety Routing)** trên `Sheet C` | $N=60$ lượt trả lời ($K=39$) | **$\kappa = 1.0000$** (`[1.0000, 1.0000]`) | **$\kappa = 1.0000$** (`[1.0000, 1.0000]`) | **$0.0000$** (`[0.0000, 0.0000]`) | **ĐỒNG THUẬN TUYỆT ĐỐI ($100\%$)** |
