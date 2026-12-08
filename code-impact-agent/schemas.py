from __future__ import annotations

from typing import List, Literal, Optional
from pydantic import BaseModel, Field


class RiskBreakdown(BaseModel):
    blast_radius: int = Field(..., ge=0, le=40, description="0-40 points: downstream module interconnections")
    contract_api_stability: int = Field(..., ge=0, le=25, description="0-25 points: signature/return/exception/API changes")
    logic_state_complexity: int = Field(..., ge=0, le=20, description="0-20 points: auth, payments, concurrency, state complexity")
    test_coverage_gap: int = Field(..., ge=0, le=15, description="0-15 points: missing corresponding test updates")


class SymbolChange(BaseModel):
    file_path: str
    language: str
    symbol_name: str
    change_type: Literal["modified", "added", "removed", "signature_changed"]
    existing_signature: Optional[str] = None
    modified_signature: Optional[str] = None
    diff_summary: str


class ImpactedModule(BaseModel):
    caller_file: str
    language: str
    referenced_symbol: str
    line_number: int
    line_preview: str
    impact_reason: str


class ImpactReport(BaseModel):
    overall_risk_score: int = Field(..., ge=0, le=100)
    risk_level: Literal["LOW RISK", "MEDIUM RISK", "HIGH RISK", "CRITICAL RISK"]
    threshold_reached: bool
    summary: str
    breakdown: RiskBreakdown
    changed_symbols: List[SymbolChange]
    impacted_modules: List[ImpactedModule]
    recommended_actions: List[str]
    analysis_mode: Literal["static+ai", "static-heuristic"]
