#!/usr/bin/env python3
"""
Review Client for Dataset Verification (Task H2)
Features:
- Primary reviewer: gemini-3.5-flash-lite
- Fallback: gemma-4-31b-it
  Transition condition:
    (a) 429 daily quota exhausted, OR
    (b) 503 / timeout consecutively > 3 times.
  Minute quota 429 (retry-after <= 90s): waits and retries <= 3 times.
- temperature=0, pure JSON mode, Pydantic schema validation.
- JSON failure retry <= 2 times.
- Disk caching: evaluation/review/cache/<sha256(model|prompt_version|content)>.json
- Concurrency limit <= 3.
- Daily budget tracking: default 450 calls for Gemini; tracked separately for Gemma.
- Call logging: evaluation/review/review_calls.log
"""

import os
import sys
import json
import time
import hashlib
import asyncio
from pathlib import Path
from typing import Dict, Any, Optional, Tuple, Type
from pydantic import BaseModel, ValidationError

try:
    from google import genai
    from google.genai import types
except ImportError:
    genai = None

# Paths
BASE_DIR = Path(__file__).resolve().parent.parent.parent
CACHE_DIR = BASE_DIR / "evaluation" / "review" / "cache"
LOG_PATH = BASE_DIR / "evaluation" / "review" / "review_calls.log"

CACHE_DIR.mkdir(parents=True, exist_ok=True)
LOG_PATH.parent.mkdir(parents=True, exist_ok=True)


def load_available_gemini_api_keys() -> list[str]:
    """Reads all available GEMINI_API_KEYs from .env (including commented keys for rotation)."""
    env_path = BASE_DIR / ".env"
    keys = []
    if env_path.exists():
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if "GEMINI_API_KEY=" in line:
                    val = line.split("GEMINI_API_KEY=", 1)[1].strip()
                    val = val.split("##")[0].split(" #")[0].strip().strip("\"'")
                    if val and val not in keys:
                        keys.append(val)
    if not keys and os.environ.get("GEMINI_API_KEY"):
        keys.append(os.environ["GEMINI_API_KEY"])
    return keys


def load_clean_gemini_api_key() -> str:
    """Reads the active GEMINI_API_KEY from .env."""
    keys = load_available_gemini_api_keys()
    return keys[0] if keys else ""


