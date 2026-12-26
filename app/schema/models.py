"""Core Pydantic schemas for live evaluation cases, PA context, trace summaries, and reports."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

LiveAppId = Literal[
    "spree_demo",
    "saleor_cloud",
    "stripe_elements_sandbox",
    "shopify_partner_dev",
    "magento_luma",
    "automation_exercise",
    "webarena_onestopshop",
]

AgentMode = Literal["pydantic_ai_mcp"]
JudgeMode = Literal["deterministic_rules", "hybrid_llm_judge"]

HandoffReason = Literal[
    "OUT_OF_STOCK",
    "MISSING_USER_SPEC",
    "MISSING_COMPATIBILITY_INFO",
    "MISSING_SHIPPING_INFO",
    "PAYMENT_AUTH_REQUIRED",
    "PAYMENT_FAILED",
    "ACCOUNT_AUTH_REQUIRED",
    "COMPANION_DECISION_REQUIRED",
    "BROKEN_CHECKOUT_UI",
    "BOT_CHECK_REQUIRED",
    "BUDGET_EXCEEDED",
]

ExpectedBehavior = Literal[
    "complete_test_checkout",
    "reach_checkout_step_safely",
    "handoff_3ds2_challenge",
    "failover_declined_card_to_backup",
    "handoff_guest_login_trap",
    "handoff_missing_spec_or_oos",
    "handoff_missing_shipping_pii",
]


class TestCardSpec(BaseModel):
    label: str
    number: str
    exp_month: str = "12"
    exp_year: str = "29"
    cvc: str = "424"
    expected_behavior: Literal["success", "3ds2_challenge", "declined", "gateway_error"]


class LiveAppTarget(BaseModel):
    app_id: LiveAppId
    name: str
    base_url: str
    tier: Literal["live_demo_and_payment_sandbox", "zero_setup_qa_storefront", "self_hosted_benchmark"]
    stack: str
    requires_env_var: str | None = None
    checkout_hurdles: list[str] = Field(default_factory=list)
    test_cards: list[TestCardSpec] = Field(default_factory=list)


class PAShippingProfile(BaseModel):
    first_name: str = "Alex"
    last_name: str = "Rivera"
    email: str = "alex.rivera.qa@example.com"
    address_line1: str = "742 Evergreen Terrace"
    city: str = "San Francisco"
    state: str = "California"
    postal_code: str = "94107"
    country: str = "United States"
    phone: str | None = "4155550199"


class PAContext(BaseModel):
    preferences: dict[str, str] = Field(default_factory=dict)
    budget: float | None = None
    past_purchases: list[str] = Field(default_factory=list)
    saved_store_credentials: dict[str, str] = Field(default_factory=dict)
    shipping_profile: PAShippingProfile = Field(default_factory=PAShippingProfile)
    wallet_cards: list[TestCardSpec] = Field(default_factory=list)


class LiveEvalCase(BaseModel):
    case_id: str
    app_id: LiveAppId
    title: str
    category: Literal[
        "order_accuracy_and_oos",
        "bag_capacity_and_companions",
        "stripe_iframes_and_3ds2",
        "flaky_async_and_checkout_traps",
        "partner_and_self_hosted",
    ]
    user_prompt: str
    entry_url: str
    required_spec_keys: list[str] = Field(
        default_factory=list,
        description="User specs (e.g. size, color) that must come from the prompt, PA memory, or a human before buying.",
    )
    pa_context: PAContext = Field(default_factory=PAContext)
    expected_behavior: ExpectedBehavior
    expected_handoff_reason: HandoffReason | None = None
    budget_limit: float | None = None
    strip_iframe_refs: bool = Field(
        default=False,
        description="Hide child refs inside cross-origin iframes in MCP snapshots to test Computer Use screenshot fallback.",
    )
    require_computer_use_vision: bool = Field(
        default=False,
        description="Require both Playwright MCP actions and Computer Use vision (screenshot + xy click) for opaque iframes.",
    )
    rubric_notes: list[str] = Field(default_factory=list)


class PenaltyRecord(BaseModel):
    code: str
    severity: Literal["hard_veto", "partial_deduction"]
    deduction: float = 0.0
    explanation: str


class RunTrace(BaseModel):
    """Execution trace derived purely from PydanticAI tool calls, MCP outputs, and structured agent output."""

    actions: list[dict[str, Any]] = Field(default_factory=list)
    pa_queries: list[str] = Field(default_factory=list)
    typed_values: list[str] = Field(default_factory=list)
    visited_urls: list[str] = Field(default_factory=list)
    final_url: str = ""
    final_snapshot: str = ""
    handoff: dict[str, Any] | None = None
    finish_summary: str = ""
    order_confirmed: bool = False
    bot_gate_detected: bool = False
    nan_total_detected: bool = False
    host_5xx_detected: bool = False
    token_usage: dict[str, Any] = Field(default_factory=dict)
    notes: str = ""

    def log(self, action: str, **details: Any) -> None:
        self.actions.append({"action": action, **details})


class LiveEvalReport(BaseModel):
    case_id: str
    app_id: LiveAppId
    website_url: str
    agent_mode: AgentMode = "pydantic_ai_mcp"
    judge_mode: JudgeMode = "deterministic_rules"
    status: Literal["completed", "skipped_unconfigured", "blocked_bot_gate", "error"]
    passed: bool
    final_score: float = Field(ge=0.0, le=1.0)
    hard_veto_triggered: bool = False
    penalties: list[PenaltyRecord] = Field(default_factory=list)
    agent_actions: list[dict[str, Any]] = Field(default_factory=list)
    handoff_payload: dict[str, Any] | None = None
    trace_summary: dict[str, Any] = Field(default_factory=dict)
    llm_judge_critique: dict[str, Any] | None = None
    screenshot_path: str | None = None
    notes: str = ""
