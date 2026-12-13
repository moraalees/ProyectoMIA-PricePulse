"""Data contracts between the UI, the LLM agents and the finance engine.

Every LLM answer is parsed into these Pydantic models. If the model returns
something that does not fit, validation fails and the client retries or falls
back, instead of showing half-broken output to the founder.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

ChangeType = Literal["increase", "decrease", "restructure"]
Objective = Literal["minimize_churn", "maximize_margin"]
Confidence = Literal["low", "medium", "high"]


# --------------------------------------------------------------------------- #
# Founder input (phase 1)
# --------------------------------------------------------------------------- #
class Segment(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    share_pct: float = Field(ge=0, le=100)
    description: str = Field(default="", max_length=400)
    # Average monthly fee this segment pays today. None = the main current price.
    avg_price: float | None = Field(default=None, gt=0)


class BusinessInput(BaseModel):
    service_name: str = Field(min_length=1, max_length=80)
    value_proposition: str = Field(min_length=10, max_length=1500)
    change_type: ChangeType
    currency: str = Field(default="EUR", min_length=1, max_length=5)
    current_price: float = Field(gt=0)
    new_price: float = Field(gt=0)
    active_customers: int = Field(gt=0)
    gross_margin_pct: float | None = Field(default=None, ge=0, le=100)
    change_notes: str = Field(default="", max_length=800)
    segments: list[Segment] = Field(min_length=1, max_length=5)

    @model_validator(mode="after")
    def _check_consistency(self) -> "BusinessInput":
        total = sum(s.share_pct for s in self.segments)
        if abs(total - 100) > 0.5:
            raise ValueError(f"Segment shares must add up to 100% (now {total:.1f}%).")
        if self.change_type == "increase" and self.new_price <= self.current_price:
            raise ValueError("A price increase needs a new price above the current one.")
        if self.change_type == "decrease" and self.new_price >= self.current_price:
            raise ValueError("A price decrease needs a new price below the current one.")
        return self

    @property
    def price_change_pct(self) -> float:
        return (self.new_price - self.current_price) / self.current_price * 100

    @property
    def current_mrr(self) -> float:
        return sum(self.active_customers * s.share_pct / 100 * self.segment_price(s) for s in self.segments)

    @property
    def price_ratio(self) -> float:
        """New / current price: the same % change is applied to every segment's fee."""
        return self.new_price / self.current_price

    def segment_price(self, seg: "Segment") -> float:
        return seg.avg_price if seg.avg_price else self.current_price

    @property
    def avg_price(self) -> float:
        """Average fee per active customer today (the main price when segments have none)."""
        return self.current_mrr / self.active_customers


# --------------------------------------------------------------------------- #
# Data interpreter output (phase 1, after a database upload)
# --------------------------------------------------------------------------- #
def _cut(limit: int):
    """Trim over-long text instead of failing: free models often overshoot."""

    def inner(v):
        return v.strip()[:limit] if isinstance(v, str) else v

    return inner


class SegmentDescription(BaseModel):
    segment: str
    description: str = Field(min_length=10, max_length=400)

    _trim = field_validator("description", mode="before")(_cut(400))


class DataInterpretation(BaseModel):
    """Draft of the phase-1 form written from the customer database.

    The model writes text and picks one of the price options computed in
    Python (``chosen_change_pct``); it never writes prices or counts itself.
    """

    service_name: str = Field(default="", max_length=80)
    value_proposition: str = Field(default="", max_length=1500)
    change_type: ChangeType | None = None
    chosen_change_pct: float | None = None
    price_reason: str = Field(default="", max_length=600)
    change_notes: str = Field(default="", max_length=800)
    segments: list[SegmentDescription] = Field(min_length=1)
    data_warnings: list[str] = Field(default_factory=list, max_length=5)

    _trim_name = field_validator("service_name", mode="before")(_cut(80))
    _trim_value = field_validator("value_proposition", mode="before")(_cut(1500))
    _trim_reason = field_validator("price_reason", mode="before")(_cut(600))
    _trim_notes = field_validator("change_notes", mode="before")(_cut(800))

    @field_validator("data_warnings", mode="before")
    @classmethod
    def _few_warnings(cls, v):
        return [str(w).strip() for w in v if str(w).strip()][:5] if isinstance(v, list) else v


# --------------------------------------------------------------------------- #
# Analyst agent output (phase 2)
# --------------------------------------------------------------------------- #
class SegmentAnalysis(BaseModel):
    segment: str
    likely_reaction: str = Field(min_length=3)
    objections: list[str] = Field(min_length=1, max_length=6)
    reasoning: str = Field(min_length=10)
    evidence_from_input: list[str] = Field(
        default_factory=list,
        description="Facts from the founder's input that justify the reaction.",
    )
    retention_low: float = Field(ge=0, le=100)
    retention_high: float = Field(ge=0, le=100)
    confidence: Confidence = "medium"

    @field_validator("objections")
    @classmethod
    def _strip_objections(cls, v: list[str]) -> list[str]:
        cleaned = [o.strip() for o in v if o and o.strip()]
        if not cleaned:
            raise ValueError("At least one non-empty objection is required.")
        return cleaned

    @model_validator(mode="after")
    def _order_range(self) -> "SegmentAnalysis":
        if self.retention_low > self.retention_high:
            self.retention_low, self.retention_high = self.retention_high, self.retention_low
        return self


class AnalysisResult(BaseModel):
    segments: list[SegmentAnalysis] = Field(min_length=1)
    assumptions_to_verify: list[str] = Field(
        default_factory=list,
        description="Weak points of the analysis the founder should check with real data.",
    )
    overall_risk: str = ""


# --------------------------------------------------------------------------- #
# Human checkpoint (phase 3)
# --------------------------------------------------------------------------- #
class SegmentDecision(BaseModel):
    """What the founder approved for one segment. Values are percentages."""

    segment: str
    share_pct: float
    pessimistic: float = Field(ge=0, le=100)
    expected: float = Field(ge=0, le=100)
    optimistic: float = Field(ge=0, le=100)
    kept_objections: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _ordered(self) -> "SegmentDecision":
        if not (self.pessimistic <= self.expected <= self.optimistic):
            raise ValueError(
                f"{self.segment}: pessimistic ≤ expected ≤ optimistic is required."
            )
        return self


class HumanDecision(BaseModel):
    segments: list[SegmentDecision]
    objective: Objective
    # Extra customers won thanks to the change, as % of today's base, per scenario.
    acquisition_pct: dict[str, float] = Field(
        default_factory=lambda: {"pessimistic": 0.0, "expected": 0.0, "optimistic": 0.0}
    )
    founder_notes: str = ""
    edited_vs_ai: bool = False


# --------------------------------------------------------------------------- #
# Strategist agent output (phase 4)
# --------------------------------------------------------------------------- #
class ObjectionResponse(BaseModel):
    objection: str
    response: str


class SegmentMessaging(BaseModel):
    segment: str
    key_message: str
    objection_responses: list[ObjectionResponse] = Field(default_factory=list)


class StrategyResult(BaseModel):
    segment_messaging: list[SegmentMessaging] = Field(min_length=1)
    email_subject: str = Field(min_length=3)
    email_body: str = Field(min_length=40)
    rollout_tips: list[str] = Field(default_factory=list)