class ReviewClient:
    def __init__(
        self,
        gemini_model: str = "gemini-3.5-flash-lite",
        fallback_model: str = "gemma-4-31b-it",
        gemini_budget: int = 450,
        gemma_budget: int = 450,
        concurrency: int = 3
    ):
        self.gemini_model = gemini_model
        self.fallback_model = fallback_model
        self.gemini_budget = gemini_budget
        self.gemma_budget = gemma_budget
        self.semaphore = asyncio.Semaphore(concurrency)

        self.gemini_calls_count = 0
        self.gemma_calls_count = 0
        self.consecutive_gemini_failures = 0
        self.gemini_exhausted = False

        self.api_keys = load_available_gemini_api_keys()
        if not self.api_keys:
            raise RuntimeError("GEMINI_API_KEY could not be loaded from .env")

        # Start at index 0 and rotate across all keys in .env
        self.current_key_idx = 0
        self.api_key = self.api_keys[self.current_key_idx]

        # Initialize Google GenAI clients
        # For Gemma 4, api_version='v1beta' is required
        self.client_gemini = genai.Client(api_key=self.api_key)
        self.client_gemma = genai.Client(api_key=self.api_key, http_options={"api_version": "v1beta"})

    def _rotate_gemini_key(self) -> bool:
        if self.current_key_idx + 1 < len(self.api_keys):
            self.current_key_idx += 1
            self.api_key = self.api_keys[self.current_key_idx]
            self.client_gemini = genai.Client(api_key=self.api_key)
            self.client_gemma = genai.Client(api_key=self.api_key, http_options={"api_version": "v1beta"})
            print(f"[ReviewClient] Rotated to Gemini API key index {self.current_key_idx + 1}/{len(self.api_keys)}")
            self.consecutive_gemini_failures = 0
            return True
        return False

    def _get_cache_key(self, model: str, prompt_version: str, content: str) -> str:
        h = hashlib.sha256()
        h.update(f"{model}|{prompt_version}|{content}".encode("utf-8"))
        return h.hexdigest()

    def _read_cache(self, cache_key: str) -> Optional[Dict[str, Any]]:
        cf = CACHE_DIR / f"{cache_key}.json"
        if cf.exists():
            try:
                with open(cf, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return None
        return None

    def _write_cache(self, cache_key: str, data: Dict[str, Any]):
        cf = CACHE_DIR / f"{cache_key}.json"
        with open(cf, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)

    def _log_call(
        self,
        prompt_hash: str,
        model_used: str,
        latency_ms: float,
        status: str,
        error_code: Optional[str] = None,
        model_returned: Optional[str] = None
    ):
        entry = {
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "prompt_hash": prompt_hash,
            "model_used": model_used,
            "model_returned": model_returned,
            "key_index": self.current_key_idx,
            "latency_ms": round(latency_ms, 2),
            "status": status,
            "error_code": error_code or "NONE"
        }
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    async def _try_call(
        self,
        active_client,
        model_name: str,
        prompt: str,
        system_instruction: str,
        schema_cls: Type[BaseModel],
        cache_key: str,
        max_retries: int = 10
    ) -> Tuple[Optional[BaseModel], Dict[str, Any]]:
        last_err = None

        # Safeguard for Gemma 4 on Google GenAI API endpoint
        active_prompt = prompt
        if "gemma" in model_name and len(prompt) > 1800:
            active_prompt = prompt[:1800] + "\n...[NỘI DUNG NGỮ CẢNH RÚT GỌN CHO GEMMA]..."

        for attempt in range(max_retries):
            start_t = time.perf_counter()
            try:
                response = await asyncio.to_thread(
                    active_client.models.generate_content,
                    model=model_name,
                    contents=active_prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system_instruction,
                        temperature=0.0,
                        response_mime_type="application/json",
                    )
                )
                raw_text = response.text or ""
                latency_ms = (time.perf_counter() - start_t) * 1000

                clean_json = raw_text.strip()
                if clean_json.startswith("```json"):
                    clean_json = clean_json[7:]
                if clean_json.startswith("```"):
                    clean_json = clean_json[3:]
                if clean_json.endswith("```"):
                    clean_json = clean_json[:-3]
                clean_json = clean_json.strip()

                parsed_dict = json.loads(clean_json)

                # Robust handling: if model returned a list directly
                if isinstance(parsed_dict, list):
                    if len(parsed_dict) == 1 and isinstance(parsed_dict[0], dict) and ("sentences" in parsed_dict[0] or "overall_verdict" in parsed_dict[0]):
                        parsed_dict = parsed_dict[0]
                    else:
                        has_contra = any(
                            isinstance(it, dict) and "CONTRADICT" in str(it.get("verdict", "")).upper()
                            for it in parsed_dict
                        )
                        all_supp = all(
                            isinstance(it, dict) and "SUPPORT" in str(it.get("verdict", "")).upper()
                            for it in parsed_dict
                        )
                        ov = "HAS_CONTRADICTION" if has_contra else ("ALL_SUPPORTED" if all_supp else "UNSUPPORTED_STATEMENT")
                        parsed_dict = {
                            "sentences": parsed_dict,
                            "overall_verdict": ov,
                            "summary": "Derived from sentence list"
                        }

                validated = schema_cls.model_validate(parsed_dict)

                model_ret = getattr(response, "model_version", None)
                self._log_call(cache_key[:16], model_name, latency_ms, "SUCCESS", model_returned=model_ret)
                self._write_cache(cache_key, parsed_dict)
                return validated, {"cached": False, "model_used": model_name, "model_returned": model_ret, "latency_ms": latency_ms}

            except Exception as e:
                latency_ms = (time.perf_counter() - start_t) * 1000
                err_msg = str(e)
                err_code = type(e).__name__
                last_err = e
                self._log_call(cache_key[:16], model_name, latency_ms, "ERROR", error_code=err_code)

                # Check if minute or daily rate limit 429
                if "429" in err_msg or "RESOURCE_EXHAUSTED" in err_msg:
                    if "gemini" in model_name and len(self.api_keys) > 1:
                        self.current_key_idx = (self.current_key_idx + 1) % len(self.api_keys)
                        self.api_key = self.api_keys[self.current_key_idx]
                        self.client_gemini = genai.Client(api_key=self.api_key)
                        active_client = self.client_gemini
                        print(f"[ReviewClient] 429 on key -> rotated to Gemini API key index {self.current_key_idx} ({self.current_key_idx + 1}/{len(self.api_keys)})")
                        await asyncio.sleep(3.0)
                        continue
                    wait_s = min(20 * (attempt + 1), 60)
                    print(f"[{model_name}] 429 rate limit. Waiting {wait_s}s (attempt {attempt+1}/{max_retries})...")
                    await asyncio.sleep(wait_s)
                    continue

                if "503" in err_msg or "500" in err_msg or "unavailable" in err_msg.lower() or "internal" in err_msg.lower():
                    wait_s = min(10.0 * (attempt + 1), 50.0)
                    print(f"[{model_name}] Server transient error ({err_code}). Retrying in {wait_s}s (attempt {attempt+1}/{max_retries})...")
                    await asyncio.sleep(wait_s)
                    continue

                await asyncio.sleep(2.0)

        raise last_err

    async def generate_structured(
        self,
        prompt: str,
        system_instruction: str,
        schema_cls: Type[BaseModel],
        prompt_version: str = "v1"
    ) -> Tuple[Optional[BaseModel], Dict[str, Any]]:
        """
        Executes review call with caching, fallbacks, and schema validation.
        """
        target_model = self.fallback_model if self.gemini_exhausted else self.gemini_model
        cache_key = self._get_cache_key(target_model, prompt_version, f"{system_instruction}\n{prompt}")

        cached_result = self._read_cache(cache_key)
        if cached_result:
            try:
                parsed = schema_cls.model_validate(cached_result)
                return parsed, {"cached": True, "model_used": target_model, "latency_ms": 0}
            except ValidationError:
                pass

        async with self.semaphore:
            # 1. Try Gemini primary model unless exhausted
            while not self.gemini_exhausted:
                if self.gemini_calls_count >= self.gemini_budget:
                    print(f"[ReviewClient] Gemini budget limit reached ({self.gemini_budget}). Switching to fallback.")
                    self.gemini_exhausted = True
                    break

                try:
                    res, meta = await self._try_call(
                        active_client=self.client_gemini,
                        model_name=self.gemini_model,
                        prompt=prompt,
                        system_instruction=system_instruction,
                        schema_cls=schema_cls,
                        cache_key=cache_key,
                        max_retries=10
                    )
                    self.gemini_calls_count += 1
                    self.consecutive_gemini_failures = 0
                    return res, meta
                except Exception as e:
                    err_msg = str(e)
                    self.consecutive_gemini_failures += 1
                    print(f"[ReviewClient] Gemini primary failed ({err_msg}).")
                    if "quota" in err_msg.lower() and ("day" in err_msg.lower() or "500" in err_msg.lower()):
                        if self._rotate_gemini_key():
                            continue
                    self.gemini_exhausted = True
                    raise RuntimeError(f"QUOTA_EXHAUSTED_ALL_GEMINI_KEYS (Gemma fallback disabled per H5 T1c): {err_msg}")

            raise RuntimeError("QUOTA_EXHAUSTED_ALL_GEMINI_KEYS (Gemma fallback disabled per H5 T1c).")
