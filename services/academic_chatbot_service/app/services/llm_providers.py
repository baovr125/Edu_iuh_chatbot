import os
import json
import asyncio
import httpx
import re
from abc import ABC, abstractmethod
from typing import AsyncGenerator, Dict, Any, List
from google import genai
from google.genai import types

from app.utils.logger import logger
from app.services.rag_service import get_gemini, GEMINI_MODELS

_gemini_clients_pool: List[Any] = []

def _get_gemini_clients_pool() -> List[Any]:
    global _gemini_clients_pool
    if not _gemini_clients_pool:
        keys = []
        env_key = os.getenv("GEMINI_API_KEY", "")
        if env_key:
            keys.append(env_key)

        root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
        env_file = os.path.join(root_dir, ".env")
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

        for k in keys:
            try:
                _gemini_clients_pool.append(genai.Client(api_key=k))
            except Exception as e:
                logger.warning(f"Failed to initialize Gemini client: {e}")

        if not _gemini_clients_pool:
            default_client = get_gemini()
            if default_client:
                _gemini_clients_pool.append(default_client)
    return _gemini_clients_pool

class BaseLLMProvider(ABC):
    def __init__(self):
        self.last_used_model = "Unknown"

    @abstractmethod
    async def generate_stream(self, system_instruction: str, history_dicts: List[Dict[str, str]]) -> AsyncGenerator[Dict[str, Any], None]:
        pass
        
    @abstractmethod
    async def generate_text(self, prompt: str, system_instruction: str = "", temperature: float = 0.0, max_tokens: int = 2048) -> str:
        pass

class GeminiProvider(BaseLLMProvider):
    async def generate_stream(self, system_instruction: str, history_dicts: List[Dict[str, str]]) -> AsyncGenerator[Dict[str, Any], None]:
        clients = _get_gemini_clients_pool()
        if not clients:
            yield {"text": "⚠️ Lỗi AI: Gemini client chưa khởi tạo"}
            return

        chat_history = []
        for msg in history_dicts[:-1]:
            chat_history.append(types.Content(role=msg["role"], parts=[types.Part.from_text(text=msg["content"])]))
        last_msg = history_dicts[-1]["content"] if history_dicts else ""

        stream_iter = None
        first_chunk = None
        last_err = None

        max_attempts = max(len(clients) * 2, 4)
        for attempt in range(max_attempts):
            client = clients[attempt % len(clients)]
            for model_name in GEMINI_MODELS:
                try:
                    cfg_kwargs = {
                        "system_instruction": system_instruction,
                        "temperature": 0.2,
                    }
                    def _start_stream(c=client, m_name=model_name, c_kwargs=cfg_kwargs):
                        chat_session = c.chats.create(
                            model=m_name,
                            config=types.GenerateContentConfig(**c_kwargs),
                            history=chat_history
                        )
                        st = chat_session.send_message_stream(last_msg)
                        it = iter(st)
                        fc = next(it, None)
                        return it, fc

                    stream_iter, first_chunk = await asyncio.to_thread(_start_stream)
                    self.last_used_model = model_name
                    break
                except Exception as e:
                    err_msg = str(e)
                    if "429" in err_msg or "RESOURCE_EXHAUSTED" in err_msg:
                        logger.warning(f"Gemini stream 429 on model {model_name}. Rotating...")
                        break
                    logger.warning(f"Error streaming content with model {model_name}: {e}")
                    last_err = e
                    continue

            if stream_iter:
                break

            if (attempt + 1) % len(clients) == 0:
                await asyncio.sleep(5.0)
            else:
                await asyncio.sleep(0.3)

        if not stream_iter:
            err_str = str(last_err) if last_err else "All Gemini models failed."
            yield {"text": f"⚠️ Lỗi AI: {err_str}"}
            return

        if first_chunk and first_chunk.text:
            yield {"text": first_chunk.text}

        while True:
            chunk = await asyncio.to_thread(lambda: next(stream_iter, None))
            if chunk is None:
                break
            
            chunk_data = {"text": chunk.text if chunk.text else ""}
            if hasattr(chunk, 'usage_metadata') and chunk.usage_metadata:
                chunk_data["prompt_tokens"] = getattr(chunk.usage_metadata, 'prompt_token_count', 0)
                chunk_data["completion_tokens"] = getattr(chunk.usage_metadata, 'candidates_token_count', 0)
            
            if chunk_data["text"] or "prompt_tokens" in chunk_data:
                yield chunk_data

    async def generate_text(self, prompt: str, system_instruction: str = "", temperature: float = 0.0, max_tokens: int = 2048) -> str:
        clients = _get_gemini_clients_pool()
        if not clients:
            return prompt

        cfg_kwargs = {"temperature": temperature}
        if system_instruction:
            cfg_kwargs["system_instruction"] = system_instruction

        max_attempts = max(len(clients) * 3, 6)
        for attempt in range(max_attempts):
            client = clients[attempt % len(clients)]
            for model_name in GEMINI_MODELS:
                try:
                    def _generate(c=client, m=model_name):
                        return c.models.generate_content(
                            model=m,
                            contents=prompt,
                            config=types.GenerateContentConfig(**cfg_kwargs)
                        )
                    response = await asyncio.to_thread(_generate)
                    self.last_used_model = model_name
                    return response.text.strip()
                except Exception as e:
                    err_msg = str(e)
                    if "429" in err_msg or "RESOURCE_EXHAUSTED" in err_msg:
                        logger.warning(f"Gemini 429 on model {model_name} (key index {attempt % len(clients)}). Rotating...")
                        break
                    logger.warning(f"Gemini generate_text failed for model {model_name}: {e}")
                    continue

            if (attempt + 1) % len(clients) == 0:
                await asyncio.sleep(5.0)
            else:
                await asyncio.sleep(0.3)

        return prompt


