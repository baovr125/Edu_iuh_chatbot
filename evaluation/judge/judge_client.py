#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unified LLM Judge Client
========================
Provides a unified interface with two robust backends:
1. OllamaJudgeBackend (Calls native Ollama API via httpx, bypasses buggy OpenAI proxy).
2. GeminiJudgeBackend (Calls Google GenAI SDK with multi-key rotation).

Features:
- Fixed seed and temperature=0.0.
- Pydantic schema validation with automatic retry <= 2 on malformed JSON.
- Context overflow detection (> 80% num_ctx on Ollama) without silent truncation.
- Persistent SHA256 disk caching based on (judge_name, prompt_version, content).
- Concurrency throttling and per-call metric recording (latency, tokens, overflow).
"""

import os
import sys
import json
import time
import hashlib
import asyncio
import socket
from abc import ABC, abstractmethod
from typing import Dict, Any, Tuple, Type, Optional, List
import httpx
from pydantic import BaseModel, ValidationError

# Force IPv4 to prevent connection hangs in WSL/Linux environments
_orig_getaddrinfo = socket.getaddrinfo
def _ipv4_only(host, port, family=0, type=0, proto=0, flags=0):
    return _orig_getaddrinfo(host, port, socket.AF_INET, type, proto, flags)
socket.getaddrinfo = _ipv4_only

from evaluation.judge.prompts import JUDGE_PROMPT_VERSION

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CACHE_DIR = os.path.join(WORKSPACE_ROOT, "evaluation", "data")
CACHE_FILE = os.path.join(CACHE_DIR, "judge_cache.jsonl")


class BaseJudgeBackend(ABC):
    def __init__(self, name: str, model_name: str, concurrency: int = 2, cache_file: Optional[str] = None):
        self.name = name
        self.model_name = model_name
        self.concurrency = concurrency
        self.cache_file = cache_file or CACHE_FILE
        self.sem = asyncio.Semaphore(concurrency)
        self.cache: Dict[str, Dict[str, Any]] = {}
        self._load_cache()

    def _load_cache(self):
        if self.cache_file and os.path.exists(self.cache_file):
            try:
                with open(self.cache_file, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if line:
                            data = json.loads(line)
                            key = data.get("cache_key")
                            if key:
                                self.cache[key] = data
            except Exception:
                pass

    def _save_cache_entry(self, cache_key: str, data: Dict[str, Any]):
        self.cache[cache_key] = data
        if self.cache_file:
            os.makedirs(os.path.dirname(self.cache_file), exist_ok=True)
            try:
                with open(self.cache_file, "a", encoding="utf-8") as f:
                    f.write(json.dumps(data, ensure_ascii=False) + "\n")
            except Exception:
                pass

    def _compute_cache_key(self, system_prompt: str, user_content: str) -> str:
        num_ctx = getattr(self, "num_ctx", "N/A")
        seed = getattr(self, "seed", "N/A")
        temperature = getattr(self, "temperature", 0.0)
        payload = f"{self.name}|{self.model_name}|{JUDGE_PROMPT_VERSION}|num_ctx={num_ctx}|seed={seed}|temp={temperature}|{system_prompt}|{user_content}"
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    @abstractmethod
    async def _call_llm_raw(self, system_prompt: str, user_content: str) -> Dict[str, Any]:
        """
        Executes raw LLM call.
        Must return dict:
        {
            "raw_text": str,
            "prompt_tokens": int,
            "completion_tokens": int,
            "latency_ms": int,
            "model_used": str,
            "context_overflow": bool,
            "error": Optional[str]
        }
        """
        pass

    async def evaluate(
        self,
        system_prompt: str,
        user_content: str,
        schema_cls: Type[BaseModel],
        max_retries: int = 2
    ) -> Tuple[Optional[BaseModel], Dict[str, Any]]:
        cache_key = self._compute_cache_key(system_prompt, user_content)
        if cache_key in self.cache:
            entry = self.cache[cache_key]
            try:
                parsed = schema_cls.model_validate_json(entry["parsed_json_str"])
                meta = dict(entry["meta"])
                meta["cache_hit"] = True
                return parsed, meta
            except Exception:
                pass

        async with self.sem:
            last_err = None
            for attempt in range(max_retries + 1):
                res = await self._call_llm_raw(system_prompt, user_content)
                raw_text = res.get("raw_text", "").strip()
                if not raw_text:
                    last_err = res.get("error", "Empty response from judge")
                    if last_err and ("503" in last_err or "429" in last_err or "rate-limited" in last_err):
                        break
                    await asyncio.sleep(0.5)
                    continue

                # Strip markdown fences if present
                clean_json_str = raw_text
                if clean_json_str.startswith("```"):
                    clean_json_str = clean_json_str.split("\n", 1)[1]
                    clean_json_str = clean_json_str.rsplit("```", 1)[0].strip()

                try:
                    parsed_obj = schema_cls.model_validate_json(clean_json_str)
                    meta = {
                        "model_used": res.get("model_used", self.model_name),
                        "prompt_tokens": res.get("prompt_tokens", 0),
                        "completion_tokens": res.get("completion_tokens", 0),
                        "latency_ms": res.get("latency_ms", 0),
                        "context_overflow": res.get("context_overflow", False),
                        "cache_hit": False,
                        "judge_name": self.name,
                        "attempts": attempt + 1
                    }
                    # Save to persistent cache
                    cache_record = {
                        "cache_key": cache_key,
                        "parsed_json_str": parsed_obj.model_dump_json(),
                        "meta": meta
                    }
                    self._save_cache_entry(cache_key, cache_record)
                    return parsed_obj, meta
                except (ValidationError, json.JSONDecodeError) as pe:
                    last_err = f"Validation attempt {attempt + 1} failed: {pe}"
                    await asyncio.sleep(0.5)

            # Failure after retries
            return None, {
                "model_used": self.model_name,
                "error": last_err,
                "judge_name": self.name,
                "attempts": max_retries + 1,
                "cache_hit": False
            }


class OllamaJudgeBackend(BaseJudgeBackend):
    def __init__(
        self,
        base_url: str = "http://127.0.0.1:11434",
        model_name: str = "qwen2.5:7b",
        num_ctx: int = 16384,
        seed: int = 31,
        keep_alive: str = "5m",
        concurrency: int = 2,
        cache_file: Optional[str] = None
    ):
        super().__init__(name="JudgeA_Ollama", model_name=model_name, concurrency=concurrency, cache_file=cache_file)
        self.base_url = base_url.rstrip("/")
        self.num_ctx = num_ctx
        self.seed = seed
        self.temperature = 0.0
        self.keep_alive = keep_alive

    async def _call_llm_raw(self, system_prompt: str, user_content: str) -> Dict[str, Any]:
        payload = {
            "model": self.model_name,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content}
            ],
            "stream": False,
            "format": "json",
            "keep_alive": self.keep_alive,
            "options": {
                "temperature": 0.0,
                "seed": self.seed,
                "num_ctx": self.num_ctx
            }
        }

        t0 = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                resp = await client.post(f"{self.base_url}/api/chat", json=payload)
                resp.raise_for_status()
                data = resp.json()
                latency_ms = int((time.perf_counter() - t0) * 1000)

                raw_text = data.get("message", {}).get("content", "")
                p_tokens = data.get("prompt_eval_count", 0)
                c_tokens = data.get("eval_count", 0)
                context_overflow = p_tokens > int(self.num_ctx * 0.8)

                return {
                    "raw_text": raw_text,
                    "prompt_tokens": p_tokens,
                    "completion_tokens": c_tokens,
                    "latency_ms": latency_ms,
                    "model_used": self.model_name,
                    "context_overflow": context_overflow,
                    "error": None
                }
        except Exception as e:
            latency_ms = int((time.perf_counter() - t0) * 1000)
            return {
                "raw_text": "",
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "latency_ms": latency_ms,
                "model_used": self.model_name,
                "context_overflow": False,
                "error": str(e)
            }


class GeminiJudgeBackend(BaseJudgeBackend):
    def __init__(
        self,
        model_name: str = "gemini-3.1-flash-lite",
        concurrency: int = 3
    ):
        super().__init__(name="JudgeB_Gemini", model_name=model_name, concurrency=concurrency)
        self.seed = 31
        self.num_ctx = 32768
        self.temperature = 0.0
        self.clients = self._init_gemini_clients()
        self.key_idx = 0
        self.circuit_broken = False
        self.consecutive_errors = 0
        self.retry_after = 0.0
        self.circuit_trips = 0
        self.max_circuit_trips = 6

    def _init_gemini_clients(self) -> List[Any]:
        from google import genai
        import re
        keys = []
        env_key = os.getenv("GEMINI_API_KEY", "")
        if env_key:
            keys.extend([k.strip() for k in env_key.split(",") if k.strip()])

        env_file = os.path.join(WORKSPACE_ROOT, ".env")
        if os.path.exists(env_file):
            try:
                with open(env_file, "r", encoding="utf-8") as f:
                    for line in f:
                        if "GEMINI_API_KEY" in line:
                            m = re.search(r'["\']([^"\']+)["\']', line)
                            if m and m.group(1) not in keys:
                                keys.append(m.group(1))
            except Exception:
                pass

        clients = []
        for k in keys:
            try:
                clients.append(genai.Client(api_key=k))
            except Exception:
                pass
        return clients

    async def _call_llm_raw(self, system_prompt: str, user_content: str) -> Dict[str, Any]:
        if not self.clients:
            return {"raw_text": "", "error": "No Gemini API keys found in environment"}
        now = time.time()
        if self.circuit_broken:
            if now < self.retry_after:
                wait_sec = int(self.retry_after - now)
                return {"raw_text": "", "error": f"Gemini API circuit broken due to persistent 503/429 (retry scheduled in {wait_sec}s)"}
            elif self.circuit_trips >= self.max_circuit_trips:
                return {"raw_text": "", "error": "Gemini API circuit permanently open after 6 retry attempts"}

        from google.genai import types

        t0 = time.perf_counter()
        cfg = types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=0.0,
            response_mime_type="application/json"
        )

        max_attempts = len(self.clients)
        for attempt in range(max_attempts):
            client = self.clients[self.key_idx % len(self.clients)]
            self.key_idx += 1
            try:
                def _gen():
                    return client.models.generate_content(
                        model=self.model_name,
                        contents=user_content,
                        config=cfg
                    )
                resp = await asyncio.wait_for(asyncio.to_thread(_gen), timeout=30.0)
                latency_ms = int((time.perf_counter() - t0) * 1000)
                raw_text = resp.text.strip() if resp.text else ""
                p_tokens = resp.usage_metadata.prompt_token_count if resp.usage_metadata else 0
                c_tokens = resp.usage_metadata.candidates_token_count if resp.usage_metadata else 0
                self.consecutive_errors = 0
                self.circuit_broken = False
                self.circuit_trips = 0

                return {
                    "raw_text": raw_text,
                    "prompt_tokens": p_tokens,
                    "completion_tokens": c_tokens,
                    "latency_ms": latency_ms,
                    "model_used": self.model_name,
                    "context_overflow": False,
                    "error": None
                }
            except Exception as e:
                err_str = str(e)
                if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str or "503" in err_str:
                    await asyncio.sleep(0.3)
                    continue
                await asyncio.sleep(0.2)

        self.consecutive_errors += 1
        if self.consecutive_errors >= 2:
            self.circuit_broken = True
            self.circuit_trips += 1
            self.retry_after = time.time() + 900.0  # 15 minutes retry

        latency_ms = int((time.perf_counter() - t0) * 1000)
        return {
            "raw_text": "",
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "latency_ms": latency_ms,
            "model_used": self.model_name,
            "context_overflow": False,
            "error": "All Gemini API clients failed or rate-limited"
        }



# ============================================================================
# H7: Strict API judge backend (Gemini / Gemma) replacing the local 7B judge
# ============================================================================

GENERATOR_MODEL = "gemini-3.5-flash-lite"
JUDGE_BACKOFF_503_SECONDS = [5, 10, 20, 40, 60]
JUDGE_MAX_MINUTE_429_WAIT_SEC = 90.0
JUDGE_MAX_MINUTE_429_RETRIES = 5


class JudgeQuotaExhausted(RuntimeError):
    """Raised when every API key is exhausted / call budget reached. Caller must checkpoint and stop."""


def classify_judge_error(err: Exception) -> Tuple[str, float]:
    """Returns (code, wait_seconds) for an API exception."""
    import re
    msg = str(err).lower()
    if isinstance(err, (asyncio.TimeoutError, TimeoutError)) or any(
        k in msg for k in ("timed out", "timeout", "deadline")
    ):
        return "TIMEOUT", 0.0
    if "429" in msg or "resource_exhausted" in msg or "quota" in msg or "rate limit" in msg:
        if re.search(r"per[_\s]?day|daily|\brpd\b|exceeded your current quota", msg):
            return "429_DAILY_QUOTA", 0.0
        m = re.search(r"(?:retry\s+in\s+|retrydelay['\":\s]+|retry-after['\":\s]+)(\d+(?:\.\d+)?)\s*s?", msg)
        if m:
            w = float(m.group(1))
            if w > JUDGE_MAX_MINUTE_429_WAIT_SEC:
                return "429_DAILY_QUOTA", 0.0
            return "429_MINUTE_QUOTA", max(1.0, w)
        return "429_MINUTE_QUOTA", 60.0
    if "503" in msg or "unavailable" in msg or "overloaded" in msg or "500" in msg or "internal" in msg:
        return "503_SERVICE_UNAVAILABLE", 0.0
    return "OTHER_ERROR", 0.0


def load_gemini_keys_for_judge() -> List[str]:
    """Loads distinct GEMINI_API_KEY values from env/.env. Never prints key values."""
    import re
    keys: List[str] = []
    for k in os.getenv("GEMINI_API_KEY", "").split(","):
        k = k.strip().strip("\"'")
        if k and k not in keys:
            keys.append(k)
    env_file = os.path.join(WORKSPACE_ROOT, ".env")
    if os.path.exists(env_file):
        try:
            with open(env_file, "r", encoding="utf-8") as f:
                for line in f:
                    if "GEMINI_API_KEY" not in line:
                        continue
                    m = re.search(r'["\']([^"\']+)["\']', line)
                    if m:
                        val = m.group(1).strip()
                    elif re.search(r'GEMINI_API_KEY\s*=', line):
                        val = re.split(r'GEMINI_API_KEY\s*=', line, maxsplit=1)[1].split("#")[0].strip().strip("\"'")
                    else:
                        continue
                    if val and val not in keys:
                        keys.append(val)
        except Exception:
            pass
    return keys


class GeminiStrictJudgeBackend(BaseJudgeBackend):
    """
    API judge with the same hardening as the Phase G harness:
      - 503/timeout: 5 bounded retries (5/10/20/40/60s) on the same key.
      - 429 minute quota: wait (<=90s) and retry on the same key.
      - 429 daily quota: rotate to next key (same model); when all keys are exhausted raise
        JudgeQuotaExhausted so the runner checkpoints (the persistent cache makes runs resumable).
      - Every attempt appended to a calls log (timestamp+tz, key_index, model, model_returned, retries,
        error code, error message <=300 chars, latency).
      - Judge model must differ from the generator model unless allow_generator_model=True
        (avoids self-preference bias).
      - Gemma models do not accept system_instruction / JSON mime type: system prompt is folded into the content.
    """

    def __init__(
        self,
        model_name: str = "gemini-3.1-flash-lite",
        concurrency: int = 1,
        cache_file: Optional[str] = None,
        delay_sec: float = 2.0,
        keys: Optional[List[str]] = None,
        calls_log: Optional[str] = None,
        allow_generator_model: bool = False,
        max_calls: Optional[int] = None,
        backend_fn=None,
        sleep_fn=None,
    ):
        if model_name == GENERATOR_MODEL and not allow_generator_model:
            raise ValueError(
                f"Judge model equals generator model '{GENERATOR_MODEL}' (self-preference bias). "
                "Use gemini-3.1-flash-lite or a gemma-4 model, or pass allow_generator_model=True explicitly."
            )
        cache_file = cache_file or os.path.join(CACHE_DIR, f"judge_cache_{model_name.replace('/', '_')}.jsonl")
        super().__init__(name=f"Judge_{model_name}", model_name=model_name, concurrency=concurrency, cache_file=cache_file)
        self.seed = 31
        self.num_ctx = 1000000
        self.temperature = 0.0
        self.delay_sec = delay_sec
        self.keys = keys if keys is not None else load_gemini_keys_for_judge()
        self.key_idx = 0
        self.total_calls = 0
        self.max_calls = max_calls
        self.backend_fn = backend_fn
        self.sleep_fn = sleep_fn or asyncio.sleep
        self.calls_log = calls_log or os.path.join(WORKSPACE_ROOT, "evaluation", "results", f"_judge_calls_{model_name}.log")
        self._lock = asyncio.Lock()

    def _log(self, rec: Dict[str, Any]):
        from datetime import datetime
        rec = {"timestamp": datetime.now().astimezone().isoformat(), **rec}
        if rec.get("error_message"):
            rec["error_message"] = str(rec["error_message"])[:300]
        try:
            os.makedirs(os.path.dirname(self.calls_log), exist_ok=True)
            with open(self.calls_log, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        except Exception:
            pass

    async def _rotate(self, failed_idx: int):
        async with self._lock:
            if self.key_idx == failed_idx:
                self.key_idx += 1

    async def _real_call(self, api_key: str, system_prompt: str, user_content: str):
        from google import genai
        from google.genai import types
        is_gemma = self.model_name.startswith("gemma")
        if is_gemma:
            contents = system_prompt + "\n\n" + user_content
            cfg = types.GenerateContentConfig(temperature=0.0)
        else:
            contents = user_content
            cfg = types.GenerateContentConfig(
                system_instruction=system_prompt, temperature=0.0, response_mime_type="application/json"
            )
        client = genai.Client(api_key=api_key)

        def _gen():
            return client.models.generate_content(model=self.model_name, contents=contents, config=cfg)

        return await asyncio.wait_for(asyncio.to_thread(_gen), timeout=120.0)

    async def _call_llm_raw(self, system_prompt: str, user_content: str) -> Dict[str, Any]:
        retries = 0
        r503 = 0
        r429 = 0
        while True:
            if self.key_idx >= len(self.keys):
                raise JudgeQuotaExhausted("ALL_KEYS_EXHAUSTED")
            if self.max_calls is not None and self.total_calls >= self.max_calls:
                raise JudgeQuotaExhausted("MAX_CALLS_REACHED")
            kidx = self.key_idx
            api_key = self.keys[kidx]
            self.total_calls += 1
            t0 = time.perf_counter()
            try:
                if self.backend_fn is not None:
                    resp = await self.backend_fn(
                        api_key=api_key, key_index=kidx, model=self.model_name,
                        system_prompt=system_prompt, user_content=user_content,
                    )
                else:
                    resp = await self._real_call(api_key, system_prompt, user_content)
                latency_ms = int((time.perf_counter() - t0) * 1000)
                raw_text = (getattr(resp, "text", None) or "").strip()
                usage = getattr(resp, "usage_metadata", None)
                p_tok = getattr(usage, "prompt_token_count", 0) if usage else 0
                c_tok = getattr(usage, "candidates_token_count", 0) if usage else 0
                returned = getattr(resp, "model_version", None) or self.model_name
                self._log({
                    "model": self.model_name, "model_returned": returned, "key_index": kidx,
                    "retries": retries, "status": "SUCCESS", "error_code": None,
                    "error_message": None, "latency_ms": latency_ms,
                })
                if self.delay_sec > 0:
                    await self.sleep_fn(self.delay_sec)
                return {
                    "raw_text": raw_text,
                    "prompt_tokens": p_tok or 0,
                    "completion_tokens": c_tok or 0,
                    "latency_ms": latency_ms,
                    "model_used": self.model_name,
                    "model_returned": returned,
                    "key_index": kidx,
                    "retries": retries,
                    "context_overflow": False,
                    "error": None if raw_text else "EMPTY_RESPONSE",
                }
            except JudgeQuotaExhausted:
                raise
            except Exception as e:
                latency_ms = int((time.perf_counter() - t0) * 1000)
                code, wait = classify_judge_error(e)
                self._log({
                    "model": self.model_name, "model_returned": None, "key_index": kidx,
                    "retries": retries, "status": "ERROR", "error_code": code,
                    "error_message": str(e), "latency_ms": latency_ms,
                })
                if code in ("503_SERVICE_UNAVAILABLE", "TIMEOUT"):
                    if r503 < len(JUDGE_BACKOFF_503_SECONDS):
                        await self.sleep_fn(JUDGE_BACKOFF_503_SECONDS[r503])
                        r503 += 1
                        retries += 1
                        continue
                    raise JudgeQuotaExhausted(f"{code}_RETRIES_EXHAUSTED")
                if code == "429_MINUTE_QUOTA":
                    if r429 < JUDGE_MAX_MINUTE_429_RETRIES:
                        await self.sleep_fn(min(wait, JUDGE_MAX_MINUTE_429_WAIT_SEC))
                        r429 += 1
                        retries += 1
                        continue
                    code = "429_DAILY_QUOTA"
                if code == "429_DAILY_QUOTA":
                    await self._rotate(kidx)
                    r503 = 0
                    r429 = 0
                    retries += 1
                    continue
                return {
                    "raw_text": "", "prompt_tokens": 0, "completion_tokens": 0,
                    "latency_ms": latency_ms, "model_used": self.model_name,
                    "key_index": kidx, "retries": retries, "context_overflow": False,
                    "error": f"OTHER_ERROR: {str(e)[:200]}",
                }


def make_judge_backend(
    kind: str,
    model: str,
    base_url: str = "http://127.0.0.1:11434",
    num_ctx: int = 8192,
    seed: int = 31,
    concurrency: int = 1,
    cache_file: Optional[str] = None,
    delay_sec: float = 2.0,
    max_calls: Optional[int] = None,
    allow_generator_model: bool = False,
) -> BaseJudgeBackend:
    """Factory: kind in {'gemini' (API: gemini-3.1 / gemma-4), 'ollama' (legacy local)}."""
    if kind == "ollama":
        return OllamaJudgeBackend(base_url=base_url, model_name=model, num_ctx=num_ctx, seed=seed,
                                  concurrency=concurrency, cache_file=cache_file)
    return GeminiStrictJudgeBackend(model_name=model, concurrency=concurrency, cache_file=cache_file,
                                    delay_sec=delay_sec, max_calls=max_calls,
                                    allow_generator_model=allow_generator_model)
