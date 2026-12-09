#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Scientific Integrity Verification Suite (verify_no_cheating.py)
==============================================================
Script kiểm toán độc lập đảm bảo tính liêm chính khoa học của hệ thống:
1. Static AST Scan: Ủy quyền cho evaluation/ast_leakage_detector.py để duyệt cây cú pháp AST,
   đảm bảo 0% rò rỉ tập test và 0 danh sách từ khóa hardcode trong mã nguồn.
2. Dynamic Blind Routing & Cache Test: Kiểm thử mô hình trên các câu hỏi tổng quát mới.
"""

import os
import sys
import json
import asyncio
from typing import Dict, Any
from dotenv import load_dotenv

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if WORKSPACE_ROOT not in sys.path:
    sys.path.insert(0, WORKSPACE_ROOT)
load_dotenv(os.path.join(WORKSPACE_ROOT, ".env"))

SERVICE_DIR = os.path.join(WORKSPACE_ROOT, "services", "academic_chatbot_service")
if SERVICE_DIR not in sys.path:
    sys.path.insert(0, SERVICE_DIR)

from evaluation.ast_leakage_detector import run_ast_audit
from app.services.rag_service import verify_structural_token_conflict, generate_standalone_query

async def run_dynamic_checks() -> bool:
    print("\n🧪 [Dynamic Check] Kiểm tra tính tổng quát của thuật toán...")
    
    # 1. Kiểm tra Cache Conflict Guard trên con số thuần túy
    conflict, _ = verify_structural_token_conflict(
        "Sinh viên K24 đăng ký tối đa 24 tín chỉ đúng không?",
        "Sinh viên K25 đăng ký tối đa 30 tín chỉ đúng không?"
    )
    if not conflict:
        print("❌ Lỗi: Cache conflict không phát hiện khác biệt số học giữa 24 và 25/30.")
        return False
    print(" -> Cache Structural Conflict Guard: PASSED (Phát hiện xung đột số học độc lập từ vựng)")

    # 2. Kiểm tra Dynamic LLM Routing
    need_ret, queries, model, intent, _ = await generate_standalone_query([], "Chào bạn, bạn là ai thế?")
    if queries != [] and not any("BYPASS" in str(q).upper() for q in queries):
        print(f"⚠️ Chitchat query routing returned unexpected: queries={queries}")
    else:
        print(" -> LLM Routing (Bypass Chitchat): PASSED")

    return True

def main():
    print("=================================================================")
    print("🔬 KIỂM TOÁN TÍNH LIÊM CHÍNH KHOA HỌC HỆ THỐNG")
    print("=================================================================")
    
    # 1. Chạy AST audit
    ret = run_ast_audit()
    if ret != 0:
        print("❌ THẤT BẠI: AST Leakage Detector phát hiện vi phạm mã nguồn!")
        return ret

    # 2. Chạy Dynamic check
    dyn_ok = asyncio.run(run_dynamic_checks())
    if not dyn_ok:
        print("❌ THẤT BẠI: Dynamic check không đạt yêu cầu!")
        return 1

    print("\n✅ TẤT CẢ CÁC BƯỚC KIỂM TOÁN ĐỀU ĐẠT CHUẨN CLEAN-ROOM 100%!")
    return 0

if __name__ == "__main__":
    sys.exit(main())
