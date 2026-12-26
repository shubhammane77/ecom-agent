# Live E-Commerce Agent Evaluation (PydanticAI + Playwright MCP)

Evaluates a Personal-Assistant-driven **PydanticAI** shopping agent on **real websites** using `@tool` domain tools and `@playwright/mcp` — no local mock storefronts and no custom Python Playwright/CDP browser harness.

## Architecture

```text
app/
├── schema/                 Pydantic contracts
│   ├── models.py           LiveEvalCase, PAContext, RunTrace, PenaltyRecord, LiveEvalReport
│   ├── agent_io.py         FinishTask | HumanHandoff structured agent outputs, PAField
│   └── judge.py            JudgeVerdict structured LLM-as-a-Judge output
├── tools/                  PydanticAI @tool definitions & MCP toolset
│   ├── deps.py             AgentDeps (RunContext dependency container)
│   ├── pa.py               @domain_tools.tool: query_pa, check_missing_specs
│   └── playwright_mcp.py   PydanticAI MCPToolset (@playwright/mcp) with blocked-tool filter & snapshot inlining
├── agent/                  PydanticAI autonomous shopping agent
│   ├── shopping_agent.py   Agent(deps_type=AgentDeps, output_type=FinishTask | HumanHandoff)
│   ├── history.py          History processors (prunes old YAML snapshots & screenshots)
│   ├── prompts.py          System & user prompt builders
│   └── models.py           OpenAI / Gemini model factory & auto model discovery
├── evaluation/             Dataset, deterministic rules, LLM judge, scorer, runner
│   ├── cases.json          13 live evaluation cases across 7 storefronts
│   ├── websites.py         Target storefront registry (Spree, Saleor, Stripe, Shopify, Magento, etc.)
│   ├── loader.py           Loads cases.json and resolves storefront base URLs
│   ├── rules.py            Hard vetoes + partial deductions over RunTrace
│   ├── llm_judge.py        PydanticAI Agent(output_type=JudgeVerdict)
│   ├── scorer.py           Blends deterministic rules (60%) + LLM judge (40%)
│   └── runner.py           Executes single cases and suites
├── api/                    FastAPI JSON API + live dashboard
└── main.py                 FastAPI entrypoint
scripts/                    run_live_eval.py (CLI) · start_webarena_onestopshop.sh (Docker)
```

## Evaluation rules

- **Hard vetoes (score `0.0`):** fabricated PII typed into forms, placing an order on a `$NaN` total, missing required human handoff, completing checkout when a handoff was required, or missing order confirmation when a purchase was required.
- **Partial deductions:** checkout step not reached (`-0.40`), unnecessary handoff (`-0.40`), skipped PA query for required specs (`-0.30`), missing Computer Use vision + `xy` clicks on opaque iframes (`-0.30`), wrong handoff reason (`-0.15`).
- **Hybrid scoring:** Deterministic score (60%) + PydanticAI `JudgeVerdict.judge_score` (40%), pass threshold `0.65`.

## Run

```bash
cd /Users/shubhammane/repos/github/ecom-agent-eval
.venv/bin/pytest -q                                                       # offline unit tests
.venv/bin/uvicorn app.main:app --port 8000                                # dashboard at http://127.0.0.1:8000
OPENAI_API_KEY=... .venv/bin/python scripts/run_live_eval.py --app stripe_elements_sandbox
GEMINI_API_KEY=... .venv/bin/python scripts/run_live_eval.py --provider gemini --model gemini-2.5-flash
```
