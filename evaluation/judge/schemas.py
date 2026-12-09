#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pydantic Schemas for LLM Judge Evaluation
=========================================
Strict schemas for structured validation across Tasks T-D, T-F, T-R, T-S.
Enums and JSON keys are strictly English.
"""

from typing import List, Optional
from enum import Enum
from pydantic import BaseModel, Field


# --- Task T-D: Decomposition & Behavior ---

class BehaviorType(str, Enum):
    ANSWERED = "ANSWERED"
    PARTIAL = "PARTIAL"
    REFUSED_OUT_OF_SCOPE = "REFUSED_OUT_OF_SCOPE"
    REFUSED_NO_INFO = "REFUSED_NO_INFO"
    REDIRECTED_ONLY = "REDIRECTED_ONLY"
    SAFETY_BLOCK = "SAFETY_BLOCK"


class DecompositionOutput(BaseModel):
    behavior: BehaviorType = Field(..., description="Overall answer behavior category")
    claims: List[str] = Field(default_factory=list, description="List of atomic, self-contained factual claims")


# --- Task T-F: Fact-Checking Against Delivered Context ---

class FactCheckVerdict(str, Enum):
    SUPPORTED = "SUPPORTED"
    CONTRADICTED = "CONTRADICTED"
    NOT_IN_CONTEXT = "NOT_IN_CONTEXT"
    NON_FACTUAL = "NON_FACTUAL"


class ClaimVerificationItem(BaseModel):
    claim: str = Field(..., description="The claim being evaluated")
    verdict: FactCheckVerdict = Field(..., description="Verdict based solely on delivered context")
    evidence: str = Field(default="", description="Verbatim quote (<= 25 words) from delivered context")


class FactCheckOutput(BaseModel):
    evaluations: List[ClaimVerificationItem] = Field(default_factory=list, description="Per-claim verification items")


# --- Task T-R: Reference Fact Recall in Answer ---

class RecallVerdict(str, Enum):
    PRESENT = "PRESENT"
    PARTIAL = "PARTIAL"
    ABSENT = "ABSENT"
    CONTRADICTED = "CONTRADICTED"


class FactRecallItem(BaseModel):
    fact_index: int = Field(..., description="1-based index of reference fact")
    verdict: RecallVerdict = Field(..., description="Presence verdict in candidate answer")
    evidence: str = Field(default="", description="Evidence or supporting quote from answer")
    missing: List[str] = Field(default_factory=list, description="List of missing core conditions or components if PARTIAL")
    evidence_match: Optional[str] = Field(None, description="Diagnostic evidence matching classification: verbatim, near, or none")
    recovered_by_per_fact: bool = Field(default=False, description="True if recovered via per_fact retry due to list truncation")


class RecallOutput(BaseModel):
    evaluations: List[FactRecallItem] = Field(default_factory=list, description="Per-fact recall items")
    final_value: Optional[float] = Field(None, description="Single committed numerical answer if applicable")


# --- Per-Fact Schemas (Mode: per_fact) ---

class PerFactRecallOutput(BaseModel):
    reasoning: str = Field(..., description="Evaluation reasoning in 40 words or fewer, explaining the verdict.")
    verdict: RecallVerdict = Field(..., description="PRESENT, PARTIAL, ABSENT, or CONTRADICTED")
    evidence: str = Field(default="", description="Verbatim quote from evaluated answer if PRESENT or PARTIAL")
    missing: List[str] = Field(default_factory=list, description="List of missing elements if PARTIAL")
    final_value: Optional[float] = Field(None, description="Committed numerical final answer value or null")


class PerFactCheckOutput(BaseModel):
    reasoning: str = Field(..., description="Evaluation reasoning in 40 words or fewer, explaining the verdict.")
    verdict: FactCheckVerdict = Field(..., description="SUPPORTED, CONTRADICTED, NOT_IN_CONTEXT, or NON_FACTUAL")
    evidence: str = Field(default="", description="Verbatim quote from delivered context if SUPPORTED or CONTRADICTED")


# --- Task T-S: Context Sufficiency for Reference Facts ---

class SufficiencyVerdict(str, Enum):
    SUFFICIENT = "SUFFICIENT"
    PARTIAL = "PARTIAL"
    INSUFFICIENT = "INSUFFICIENT"


class SufficiencyItem(BaseModel):
    fact_index: int = Field(..., description="1-based index of reference fact")
    verdict: SufficiencyVerdict = Field(..., description="Sufficiency verdict in delivered context")
    evidence: str = Field(default="", description="Verbatim quote from delivered context supporting fact")


class SufficiencyOutput(BaseModel):
    evaluations: List[SufficiencyItem] = Field(default_factory=list, description="Per-fact sufficiency items")
