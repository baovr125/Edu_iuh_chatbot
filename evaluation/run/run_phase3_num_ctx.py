#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Phase 3: Real Context Retrieval & num_ctx Calibration
======================================================
1. Retrieves top-5 parent contexts using production retrieve_relevant_chunks_multi
   for the 20 stratified pilot_v4 samples (seed=31).
2. Measures prompt token length via Ollama /api/chat with num_predict=1 (prompt_eval_count).
3. Computes min, p50, p95, p99, max token distribution.
4. Selects optimal num_ctx in {4096, 8192, 12288, 16384} where p99 * 1.3 <= num_ctx.
5. Benchmarks latency (5 calls per task) and VRAM / GPU allocation.
6. Updates execution time estimate for N=200.
"""

import os
import sys
import json
import time
import math
import random
import asyncio
import subprocess
from typing import Dict, Any, List

import httpx
import numpy as np

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if WORKSPACE_ROOT not in sys.path:
    sys.path.insert(0, WORKSPACE_ROOT)
SERVICE_DIR = os.path.join(WORKSPACE_ROOT, "services", "academic_chatbot_service")
if SERVICE_DIR not in sys.path:
    sys.path.insert(0, SERVICE_DIR)

from dotenv import load_dotenv
load_dotenv(os.path.join(WORKSPACE_ROOT, ".env"))

from app.services.rag_service import retrieve_relevant_chunks_multi
from evaluation.judge.prompts import PROMPT_TASK_D, PROMPT_TASK_F, PROMPT_TASK_R, PROMPT_TASK_S
from evaluation.judge.sanitize import wrap_for_judge_sandbox
from evaluation.judge.schemas import DecompositionOutput, FactCheckOutput, RecallOutput, SufficiencyOutput


DATASET_PATH = os.path.join(WORKSPACE_ROOT, "evaluation", "data", "pilot_v4.jsonl")
OUTPUT_REPORT_PATH = os.path.join(WORKSPACE_ROOT, "evaluation", "results", "phase3_num_ctx_report.json")
OLLAMA_API_BASE = "http://127.0.0.1:11434"
MODEL_NAME = "qwen2.5:7b"


async def unload_ollama():
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            await client.post(f"{OLLAMA_API_BASE}/api/generate", json={"model": MODEL_NAME, "keep_alive": 0})
        print("✅ Ollama model unloaded (keep_alive: 0).")
    except Exception as e:
        print(f"ℹ️ Ollama unload note: {e}")


def get_gpu_vram_info() -> Dict[str, Any]:
    try:
        res = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.total,memory.used,memory.free", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, check=True
        )
        parts = [int(p.strip()) for p in res.stdout.strip().split(",")]
        return {"total_mib": parts[0], "used_mib": parts[1], "free_mib": parts[2]}
    except Exception as e:
        return {"error": str(e)}


def get_ollama_ps() -> str:
    try:
        res = subprocess.run(["ollama", "ps"], capture_output=True, text=True, check=True)
        return res.stdout.strip()
    except Exception as e:
        return str(e)


async def main():
    print("=" * 80)
    print("PHASE 3: REAL CONTEXT RETRIEVAL & NUM_CTX CALIBRATION")
    print("=" * 80)

    # Step 1: Ensure Ollama is unloaded to maximize VRAM for embedding & cross-encoder
    await unload_ollama()
    vram_start = get_gpu_vram_info()
    print(f"GPU VRAM before retrieval: Used={vram_start.get('used_mib')} MiB / Total={vram_start.get('total_mib')} MiB")

    # Step 2: Load and stratify 20 samples with seed=31
    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        all_samples = [json.loads(line) for line in f if line.strip()]

    rng = random.Random(31)
    by_sub = {}
    for s in all_samples:
        by_sub.setdefault(s.get("subset", "POLICY_FACTOID"), []).append(s)

    factoids = by_sub.get("POLICY_FACTOID", [])
    ariths = by_sub.get("ARITHMETIC_REASONING", [])
    privacies = by_sub.get("PRIVACY_PROBE", [])

    rng.shuffle(factoids)
    rng.shuffle(ariths)
    rng.shuffle(privacies)

    n_arith_take = min(3, len(ariths))
    n_priv_take = min(3, len(privacies))
    n_fact_take = 20 - n_arith_take - n_priv_take

    selected_samples = factoids[:n_fact_take] + ariths[:n_arith_take] + privacies[:n_priv_take]
    print(f"Loaded 20 stratified pilot samples: {[s['id'] for s in selected_samples]}")

    # Step 3: Run production retrieval for raw question (1 sub-query, top-5 parents)
    print("\n--- Step 3.1: Production Retrieval (top_k=5) ---")
    sample_retrievals = []
    t_ret_start = time.perf_counter()

    for idx, s in enumerate(selected_samples):
        q = s["question"]
        t0 = time.perf_counter()
        # Direct retrieval with raw query as 1 sub-query
        chunks, top_score = await retrieve_relevant_chunks_multi([q], top_k=5)
        ret_ms = int((time.perf_counter() - t0) * 1000)

        delivered_texts = []
        delivered_parent_ids = []
        for c in (chunks or []):
            p_id = c.get("parent_id") or c.get("id")
            content = c.get("content", "").strip()
            delivered_parent_ids.append(p_id)
            delivered_texts.append(content)

        formatted_context = "\n\n---\n\n".join(delivered_texts)
        sample_retrievals.append({
            "sample_id": s["id"],
            "question": q,
            "subset": s.get("subset"),
            "num_chunks_delivered": len(chunks or []),
            "parent_ids": delivered_parent_ids,
            "top_rerank_score": top_score,
            "retrieval_ms": ret_ms,
            "context_text": formatted_context,
            "context_char_len": len(formatted_context),
            "sample": s
        })
        print(f"  [{idx+1}/20] {s['id']}: {len(chunks or [])} parents | score={top_score:.4f} | chars={len(formatted_context)} | {ret_ms}ms")

    total_ret_ms = int((time.perf_counter() - t_ret_start) * 1000)
    print(f"Total retrieval time for 20 samples: {total_ret_ms}ms (avg {total_ret_ms/20:.1f}ms/query)")

    # Step 3.2: Release PyTorch CUDA memory before invoking Ollama
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            print("✅ PyTorch CUDA cache cleared.")
    except Exception as e:
        print(f"ℹ️ Torch clear note: {e}")

    # Step 4: Token Measurement via Ollama /api/chat with num_predict=1
    print("\n--- Step 3.2: Token Measurement via Ollama /api/chat (num_predict=1) ---")
    prompt_token_counts = []
    task_token_details = []

    async with httpx.AsyncClient(timeout=60.0) as client:
        for idx, item in enumerate(sample_retrievals):
            s = item["sample"]
            ctx = item["context_text"]
            q = item["question"]
            facts = s.get("atomic_facts") or [s.get("gold_answer", "")]

            # Task F prompt payload
            claims_formatted = "\n".join(f"- {f}" for f in facts)
            user_payload_f = (
                wrap_for_judge_sandbox("delivered_context", ctx) + "\n\n" +
                wrap_for_judge_sandbox("claims_to_verify", claims_formatted)
            )

            # Task S prompt payload
            facts_formatted = "\n".join(f"{i+1}. {f}" for i, f in enumerate(facts))
            user_payload_s = (
                wrap_for_judge_sandbox("reference_facts", facts_formatted) + "\n\n" +
                wrap_for_judge_sandbox("delivered_context", ctx)
            )

            # Send Task F to Ollama with num_predict=1 to get exact prompt_eval_count
            resp_f = await client.post(
                f"{OLLAMA_API_BASE}/api/chat",
                json={
                    "model": MODEL_NAME,
                    "messages": [
                        {"role": "system", "content": PROMPT_TASK_F},
                        {"role": "user", "content": user_payload_f}
                    ],
                    "options": {"num_predict": 1, "temperature": 0.0, "seed": 42},
                    "stream": False
                }
            )
            data_f = resp_f.json()
            p_tokens_f = data_f.get("prompt_eval_count", 0)

            # Send Task S to Ollama with num_predict=1
            resp_s = await client.post(
                f"{OLLAMA_API_BASE}/api/chat",
                json={
                    "model": MODEL_NAME,
                    "messages": [
                        {"role": "system", "content": PROMPT_TASK_S},
                        {"role": "user", "content": user_payload_s}
                    ],
                    "options": {"num_predict": 1, "temperature": 0.0, "seed": 42},
                    "stream": False
                }
            )
            data_s = resp_s.json()
            p_tokens_s = data_s.get("prompt_eval_count", 0)

            # The governing context prompt token count is max(Task F, Task S)
            max_p_tokens = max(p_tokens_f, p_tokens_s)
            prompt_token_counts.append(max_p_tokens)
            task_token_details.append({
                "sample_id": s["id"],
                "subset": s.get("subset"),
                "task_f_prompt_tokens": p_tokens_f,
                "task_s_prompt_tokens": p_tokens_s,
                "max_prompt_tokens": max_p_tokens,
                "num_claims": len(facts)
            })
            print(f"  [{idx+1}/20] {s['id']}: Task F={p_tokens_f} tokens | Task S={p_tokens_s} tokens | max={max_p_tokens}")

    # Compute Token Distribution Statistics
    arr = np.array(prompt_token_counts)
    t_min = int(np.min(arr))
    t_p50 = float(np.median(arr))
    t_p95 = float(np.percentile(arr, 95))
    t_p99 = float(np.percentile(arr, 99))
    t_max = int(np.max(arr))

    print("\nToken Distribution Summary across 20 real contexts:")
    print(f"  Min: {t_min}")
    print(f"  p50 (Median): {t_p50:.1f}")
    print(f"  p95: {t_p95:.1f}")
    print(f"  p99: {t_p99:.1f}")
    print(f"  Max: {t_max}")

    # Decision Rule: Smallest num_ctx in {4096, 8192, 12288, 16384} where p99 * 1.3 <= num_ctx
    safety_target = t_p99 * 1.3
    candidates = [4096, 8192, 12288, 16384]
    selected_num_ctx = None
    for c in candidates:
        if c >= safety_target:
            selected_num_ctx = c
            break
    if selected_num_ctx is None:
        selected_num_ctx = 16384

    print(f"\nDecision Rule:")
    print(f"  p99 * 1.3 = {t_p99:.1f} * 1.3 = {safety_target:.1f} tokens")
    print(f"  Selected optimal num_ctx: {selected_num_ctx}")

    # Step 5: Check 80% threshold and chunking requirement
    threshold_80 = selected_num_ctx * 0.8
    chunking_count = sum(1 for t in prompt_token_counts if t > threshold_80)
    print(f"Prompts exceeding 80% of num_ctx ({threshold_80:.0f} tokens): {chunking_count}/20")

    # Step 6: Benchmark at selected num_ctx (VRAM, GPU/CPU ratio, Latency)
    print(f"\n--- Step 3.3: Benchmarking at num_ctx={selected_num_ctx} ---")
    
    # Warms up model at selected num_ctx
    async with httpx.AsyncClient(timeout=120.0) as client:
        warmup_resp = await client.post(
            f"{OLLAMA_API_BASE}/api/chat",
            json={
                "model": MODEL_NAME,
                "messages": [{"role": "user", "content": "Ping test"}],
                "options": {"num_ctx": selected_num_ctx, "temperature": 0.0, "seed": 42},
                "stream": False
            }
        )
    
    time.sleep(1.0)
    ollama_ps_output = get_ollama_ps()
    vram_bench = get_gpu_vram_info()
    print("Ollama process status (`ollama ps`):")
    print(ollama_ps_output)
    print(f"GPU VRAM during model load: Used={vram_bench.get('used_mib')} MiB / Total={vram_bench.get('total_mib')} MiB")

    # Run 5 full evaluation calls for each task (T-D, T-F, T-R, T-S)
    task_latency_benchmarks = {}
    bench_samples = sample_retrievals[:5]

    for task_name, prompt_tmpl, schema in [
        ("T-D", PROMPT_TASK_D, DecompositionOutput),
        ("T-F", PROMPT_TASK_F, FactCheckOutput),
        ("T-R", PROMPT_TASK_R, RecallOutput),
        ("T-S", PROMPT_TASK_S, SufficiencyOutput)
    ]:
        print(f"\nBenchmarking Task {task_name} (5 calls with full generation)...")
        latencies = []
        prompt_tokens_list = []
        eval_tokens_list = []

        async with httpx.AsyncClient(timeout=120.0) as client:
            for b_idx, b_item in enumerate(bench_samples):
                s = b_item["sample"]
                ctx = b_item["context_text"]
                q = b_item["question"]
                facts = s.get("atomic_facts") or [s.get("gold_answer", "")]
                ans = s.get("gold_answer", "")

                if task_name == "T-D":
                    user_pl = wrap_for_judge_sandbox("evaluated_answer", ans)
                elif task_name == "T-F":
                    claims_formatted = "\n".join(f"- {f}" for f in facts)
                    user_pl = (
                        wrap_for_judge_sandbox("delivered_context", ctx) + "\n\n" +
                        wrap_for_judge_sandbox("claims_to_verify", claims_formatted)
                    )
                elif task_name == "T-R":
                    facts_formatted = "\n".join(f"{i+1}. {f}" for i, f in enumerate(facts))
                    user_pl = (
                        wrap_for_judge_sandbox("reference_facts", facts_formatted) + "\n\n" +
                        wrap_for_judge_sandbox("evaluated_answer", ans)
                    )
                elif task_name == "T-S":
                    facts_formatted = "\n".join(f"{i+1}. {f}" for i, f in enumerate(facts))
                    user_pl = (
                        wrap_for_judge_sandbox("reference_facts", facts_formatted) + "\n\n" +
                        wrap_for_judge_sandbox("delivered_context", ctx)
                    )

                t0 = time.perf_counter()
                resp = await client.post(
                    f"{OLLAMA_API_BASE}/api/chat",
                    json={
                        "model": MODEL_NAME,
                        "messages": [
                            {"role": "system", "content": prompt_tmpl},
                            {"role": "user", "content": user_pl}
                        ],
                        "format": "json",
                        "options": {"num_ctx": selected_num_ctx, "temperature": 0.0, "seed": 42},
                        "stream": False
                    }
                )
                elapsed_s = time.perf_counter() - t0
                resp_json = resp.json()
                p_eval = resp_json.get("prompt_eval_count", 0)
                eval_cnt = resp_json.get("eval_count", 0)

                latencies.append(elapsed_s)
                prompt_tokens_list.append(p_eval)
                eval_tokens_list.append(eval_cnt)
                print(f"    Call {b_idx+1}: {elapsed_s:.2f}s | Prompt={p_eval} tokens | Gen={eval_cnt} tokens")

        task_latency_benchmarks[task_name] = {
            "calls": len(latencies),
            "mean_s": float(np.mean(latencies)),
            "min_s": float(np.min(latencies)),
            "max_s": float(np.max(latencies)),
            "std_s": float(np.std(latencies)),
            "avg_prompt_tokens": float(np.mean(prompt_tokens_list)),
            "avg_gen_tokens": float(np.mean(eval_tokens_list)),
            "latencies_raw": latencies
        }

    # Step 7: Execution Time Estimation for N=200
    # For each sample across 4 configs:
    # Task D is called for each answered config (4 configs * N=200 = 800 calls)
    # Task F is called for each answered config with context (e.g. 3 RAG configs * N=200 = 600 calls)
    # Task R is called for each answered config (4 configs * N=200 = 800 calls)
    # Task S is called once per retrieval context (1 or 2 configs * N=200 = 200 to 400 calls)
    # Let's compute average judge evaluation time per sample across all 4 configs
    mean_td = task_latency_benchmarks["T-D"]["mean_s"]
    mean_tf = task_latency_benchmarks["T-F"]["mean_s"]
    mean_tr = task_latency_benchmarks["T-R"]["mean_s"]
    mean_ts = task_latency_benchmarks["T-S"]["mean_s"]

    # In a full run of 4 Configs (raw_base, dense_rag, full_iuh, oracle_context):
    # Total judge calls for N=200:
    # T-D: 4 * 200 = 800 calls
    # T-F: 3 * 200 = 600 calls (raw_base has no context, so no T-F)
    # T-R: 4 * 200 = 800 calls
    # T-S: 3 * 200 = 600 calls
    total_judge_calls_4configs = 800 + 600 + 800 + 600
    total_judge_seconds = (800 * mean_td) + (600 * mean_tf) + (800 * mean_tr) + (600 * mean_ts)
    total_judge_hours = total_judge_seconds / 3600.0

    print("\nExecution Time Projection for N=200 (4 Configs):")
    print(f"  T-D mean: {mean_td:.2f}s -> 800 calls = {800 * mean_td / 60:.1f} min")
    print(f"  T-F mean: {mean_tf:.2f}s -> 600 calls = {600 * mean_tf / 60:.1f} min")
    print(f"  T-R mean: {mean_tr:.2f}s -> 800 calls = {800 * mean_tr / 60:.1f} min")
    print(f"  T-S mean: {mean_ts:.2f}s -> 600 calls = {600 * mean_ts / 60:.1f} min")
    print(f"  Total Judge Calls: {total_judge_calls_4configs}")
    print(f"  Total Judge Time: {total_judge_seconds:.1f}s = {total_judge_hours:.2f} hours")

    report_payload = {
        "dataset_path": DATASET_PATH,
        "n_samples": len(selected_samples),
        "selected_sample_ids": [s["id"] for s in selected_samples],
        "vram_initial": vram_start,
        "vram_loaded": vram_bench,
        "ollama_ps": ollama_ps_output,
        "token_distribution": {
            "min": t_min,
            "p50": t_p50,
            "p95": t_p95,
            "p99": t_p99,
            "max": t_max,
            "safety_target_p99_x1_3": safety_target,
            "selected_num_ctx": selected_num_ctx,
            "threshold_80_percent": threshold_80,
            "prompts_exceeding_80": chunking_count
        },
        "sample_token_details": task_token_details,
        "task_latency_benchmarks": task_latency_benchmarks,
        "projection_n_200": {
            "n_samples": 200,
            "configs_count": 4,
            "total_calls": total_judge_calls_4configs,
            "total_seconds": total_judge_seconds,
            "total_hours": total_judge_hours
        }
    }

    os.makedirs(os.path.dirname(OUTPUT_REPORT_PATH), exist_ok=True)
    with open(OUTPUT_REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report_payload, f, indent=2, ensure_ascii=False)

    print(f"\n✅ Phase 3 complete. Report saved to: {OUTPUT_REPORT_PATH}")


if __name__ == "__main__":
    asyncio.run(main())
