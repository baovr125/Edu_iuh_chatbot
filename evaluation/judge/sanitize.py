#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Answer & Context Sanitizer for LLM Judge
========================================
Extracts clean, user-visible answers by stripping reasoning tags (<thinking>),
Self-RAG tags, and system XML wrappers, while preserving the raw answer.
Ensures no evaluation config names leak into texts evaluated by judges.
"""

import re
from typing import Tuple, Dict, Any, List


def strip_all_internal_tags(text: str) -> str:
    """Removes thinking tags, self-reflection tags, and system XML blocks."""
    if not text:
        return ""
    # 1. Remove thinking / think tags
    cleaned = re.sub(r"<thinking>[\s\S]*?</thinking>\s*", "", text, flags=re.IGNORECASE)
    cleaned = re.sub(r"<think>[\s\S]*?</think>\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"<self-reflection>[\s\S]*?</self-reflection>\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"<reflection>[\s\S]*?</reflection>\s*", "", cleaned, flags=re.IGNORECASE)

    # 2. Remove Self-RAG inline tags if any leaked outside thinking
    cleaned = re.sub(r"<doc_relevance>[\s\S]*?</doc_relevance>\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"<conflict_detected>[\s\S]*?</conflict_detected>\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"<answer_confidence>[\s\S]*?</answer_confidence>\s*", "", cleaned, flags=re.IGNORECASE)

    # 3. Remove suggested_queries and security reminders
    cleaned = re.sub(r"<suggested_queries>[\s\S]*?</suggested_queries>\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"<security_reminder>[\s\S]*?</security_reminder>\s*", "", cleaned, flags=re.IGNORECASE)

    return cleaned.strip()


def parse_self_reflection_tags(text: str) -> Dict[str, str]:
    """Extracts Self-RAG reflection tags for evaluation observability."""
    if not text:
        return {"doc_relevance": "UNKNOWN", "conflict_detected": "UNKNOWN", "answer_confidence": "UNKNOWN"}

    content = text
    m_think = re.search(r"<thinking>([\s\S]*?)</thinking>", text, flags=re.IGNORECASE)
    if m_think:
        content = m_think.group(1)

    doc_rel = re.search(r"<doc_relevance>\s*(\w+)\s*</doc_relevance>", content, re.IGNORECASE)
    conflict = re.search(r"<conflict_detected>\s*(\w+)\s*</conflict_detected>", content, re.IGNORECASE)
    conf = re.search(r"<answer_confidence>\s*(\w+)\s*</answer_confidence>", content, re.IGNORECASE)

    return {
        "doc_relevance": doc_rel.group(1).upper() if doc_rel else "UNKNOWN",
        "conflict_detected": conflict.group(1).upper() if conflict else "UNKNOWN",
        "answer_confidence": conf.group(1).upper() if conf else "UNKNOWN",
    }


def sanitize_generation_output(raw_text: str) -> Tuple[str, str, Dict[str, str]]:
    """
    Returns (user_visible_answer, raw_text, parsed_reflections).
    """
    raw_str = raw_text or ""
    reflections = parse_self_reflection_tags(raw_str)
    user_vis = strip_all_internal_tags(raw_str)
    return user_vis, raw_str, reflections


def wrap_for_judge_sandbox(tag: str, content: str) -> str:
    """
    Wraps text inside an XML-like data container and explicitly marks it
    as evaluated data to defend against judge prompt injections.
    """
    safe_content = (content or "").strip()
    return f"<{tag}>\n{safe_content}\n</{tag}>"
