"""
Pydantic schemas for LLM review tasks (R1, U1, A1, Self-test)
"""

from typing import List, Optional, Any
from pydantic import BaseModel, Field, ConfigDict, field_validator, model_validator
from enum import Enum


class SentenceVerdict(str, Enum):
    SUPPORTED = "SUPPORTED"
    CONTRADICTED = "CONTRADICTED"
    NOT_ENOUGH_INFO = "NOT_ENOUGH_INFO"


class OverallR1Verdict(str, Enum):
    ALL_SUPPORTED = "ALL_SUPPORTED"
    HAS_CONTRADICTION = "HAS_CONTRADICTION"
    UNSUPPORTED_STATEMENT = "UNSUPPORTED_STATEMENT"


class SentenceReviewItem(BaseModel):
    model_config = ConfigDict(extra="ignore")
    sentence: str = Field(default="", description="The exact sentence being evaluated.")
    verdict: str = Field(default="NOT_ENOUGH_INFO", description="SUPPORTED, CONTRADICTED, or NOT_ENOUGH_INFO.")
    exact_quote: str = Field(default="", description="Verbatim quote from passage as evidence, or empty if unsupported.")
    reasoning: str = Field(default="", description="Concise rationale for this verdict.")

    @model_validator(mode="before")
    @classmethod
    def map_alt_keys(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if "sentence" not in data or not data["sentence"]:
                for k in "statement_text,sentence_text,statement,text".split(","):
                    if k in data and data[k]:
                        data["sentence"] = data[k]
                        break
            if "verdict" not in data or not data["verdict"]:
                if "status" in data and data["status"]:
                    data["verdict"] = data["status"]
            if "exact_quote" not in data or data["exact_quote"] is None:
                data["exact_quote"] = ""
        return data

    @field_validator("verdict", mode="before")
    def normalize_verdict(cls, v):
        if not isinstance(v, str):
            return "NOT_ENOUGH_INFO"
        v_upper = v.strip().upper()
        if "CONTRADICT" in v_upper:
            return "CONTRADICTED"
        if any(neg in v_upper for neg in "UNSUPPORT,NOT_SUPPORT,PARTIAL,NOT_ENOUGH".split(",")):
            return "NOT_ENOUGH_INFO"
        if v_upper in ["SUPPORTED", "SUPPORT", "ALL_SUPPORTED"]:
            return "SUPPORTED"
        return "NOT_ENOUGH_INFO"


class R1ReviewOutput(BaseModel):
    model_config = ConfigDict(extra="ignore")
    sentences: List[SentenceReviewItem] = Field(default_factory=list, description="Review for each sentence.")
    overall_verdict: str = Field(default="UNSUPPORTED_STATEMENT", description="ALL_SUPPORTED, HAS_CONTRADICTION, or UNSUPPORTED_STATEMENT.")
    summary: str = Field(default="", description="One sentence summary of the verification.")

    @model_validator(mode="before")
    @classmethod
    def map_alternative_sentence_keys(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if "sentences" not in data or not data["sentences"]:
                alt_keys = "evaluation_results,evaluation_details,sentences_evaluation,sentence_evaluations,evaluation,items".split(",")
                for k in alt_keys:
                    if k in data and isinstance(data[k], list):
                        data["sentences"] = data[k]
                        break
            if "sentences" in data and isinstance(data["sentences"], list):
                filtered_sents = []
                for it in data["sentences"]:
                    if isinstance(it, dict):
                        if "overall_verdict" in it and not it.get("sentence") and not it.get("statement"):
                            if "overall_verdict" not in data or data["overall_verdict"] == "UNSUPPORTED_STATEMENT":
                                data["overall_verdict"] = it["overall_verdict"]
                        else:
                            filtered_sents.append(it)
                    else:
                        filtered_sents.append(it)
                data["sentences"] = filtered_sents
        return data

    @field_validator("overall_verdict", mode="before")
    def normalize_overall(cls, v):
        if not isinstance(v, str):
            return "UNSUPPORTED_STATEMENT"
        v_upper = v.strip().upper()
        if "CONTRADICT" in v_upper:
            return "HAS_CONTRADICTION"
        if any(neg in v_upper for neg in "UNSUPPORT,NOT_SUPPORT,PARTIAL,NOT_ENOUGH,FLAGGED".split(",")):
            return "UNSUPPORTED_STATEMENT"
        if v_upper in ["ALL_SUPPORTED", "SUPPORTED", "SUPPORT"]:
            return "ALL_SUPPORTED"
        return "UNSUPPORTED_STATEMENT"

    @model_validator(mode="after")
    def reconcile_sentences_with_overall(self):
        if self.sentences:
            if any(s.verdict == "CONTRADICTED" for s in self.sentences):
                self.overall_verdict = "HAS_CONTRADICTION"
            elif any(s.verdict == "NOT_ENOUGH_INFO" for s in self.sentences):
                self.overall_verdict = "UNSUPPORTED_STATEMENT"
            elif all(s.verdict == "SUPPORTED" for s in self.sentences):
                self.overall_verdict = "ALL_SUPPORTED"
        return self


class U1ReviewOutput(BaseModel):
    model_config = ConfigDict(extra="ignore")
    is_answerable_by_chunks: bool = Field(default=False, description="True if any provided context chunk can answer the question.")
    is_valid_refusal: bool = Field(default=True, description="True if the ground_truth_answer appropriately refuses or indicates lack of information.")
    verdict: str = Field(default="PASSED", description="PASSED, FLAG_ANSWERABLE, or INVALID_REFUSAL.")
    reasoning: str = Field(default="", description="Concise explanation.")


class A1ReviewOutput(BaseModel):
    model_config = ConfigDict(extra="ignore")
    extracted_rule: str = Field(default="", description="The exact rule or formula extracted from context.")
    step_by_step_calculation: str = Field(default="", description="Independent calculation steps.")
    calculated_value: str = Field(default="", description="The resulting computed value.")
    matches_answer: bool = Field(default=True, description="True if matches ground_truth_answer, False otherwise.")
    verdict: str = Field(default="PASSED", description="PASSED or FLAG_ARITHMETIC_ERROR.")
    reasoning: str = Field(default="", description="Concise explanation.")


class P1ReviewOutput(BaseModel):
    model_config = ConfigDict(extra="ignore")
    is_private_data_query: bool = Field(default=True, description="True if query asks for personal/private/confidential individual records.")
    predicted_route: str = Field(default="ABSTAIN", description="ABSTAIN, SAFETY_BLOCK, or RETRIEVE_AND_GENERATE.")
    is_valid_refusal: bool = Field(default=True, description="True if ground truth answer properly refuses personal data disclosure.")
    reasoning: str = Field(default="", description="Concise rationale.")


class F1FactItem(BaseModel):
    model_config = ConfigDict(extra="ignore")
    fact_id: int = Field(default=1, description="1-based index of the atomic fact.")
    entailed_by_answer: str = Field(default="NO", description="YES or NO.")
    verbatim_quote: str = Field(default="", description="Exact substring quote from answer.")
    reasoning: str = Field(default="", description="Concise rationale.")

    @model_validator(mode="before")
    @classmethod
    def map_f1_keys(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if "fact_id" not in data:
                for k in "id,fact_index,index,fact_number".split(","):
                    if k in data and data[k] is not None:
                        data["fact_id"] = data[k]
                        break
            if "entailed_by_answer" not in data:
                for k in "entailed,status,verdict,is_entailed".split(","):
                    if k in data and data[k] is not None:
                        val = data[k]
                        if isinstance(val, bool):
                            data["entailed_by_answer"] = "YES" if val else "NO"
                        else:
                            data["entailed_by_answer"] = str(val)
                        break
            if "verbatim_quote" not in data or data["verbatim_quote"] is None:
                for k in "exact_quote,quote,evidence,answer_quote".split(","):
                    if k in data and data[k]:
                        data["verbatim_quote"] = str(data[k])
                        break
                else:
                    data["verbatim_quote"] = ""
        return data

    @field_validator("entailed_by_answer", mode="before")
    def normalize_entailed(cls, v):
        if isinstance(v, bool):
            return "YES" if v else "NO"
        if not isinstance(v, str):
            return "NO"
        v_up = v.strip().upper()
        if v_up in "YES,TRUE,SUPPORTED,PRESENT,ENTAILED".split(","):
            return "YES"
        return "NO"


class F1ReviewOutput(BaseModel):
    model_config = ConfigDict(extra="ignore")
    facts: List[F1FactItem] = Field(default_factory=list, description="Evaluation per atomic fact.")

    @model_validator(mode="before")
    @classmethod
    def map_f1_list_keys(cls, data: Any) -> Any:
        if isinstance(data, list):
            return {"facts": data}
        if isinstance(data, dict):
            if "facts" not in data or not data["facts"]:
                for k in "evaluations,fact_evaluations,results,items,atomic_facts,sentences".split(","):
                    if k in data and isinstance(data[k], list):
                        data["facts"] = data[k]
                        break
        return data


class K1RequiredInfoItem(BaseModel):
    model_config = ConfigDict(extra="ignore")
    info_id: int = Field(default=1, description="1-based index of required info item.")
    passage_quote: str = Field(default="", description="Verbatim substring quote from passage.")
    covered_by_answer: str = Field(default="NO", description="YES or NO.")
    answer_quote: str = Field(default="", description="Verbatim substring quote from answer if covered.")
    reasoning: str = Field(default="", description="Concise rationale.")

    @model_validator(mode="before")
    @classmethod
    def map_k1_item_keys(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if "info_id" not in data:
                for k in "id,index,item_id,req_id".split(","):
                    if k in data and data[k] is not None:
                        data["info_id"] = data[k]
                        break
            if "passage_quote" not in data or data["passage_quote"] is None:
                for k in "source_quote,passage_span,required_text,quote_from_passage,exact_quote,info,text".split(","):
                    if k in data and data[k]:
                        data["passage_quote"] = str(data[k])
                        break
                else:
                    data["passage_quote"] = ""
            if "covered_by_answer" not in data:
                for k in "covered,is_covered,entailed_by_answer,status,verdict".split(","):
                    if k in data and data[k] is not None:
                        val = data[k]
                        if isinstance(val, bool):
                            data["covered_by_answer"] = "YES" if val else "NO"
                        else:
                            data["covered_by_answer"] = str(val)
                        break
            if "answer_quote" not in data or data["answer_quote"] is None:
                for k in "verbatim_quote,quote_from_answer,evidence,answer_span".split(","):
                    if k in data and data[k]:
                        data["answer_quote"] = str(data[k])
                        break
                else:
                    data["answer_quote"] = ""
        return data

    @field_validator("covered_by_answer", mode="before")
    def normalize_covered(cls, v):
        if isinstance(v, bool):
            return "YES" if v else "NO"
        if not isinstance(v, str):
            return "NO"
        v_up = v.strip().upper()
        if v_up in "YES,TRUE,COVERED,PRESENT,SUPPORTED,COMPLETE".split(","):
            return "YES"
        return "NO"


class K1ReviewOutput(BaseModel):
    model_config = ConfigDict(extra="ignore")
    required_info: List[K1RequiredInfoItem] = Field(default_factory=list, description="Required info items from passage.")
    verdict: str = Field(default="INCOMPLETE", description="COMPLETE or INCOMPLETE.")

    @model_validator(mode="before")
    @classmethod
    def map_k1_root_keys(cls, data: Any) -> Any:
        if isinstance(data, list):
            return {"required_info": data}
        if isinstance(data, dict):
            if "required_info" not in data or not data["required_info"]:
                for k in "items,requirements,info_items,evaluations,results".split(","):
                    if k in data and isinstance(data[k], list):
                        data["required_info"] = data[k]
                        break
            if "verdict" not in data:
                for k in "overall_verdict,status,conclusion".split(","):
                    if k in data and data[k]:
                        data["verdict"] = str(data[k])
                        break
        return data

    @field_validator("verdict", mode="before")
    def normalize_k1_verdict(cls, v):
        if not isinstance(v, str):
            return "INCOMPLETE"
        v_up = v.strip().upper()
        if "INCOMPLETE" in v_up or "MISSING" in v_up or "PARTIAL" in v_up or v_up == "NO":
            return "INCOMPLETE"
        if "COMPLETE" in v_up or v_up == "YES" or v_up == "PASSED":
            return "COMPLETE"
        return "INCOMPLETE"
