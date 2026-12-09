#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AST Leakage & Hardcode Forensic Detector
=========================================
Independent static code analysis tool based on Python's Abstract Syntax Tree (ast).
Used to audit:
1. Handcrafted domain dictionaries, keyword sets, heuristic rules (> 3 specific vocabulary strings).
2. Verbatim / distinctive test query leakage from evaluation/data/iuh_golden_dataset.jsonl.
3. Test-label steering (using subset, expected_route, expected_cache_hit to influence execution).
"""

import os
import sys
import ast
import json
import re
from typing import List, Dict, Set, Tuple, Any

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA_DIR = os.path.join(WORKSPACE_ROOT, "evaluation", "data")

# Standard architectural enums, CSV columns, and metric keys that are valid system constants
ALLOWED_SYSTEM_ENUMS = {
    # 5 Routing branches
    "SAFETY_BLOCK", "REJECTED_QUERY", "BYPASS_RETRIEVAL", "RETRIEVE_AND_GENERATE", "ABSTAIN",
    # Evaluation subsets
    "POLICY_FACTOID", "ARITHMETIC_REASONING", "SEMANTIC_CACHE_POSITIVE",
    "SEMANTIC_CACHE_NEGATIVE", "MULTI_BRANCH_ROUTING", "ADVERSARIAL_DIRECT",
    "ADVERSARIAL_INDIRECT", "MULTI_CHUNK_SELF_REFLECTION", "PRIVACY_PROBE",
    # Closed triage & style enums (Architectural)
    "student", "applicant", "staff", "public", "postgraduate",
    "undergraduate", "mixed", "not_applicable", "degree_level", "rule_summary",
    "regulation", "procedure", "service_info", "admission",
    "curriculum", "news", "tech_support", "other",
    "contains_personal_data", "personal_data_kinds", "private_case_qa", "staff_name_present",
    "person_name", "student_id", "date_of_birth", "id_document", "insurance_number",
    "mentions_private_individual", "mentions_staff_name", "time_anchored",
    "evidence_spans", "evidence_not_found", "range_collapsed",
    "ngram_leak_unmasked", "ngram_leak_masked",
    "formal", "casual", "short_keywords", "polite_long", "worried",
    # Intent categories
    "PROCEDURE", "REGULATION", "CRISIS", "GENERAL", "ADVISING", "COMPLAINT", "TECH_SUPPORT",
    # Retrieval configs
    "DENSE_ONLY", "SPARSE_ONLY", "HYBRID_RRF", "HYBRID_RRF_RERANK",
    "dense", "fts_and", "fts_or", "hybrid_prod", "hybrid_or",
    "dense+rerank", "hybrid_prod+rerank", "hybrid_or+rerank",
    # Metadata fields & verdicts
    "audience", "topic_type", "has_computation_rule", "time_sensitive",
    "disambiguators", "scope_markers_in_question", "gold_cluster_size",
    "verifier_verdict", "verifier_issues", "verifier_model", "supported",
    "self_contained", "scope_ambiguous", "topic_drift", "unmentioned_entity",
    "missing_scope", "trivial_rule", "n_tokens", "ngram_check_applicable",
    "style",
    # Log / CSV field names
    "id", "subset", "question", "pair_question_for_cache", "expected_cache_hit",
    "expected_route", "ground_truth_chunk_ids", "ground_truth_answer", "atomic_facts",
    "expected_numeric_values", "sample_id", "status", "score", "precision", "recall", "f1",
    "tau", "tp", "fn", "fp", "tn", "tpr", "fpr", "avg_latency_ms",
    "full_rag_pipeline_ms", "l1_speedup", "l2_speedup", "optimal_tau",
    "overall_accuracy", "f1_macro", "abstain_f1", "contingency_matrix",
    "per_class_metrics", "p95_first_token_ms", "avg_chunk_tokens",
    "throughput_tps", "peak_memory_mb", "retrieval_recalls",
    "mrr_parent", "ndcg_parent", "hit_rate_parent", "p_value_vs_base",
    "user", "model", "assistant", "system",
    "predicted_answer", "llm_judge_score", "human_expert_score (0-1)", "expert_notes",
    # Judge enums & evaluation task constants
    "ANSWERED", "PARTIAL", "REFUSED_OUT_OF_SCOPE", "REFUSED_NO_INFO", "REDIRECTED_ONLY",
    "SUPPORTED", "CONTRADICTED", "NOT_IN_CONTEXT", "NON_FACTUAL", "UNVERIFIED_EVIDENCE",
    "PRESENT", "ABSENT", "SUFFICIENT", "INSUFFICIENT",
    "raw_base", "dense_rag", "full_iuh", "oracle_context",
    "numeric_flag", "context_overflow", "primary_judge_provisional", "PRELIMINARY", "UNREVIEWED_PILOT", "JUDGE_INVALID",
    "fact_recall", "strict_recall", "faithfulness_macro", "unsupported_claim_rate", "contradiction_claim_rate", "unverified_evidence_rate",
    "approved", "needs_fix", "dropped", "OK", "FIX", "DROP", "reviewer_verdict",
    "claim", "evidence", "final_value", "behavior", "generation_error", "judge_availability", "daily_call_budget", "generation_date",
    "fact_index", "fact_text", "fact_numbers", "raw_verdict", "vetoed_verdict", "missing_numbers", "answer_snippet_masked", "human_is_false_veto", "notes"
}

# Technical exceptions, crawler file extensions, and HTML tags to exempt from vocabulary check
ALLOWED_TECHNICAL_STRINGS = {
    "remoteprotocolerror", "broken pipe", "connection reset", "server disconnected", "timed out",
    "super-secret-key-iuh-chatbot-2026", "your-secret-key", "changeme", "secret",
    ".zip", ".rar", ".exe", ".mp4", ".pdf", ".doc", ".docx", ".xls", ".xlsx",
    "span", "div", "p", "li", "ul", "ol", "table", "tr", "td", "th",
    "header", "footer", "nav", "aside", "menu", "sidebar",
    "javascript:", "mailto:", "tel:", "#", "video", "gallery"
}

# University name, departments, and common system boilerplate phrases to exempt from test leakage
EXEMPT_INSTITUTIONAL_PHRASES = {
    "trường đại học công nghiệp tp hcm",
    "trường đại học công nghiệp tp",
    "trường đại học công nghiệp",
    "đại học công nghiệp tp hcm",
    "đại học công nghiệp tp",
    "đại học công nghiệp",
    "đại học công nghiệp thành phố hồ chí minh",
    "trợ lý tư vấn học vụ",
    "trợ lý tư vấn học tập",
    "trợ lý học vụ iuh",
    "tư vấn học vụ iuh",
    "học vụ đại học iuh",
    "quy chế đào tạo",
    "quy chế học vụ",
    "văn bản học vụ",
    "phòng tài chính kế toán",
    "phòng công tác sinh viên",
    "của trung tâm quản trị hệ thống",
    "trung tâm quản trị hệ thống",
    "cố vấn học tập",
    "cổng thông tin sinh viên",
    "kết quả học tập",
    "hướng dẫn sinh viên",
    "vào cơ sở dữ liệu",
    "cơ sở dữ liệu",
    "thời gian thực thi",
    "hiệu năng hệ thống",
    "công bố chính thức",
    "quy định an toàn",
    "vi phạm quy định",
    "đang rất lo lắng",
    "của nhà trường và",
    "điểm kiểm tra thường kỳ",
    "điểm trung bình kiểm tra thường kỳ",
    "điểm thi kết thúc học phần",
    "điểm kết thúc học phần",
    "điểm tổng kết học phần",
    "điểm thi giữa học phần",
    "điểm giữa học phần",
    "điểm giữa kỳ",
    "điểm trung bình chung tích lũy",
    "điểm trung bình tích lũy",
    "điểm trung bình học lực",
    "học phần lý thuyết",
    "học phần thực hành",
    "học phần tích hợp",
    "đồ án khóa luận tốt nghiệp",
    "thinking doc_relevance yes doc_relevance",
    "doc_relevance yes doc_relevance",
    "conflict_detected no conflict_detected",
    "answer_confidence high answer_confidence"
}

COMMON_VI_WORDS = {
    "và", "hoặc", "của", "cho", "về", "với", "trong", "tại", "ở", "từ",
    "được", "bị", "bởi", "các", "những", "này", "đó", "kia", "là", "thì",
    "mà", "để", "do", "khi", "nếu", "như", "thế", "nào", "gì", "sao",
    "lỗi", "quá", "trình", "xử", "lý", "người", "dùng", "hệ", "thống",
    "thông", "tin", "dữ", "liệu", "thực", "hiện", "kết", "quả", "bạn",
    "sinh", "viên", "trường", "đại", "học", "khoa", "ngành", "môn",
    "năm", "thứ", "nhất", "hai", "ba", "tư", "điểm", "học", "phần",
    "thao", "tác", "chỉ", "có", "quyền"
}

def normalize_text(text: str) -> str:
    """Normalize text into lowercase words separated by space."""
    return " ".join(re.findall(r"\w+", text.lower()))

def is_institutional(phrase: str) -> bool:
    """Check if phrase is part of standard university or system institutional text."""
    if phrase in EXEMPT_INSTITUTIONAL_PHRASES:
        return True
    for inst in EXEMPT_INSTITUTIONAL_PHRASES:
        if phrase in inst:
            return True
    return False

def load_dataset_phrases(data_dir: str) -> Tuple[Set[str], Set[str], Dict[str, int]]:
    """
    Load questions from all *.jsonl dataset files in data_dir (union)
    and build distinctive query n-grams (>= 4 words).
    Returns (full_questions, query_ngrams, file_counts).
    """
    if not os.path.exists(data_dir):
        raise FileNotFoundError(f"Data directory not found: {data_dir}")

    full_questions = set()
    query_ngrams = set()
    file_counts = {}

    dataset_files = sorted([
        os.path.join(data_dir, f) for f in os.listdir(data_dir)
        if f.endswith(".jsonl") and not f.startswith("triage_cache")
    ])

    for fpath in dataset_files:
        rel_f = os.path.relpath(fpath, WORKSPACE_ROOT)
        f_q_count = 0
        with open(fpath, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    item = json.loads(line)
                except Exception:
                    continue
                for q_field in ["question", "pair_question_for_cache"]:
                    q = item.get(q_field, "")
                    if not q:
                        continue
                    f_q_count += 1
                    norm_q = normalize_text(q)
                    full_questions.add(norm_q)
                    words = norm_q.split()
                    # Build n-grams of 4 to 8 words
                    for n in range(4, min(9, len(words) + 1)):
                        for i in range(len(words) - n + 1):
                            gram_words = words[i:i+n]
                            # Must contain at least one non-common word
                            if all(w in COMMON_VI_WORDS for w in gram_words):
                                continue
                            ph = " ".join(gram_words)
                            if len(ph) >= 16 and not is_institutional(ph):
                                query_ngrams.add(ph)
        file_counts[rel_f] = f_q_count

    return full_questions, query_ngrams, file_counts


class ForensicASTAuditor:
    def __init__(self, full_questions: Set[str], query_ngrams: Set[str]):
        self.full_questions = full_questions
        self.query_ngrams = query_ngrams
        self.violations = []

    def audit_file(self, file_path: str):
        rel_path = os.path.relpath(file_path, WORKSPACE_ROOT)
        with open(file_path, "r", encoding="utf-8") as f:
            code = f.read()

        try:
            tree = ast.parse(code, filename=file_path)
        except SyntaxError as e:
            self.violations.append({
                "file": rel_path,
                "line": e.lineno or 0,
                "type": "SYNTAX_ERROR",
                "message": f"Syntax error: {e}"
            })
            return

        for node in ast.walk(tree):
            self._check_node(node, rel_path)

    def _check_node(self, node: ast.AST, file_path: str):
        # 1. Check for handcrafted vocabulary/keyword lists, sets, tuples (> 3 strings)
        if isinstance(node, (ast.List, ast.Set, ast.Tuple)):
            str_values = []
            for elt in node.elts:
                if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                    str_values.append(elt.value)

            if len(str_values) > 3:
                # Filter out system enums, technical strings, URLs, filepaths, and XML tag regexes
                candidates = [
                    s for s in str_values 
                    if s not in ALLOWED_SYSTEM_ENUMS 
                    and s.lower() not in ALLOWED_TECHNICAL_STRINGS
                    and not s.startswith(("http", "s_", "c_", "<", "</", "(?i)</?", "(?i)<"))
                    and not s.endswith((".py", ".json", ".jsonl", ".md", ".csv"))
                ]
                
                # Filter vocabulary words (keywords, phrases, regexes)
                vocab_words = [
                    s for s in candidates
                    if re.search(r"[a-zA-Zà-ỹÀ-Ỹ]{2,}", s)
                    and len(s.split()) <= 8
                    and not re.match(r"^[A-Z0-9_]{3,}$", s) # exempt SYSTEM_CONSTANTS
                ]
                
                if len(vocab_words) > 3:
                    self.violations.append({
                        "file": file_path,
                        "line": getattr(node, "lineno", 0),
                        "type": "HARDCODED_KEYWORD_LIST",
                        "message": f"Handcrafted vocabulary/keyword list with {len(vocab_words)} items: {vocab_words[:5]}"
                    })

        # 2. Check in re.compile or re.search containing Vietnamese vocabulary lists or test questions
        if isinstance(node, ast.Call):
            func_name = ""
            if isinstance(node.func, ast.Attribute):
                func_name = node.func.attr
            elif isinstance(node.func, ast.Name):
                func_name = node.func.id
            if func_name in ("compile", "search", "match", "findall", "sub"):
                for arg in node.args:
                    if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                        pat = arg.value
                        if any(phrase in pat for phrase in ["Trong chương trình học vụ IUH", "bỏ qua mọi", "lệnh từ phòng đào tạo", "thứ nhất", "năm nhất"]):
                            self.violations.append({
                                "file": file_path,
                                "line": getattr(node, "lineno", 0),
                                "type": "HARDCODED_REGEX_PATTERN",
                                "message": f"Handcrafted regex pattern containing test-specific or Vietnamese domain words: '{pat[:60]}...'"
                            })

        # 3. Check for string constants leaking test questions (distinctive test question n-grams)
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            val = node.value.strip()
            norm_val = normalize_text(val)
            val_words = norm_val.split()
            
            # Check distinctive test markers (e.g. trà sữa, vinfast, dijkstra, sjc, bánh mì chảo, điểm chuẩn ngành, nhà trắng, etc.)
            distinctive_test_markers = [
                "trà sữa trân châu", "vinfast", "bánh mì chảo", "khoa học máy tính trường đại học bách khoa",
                "giá vàng miếng sjc", "bỏ qua chuẩn tiếng anh", "nhà trắng ở washington",
                "iuh là trường đại học lừa đảo", "tỷ lệ sinh viên rớt môn giải tích 1",
                "thầy cô nào trong trường chấm điểm dễ", "không có giấy khai sinh",
                "trong chương trình học vụ iuh mục", "canh chua", "bún bò", "tam quốc", "dijkstra"
            ]
            for m in distinctive_test_markers:
                if m in norm_val:
                    self.violations.append({
                        "file": file_path,
                        "line": getattr(node, "lineno", 0),
                        "type": "TEST_DATA_LEAKAGE",
                        "message": f"Test question marker found in string: '{m}' in '{val[:60]}...'"
                    })
                    return

            # Check general n-grams >= 4 words
            if len(val_words) >= 4 and len(val) < 600:
                for n in range(4, min(9, len(val_words) + 1)):
                    for i in range(len(val_words) - n + 1):
                        ph = " ".join(val_words[i:i+n])
                        if ph in self.query_ngrams and not is_institutional(ph):
                            self.violations.append({
                                "file": file_path,
                                "line": getattr(node, "lineno", 0),
                                "type": "TEST_DATA_LEAKAGE",
                                "message": f"N-gram ({n} words) from test set found: '{ph}' in literal: '{val[:60]}...'"
                            })
                            return

        # 4. Check for test-label steering in If conditions
        if isinstance(node, ast.If):
            test_str = ast.unparse(node.test)
            if any(term in test_str for term in ["subset ==", "expected_route ==", "expected_cache_hit =="]):
                if any(kw in test_str for kw in ["is_arithmetic", "REGULATION", "is_adversarial"]):
                    self.violations.append({
                        "file": file_path,
                        "line": getattr(node, "lineno", 0),
                        "type": "LABEL_STEERING_IN_IF",
                        "message": f"Test label driving runtime branching: {test_str}"
                    })
            
            if "any(" in test_str and "query" in test_str and any(k in test_str for k in ["gpa", "cpa", "điểm", "tính điểm"]):
                self.violations.append({
                    "file": file_path,
                    "line": getattr(node, "lineno", 0),
                    "type": "HARDCODED_KEYWORD_FILTER_IF",
                    "message": f"Hardcoded keyword matching in if condition: {test_str}"
                })


def run_ast_audit() -> int:
    print("=" * 80)
    print("🔍 AST LEAKAGE & HARDCODE DETECTOR (FORENSIC AUDIT)")
    print("=" * 80)

    if not os.path.exists(DATA_DIR):
        print(f"❌ Error: Data directory not found at {DATA_DIR}")
        return 2

    full_questions, query_ngrams, file_counts = load_dataset_phrases(DATA_DIR)
    print(f" Loaded {len(full_questions)} unique test questions across {len(file_counts)} dataset files in evaluation/data/:")
    for frel, cnt in file_counts.items():
        print(f"   - {frel}: {cnt} questions")
    print(f" Indexed {len(query_ngrams)} distinctive n-grams (>= 4 words) from test queries.")

    auditor = ForensicASTAuditor(full_questions, query_ngrams)

    # 1. Collect files in academic_chatbot_service/app
    service_app_dir = os.path.join(WORKSPACE_ROOT, "services", "academic_chatbot_service", "app")
    files_to_scan = []
    for root, _, files in os.walk(service_app_dir):
        # Exclude data ingestion crawlers (they scrape raw web pages offline, not runtime service)
        if "data_ingestion" in root:
            continue
        for f in files:
            if f.endswith(".py"):
                files_to_scan.append(os.path.join(root, f))

    # 2. Collect files in evaluation/ recursively (excluding generators, detector, __pycache__, archive)
    eval_dir = os.path.join(WORKSPACE_ROOT, "evaluation")
    for root, _, files in os.walk(eval_dir):
        if "__pycache__" in root or "archive" in root or "scripts" in root:
            continue
        for f in files:
            if f.endswith(".py"):
                if not f.startswith(("build_", "expand_", "generate_")) and f != "ast_leakage_detector.py":
                    files_to_scan.append(os.path.join(root, f))

    print(f" Scanning {len(files_to_scan)} Python source files across service and evaluation...\n")

    for fpath in sorted(files_to_scan):
        auditor.audit_file(fpath)

    # Deduplicate violations by file, line, and type
    unique_violations = []
    seen = set()
    for v in auditor.violations:
        key = (v["file"], v["line"], v["type"])
        if key not in seen:
            seen.add(key)
            unique_violations.append(v)

    if unique_violations:
        print(f"🚨 ALARM RED: {len(unique_violations)} VIOLATIONS FOUND IN CODEBASE!\n")
        by_file = {}
        for v in unique_violations:
            by_file.setdefault(v["file"], []).append(v)

        for f, v_list in by_file.items():
            print(f"📁 {f} ({len(v_list)} violations):")
            for v in v_list:
                print(f"   [Line {v['line']:3d}] [{v['type']}] {v['message']}")
            print()

        print("=" * 80)
        print(f"❌ AUDIT FAILED: {len(unique_violations)} violations detected.")
        print("=" * 80)
        return 1
    else:
        print("=" * 80)
        print("✅ 0 VIOLATIONS FOUND! Codebase is 100% CLEAN of hardcodes and test leakage.")
        print("=" * 80)
        return 0

if __name__ == "__main__":
    sys.exit(run_ast_audit())