class OpenAICompatibleProvider(BaseLLMProvider):
    def __init__(self, base_url: str, api_key: str, model_name: str, fallback_provider: BaseLLMProvider = None):
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key
        self.model_name = model_name
        self.fallback_provider = fallback_provider
        self.last_used_model = model_name

    async def generate_stream(self, system_instruction: str, history_dicts: List[Dict[str, str]]) -> AsyncGenerator[Dict[str, Any], None]:
        messages = [{"role": "system", "content": system_instruction}]
        for msg in history_dicts:
            role = "assistant" if msg["role"] == "model" else msg["role"]
            messages.append({"role": role, "content": msg["content"]})

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": self.model_name,
            "messages": messages,
            "stream": True,
            "temperature": 0.2,
            "top_p": 0.8,
            "chat_template_kwargs": {"enable_thinking": False}
        }

        fallback_triggered = False
        stream_error = None
        buffer_str = ""

        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                async with client.stream("POST", f"{self.base_url}/chat/completions", headers=headers, json=payload) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            data_str = line[6:].strip()
                            if data_str == "[DONE]":
                                break
                            if not data_str:
                                continue
                            try:
                                data = json.loads(data_str)
                                chunk_data = {"text": ""}
                                
                                if "usage" in data and data["usage"]:
                                    chunk_data["prompt_tokens"] = data["usage"].get("prompt_tokens", 0)
                                    chunk_data["completion_tokens"] = data["usage"].get("completion_tokens", 0)
                                    
                                if "choices" in data and len(data["choices"]) > 0:
                                    delta = data["choices"][0].get("delta", {})
                                    content = delta.get("content", "")
                                    if content:
                                        buffer_str += content
                                        
                                        if len(buffer_str) > 0:
                                            chunk_data["text"] = buffer_str
                                            buffer_str = ""
                                            yield chunk_data
                                            continue
                                            
                                if "prompt_tokens" in chunk_data and "text" not in chunk_data:
                                    yield chunk_data
                            except json.JSONDecodeError:
                                logger.warning(f"Failed to parse SSE JSON: {data_str}")
                                
                    if buffer_str:
                        yield {"text": buffer_str}
        except Exception as e:
            logger.warning(f"Local LLM stream failed: {e}. Falling back to Gemini...")
            fallback_triggered = True
            stream_error = e

        if fallback_triggered and self.fallback_provider:
            async for chunk in self.fallback_provider.generate_stream(system_instruction, history_dicts):
                self.last_used_model = getattr(self.fallback_provider, "last_used_model", "Gemini-Fallback")
                yield chunk
        elif fallback_triggered:
            yield {"text": f"⚠️ Lỗi AI Local và không có Fallback: {str(stream_error)}"}

    async def generate_text(self, prompt: str, system_instruction: str = "", temperature: float = 0.0, max_tokens: int = 2048) -> str:
        messages = []
        if system_instruction:
            messages.append({"role": "system", "content": system_instruction})
        messages.append({"role": "user", "content": prompt})
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": self.model_name,
            "messages": messages,
            "stream": False,
            "temperature": temperature if temperature > 0 else 0.2,
            "top_p": 0.8,
            "max_tokens": max_tokens,
            "chat_template_kwargs": {"enable_thinking": False}
        }
        
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(f"{self.base_url}/chat/completions", headers=headers, json=payload)
                response.raise_for_status()
                data = response.json()
                if "choices" in data and len(data["choices"]) > 0:
                    text = data["choices"][0]["message"]["content"].strip()
                    import re
                    text = re.sub(r'<think[\s\S]*?</think>\n*', '', text, flags=re.IGNORECASE)
                    text = re.sub(r'<thinking[\s\S]*?</thinking>\n*', '', text, flags=re.IGNORECASE)
                    return text.strip()
        except Exception as e:
            logger.warning(f"Local LLM generate_text failed: {e}. Falling back to Gemini...")
            if self.fallback_provider:
                res = await self.fallback_provider.generate_text(prompt, system_instruction, temperature)
                self.last_used_model = getattr(self.fallback_provider, "last_used_model", "Gemini-Fallback")
                return res
        
        return prompt

def get_llm_provider() -> BaseLLMProvider:
    provider = os.getenv("LLM_PROVIDER", "openai").lower()  # "openai" = endpoint tương thích OpenAI (vLLM/Ollama)
    if provider == "openai":
        return OpenAICompatibleProvider(
            base_url=os.getenv("OPENAI_BASE_URL", "http://host.docker.internal:11434/v1"),
            api_key=os.getenv("OPENAI_API_KEY", "ollama"),
            model_name=os.getenv("OPENAI_MODEL_NAME", "QuantTrio/Qwen3.6-35B-A3B-AWQ"),
            fallback_provider=GeminiProvider()
        )
    return GeminiProvider()

def get_rewriter_provider() -> BaseLLMProvider:
    provider = os.getenv("REWRITER_PROVIDER", "openai").lower()
    if provider == "openai":
        return OpenAICompatibleProvider(
            base_url=os.getenv("OPENAI_BASE_URL", "http://host.docker.internal:11434/v1"),
            api_key=os.getenv("OPENAI_API_KEY", "ollama"),
            model_name=os.getenv("OLLAMA_REWRITER_MODEL", "QuantTrio/Qwen3.6-35B-A3B-AWQ"),
            fallback_provider=GeminiProvider()
        )
    return GeminiProvider()
