#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import os
import sys
import re
import json
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, os.path.join(ROOT, "services", "academic_chatbot_service"))
from dotenv import load_dotenv
load_dotenv(os.path.join(ROOT, ".env"))

from supabase import create_client

def main():
    client = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
    
    print("=== 1. TẢI TOÀN BỘ DOCUMENT_PARENTS TỪ SUPABASE ===")
    parents = {}
    start = 0
    while True:
        rows = client.table("document_parents").select("id,document_id,header_path,content,metadata").range(start, start + 999).execute().data or []
        for r in rows:
            parents[r["id"]] = r
        if len(rows) < 1000:
            break
        start += 1000
    print(f"Tổng số document_parents tải về: {len(parents)}")

    v1_path = os.path.join(ROOT, "evaluation", "data", "v1_candidates.jsonl")
    v1_samples = []
    with open(v1_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                v1_samples.append(json.loads(line))
    print(f"Tổng số mẫu trong v1_candidates.jsonl: {len(v1_samples)}")

    # ----------------------------------------------------
    # CHECK 1: evidence_spans là chuỗi con của parent gold
    # ----------------------------------------------------
    print("\n=== CHECK 1: EVIDENCE_SPANS LÀ CHUỖI CON CỦA PARENT GOLD ===")
    failed_spans = []
    for s in v1_samples:
        p_ids = s.get("ground_truth_parent_ids", [])
        spans = s.get("evidence_spans", [])
        if not spans:
            continue
        parent_texts = [parents.get(pid, {}).get("content", "") for pid in p_ids if pid in parents]
        for idx, span in enumerate(spans):
            span_clean = span.strip()
            if not span_clean:
                continue
            # Must be substring of at least one parent
            if not any(span_clean in p_txt for p_txt in parent_texts):
                failed_spans.append({
                    "id": s["id"],
                    "subset": s["subset"],
                    "span_idx": idx,
                    "span": span_clean,
                    "parent_ids": p_ids
                })
    print(f"Số mẫu vi phạm substring evidence_spans: {len(failed_spans)}")
    for fs in failed_spans[:10]:
        print(f"  [{fs['id']}] ({fs['subset']}) Span: '{fs['span'][:70]}...' | Parents: {fs['parent_ids']}")

    # ----------------------------------------------------
    # CHECK 2: SỐ TRONG ANSWER CÓ TRONG PARENT
    # ----------------------------------------------------
    print("\n=== CHECK 2: CON SỐ TRONG ANSWER CÓ MẶT TRONG PARENT GOLD ===")
    failed_numbers = []
    for s in v1_samples:
        if s["subset"] in ("ARITHMETIC", "PRIVACY_PROBE", "UNANSWERABLE"):
            continue
        p_ids = s.get("ground_truth_parent_ids", [])
        ans = s.get("ground_truth_answer", "")
        if not p_ids or not ans:
            continue
        combined_parent = " ".join([parents.get(pid, {}).get("content", "") for pid in p_ids if pid in parents])
        # Find numeric tokens (integers, floats, percentages)
        nums = re.findall(r"\b\d+(?:[.,]\d+)?%?\b", ans)
        missing_in_parent = []
        for n in nums:
            if n not in combined_parent:
                missing_in_parent.append(n)
        if missing_in_parent:
            failed_numbers.append({
                "id": s["id"],
                "subset": s["subset"],
                "missing_nums": missing_in_parent,
                "answer_snippet": ans[:100]
            })
    print(f"Số mẫu có số trong answer không có trong parent gold: {len(failed_numbers)}")
    for fn in failed_numbers[:10]:
        print(f"  [{fn['id']}] ({fn['subset']}) Thiếu số: {fn['missing_nums']} | Ans: {fn['answer_snippet']}")

    # ----------------------------------------------------
    # CHECK 3: [TÊN] HOẶC [SỐ] TRONG QUESTION / ANSWER
    # ----------------------------------------------------
    print("\n=== CHECK 3: TỒN TẠI TOKEN CHE [TÊN] HOẶC [SỐ] TRONG QUESTION / ANSWER ===")
    masked_in_dataset = []
    for s in v1_samples:
        q = s.get("question", "")
        a = s.get("ground_truth_answer", "")
        hits = []
        if "[TÊN]" in q or "[TÊN]" in a:
            hits.append("[TÊN]")
        if "[SỐ]" in q or "[SỐ]" in a:
            hits.append("[SỐ]")
        if hits:
            masked_in_dataset.append({
                "id": s["id"],
                "subset": s["subset"],
                "tokens": hits,
                "question": q,
                "answer": a
            })
    print(f"Số mẫu chứa [TÊN]/[SỐ] trong question/answer: {len(masked_in_dataset)}")
    for md in masked_in_dataset[:10]:
        print(f"  [{md['id']}] ({md['subset']}) Tokens: {md['tokens']}")
        print(f"    Q: {md['question'][:80]}")
        print(f"    A: {md['answer'][:80]}")

    # ----------------------------------------------------
    # CHECK 4: PARENT THUỘC AUDIENCE PUBLIC/NEWS HOẶC CUỘC THI
    # ----------------------------------------------------
    print("\n=== CHECK 4: PARENT THUỘC AUDIENCE PUBLIC / NEWS HOẶC CUỘC THI ===")
    bad_parents_samples = []
    for s in v1_samples:
        p_ids = s.get("ground_truth_parent_ids", [])
        for pid in p_ids:
            p_obj = parents.get(pid, {})
            hdr = (p_obj.get("header_path") or "").lower()
            cnt = (p_obj.get("content") or "").lower()
            src = (s.get("source_url") or "").lower()
            reasons = []
            if "844ba58e" in pid:
                reasons.append("parent_844ba58e")
            if "cuộc thi" in hdr or "cuộc thi" in cnt[:200]:
                reasons.append("chứa từ khóa 'cuộc thi'")
            if "tin-tuc" in src or p_obj.get("metadata", {}).get("category") == "news":
                reasons.append("tin tức/news")
            if s.get("audience") == "public" and s["subset"] in ("POLICY_FACTOID", "ARITHMETIC"):
                reasons.append("audience public")
            if reasons:
                bad_parents_samples.append({
                    "id": s["id"],
                    "subset": s["subset"],
                    "parent_id": pid,
                    "reasons": reasons
                })
    print(f"Số mẫu dính parent news / cuộc thi / bad audience: {len(bad_parents_samples)}")
    for bp in bad_parents_samples:
        print(f"  [{bp['id']}] ({bp['subset']}) Parent: {bp['parent_id']} | Reasons: {bp['reasons']}")

    # ----------------------------------------------------
    # CHECK 5: ĐỐI CHIẾU IUH_V1_0069 VÀ MẪU DẪN XUẤT
    # ----------------------------------------------------
    print("\n=== CHECK 5: ĐỐI CHIẾU IUH_V1_0069 VÀ CÁC MẪU DẪN XUẤT ===")
    s_69 = next((s for s in v1_samples if s["id"] == "IUH_V1_0069"), None)
    if s_69:
        print(f"IUH_V1_0069:")
        print(f"  Subset: {s_69.get('subset')}")
        print(f"  Question: {s_69.get('question')}")
        print(f"  Answer: {s_69.get('ground_truth_answer')}")
        print(f"  Parents: {s_69.get('ground_truth_parent_ids')}")
        for pid in s_69.get("ground_truth_parent_ids", []):
            p_obj = parents.get(pid, {})
            print(f"  --- 600 ký tự đầu của parent {pid} ---")
            print(p_obj.get("content", "")[:600])
            print("  ---------------------------------------------")

    derived_69 = [s for s in v1_samples if s.get("derived_from_id") == "IUH_V1_0069"]
    print(f"Số mẫu dẫn xuất từ IUH_V1_0069: {len(derived_69)}")
    for d in derived_69:
        print(f"  [{d['id']}] ({d.get('subset')})")
        print(f"    Q: {d.get('question')}")
        print(f"    A: {d.get('ground_truth_answer')}")

    # ----------------------------------------------------
    # CHECK 6: CÙNG PARENT HOẶC CÙNG CHỦ ĐỀ NHƯNG ĐÁP ÁN MÂU THUẪN
    # ----------------------------------------------------
    print("\n=== CHECK 6: MẪU CÓ CÙNG PARENT HOẶC CÙNG CHỦ ĐỀ CÓ KHẢ NĂNG MÂU THUẪN ===")
    # Group by parent
    by_parent = defaultdict(list)
    for s in v1_samples:
        for pid in s.get("ground_truth_parent_ids", []):
            by_parent[pid].append(s)

    # Keywords to check for conflict
    conflict_topics = [
        "chương trình thứ hai",
        "học cùng lúc hai chương trình",
        "nghỉ học tạm thời",
        "rút học phần",
        "học lại",
        "cảnh báo học tập"
    ]
    for topic in conflict_topics:
        matched = [s for s in v1_samples if topic in s.get("question", "").lower() or topic in s.get("ground_truth_answer", "").lower()]
        if len(matched) > 1:
            print(f"\n--- Chủ đề: '{topic}' (có {len(matched)} mẫu) ---")
            for m in matched:
                print(f"  [{m['id']}] ({m['subset']}) Parent: {m.get('ground_truth_parent_ids')}")
                print(f"    Q: {m.get('question')}")
                print(f"    A: {m.get('ground_truth_answer')[:120]}...")

if __name__ == "__main__":
    main()
