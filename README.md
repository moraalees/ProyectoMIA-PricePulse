# PricePulse AI

**See how your customers will react before you change your price.**

PricePulse AI is an AI agent for early-stage founders of subscription businesses. It reads the founder's **customer database** (SQLite or CSV), simulates how each customer segment will react to a price increase, decrease or restructure, anchored on real churn, tenure, NPS and the reaction to past price changes, then stops at a **mandatory human checkpoint**. Only after the founder reviews and adjusts the assumptions does **deterministic Python code** project revenue, churn and gross profit in three scenarios. A second agent then **drafts** objection responses and an announcement email. The founder makes every decision.

Built for the [AI Agents for Founders Challenge — HETIC 2026](https://ai-agents-founders-hetic-26.devpost.com). It runs only on **free OpenRouter models (`:free`)**.

| | |
|---|---|
| Live app | `[DEPLOYED URL — add after deploying to Streamlit Community Cloud]` |
| Demo video (≤ 3 min) | `[YOUTUBE / VIMEO URL]` |
| Architecture diagram | [`docs/arquitectura.html`](docs/arquitectura.html) |
| Example traces | [`docs/traces/`](docs/traces/) |
| Technical document (Spanish, for the course) | [`docs/documento_tecnico.md`](docs/documento_tecnico.md) |

Team: David Benítez Marín · Jaime Verdugo Serrano · Cristian Morales Canosa

---

## How it works

```
[1 Inputs + DB + interpreter · LLM] ──► [2 Analyst agent · LLM] ──► [3 HUMAN CHECKPOINT] ──► [4a Finance · Python] ──► [4b Strategist agent · LLM]
 service, prices,     reactions, objections,      edit objections,          3 scenarios, churn,        objection responses,
 segments, customer   reasoning that cites the    set retention ranges,     MRR, gross profit,         email draft, rollout tips
 database metrics     data, retention ranges      review proposed           break-even                 (drafts only)
 (Python)                                         objective + new customers
```

0. **Welcome page.** The sidebar (examples, upload, CSV template, restart) is always visible; the main area shows a short welcome page until an example is chosen or a database is imported.
1. **Inputs + customer database.** The founder uploads **any customer export** (CSV with any column names and separator, or SQLite with any tables) or loads one of three fictional examples, each with its own **synthetic database**.
   **Schema reader agent (LLM call #0a, on upload).** Python builds a *profile* of the file: column names, types, empty %, ranges and the most frequent values of category columns. Columns that look personal (names, e-mails, phones, addresses, IBAN…) are flagged and **their values are never included**. The model sees only that profile and decides which column plays each role (monthly fee, sign-up date, churn date or churned status values, segment, plan, annual plans, usage, NPS…) and up to 3 extra columns worth analysing (e.g. churn reason, acquisition channel). Python validates the answer against the data (columns exist, the fee is numeric, dates parse); if it does not hold, or there is no key, synonym rules map the columns instead, with a notice. The result appears in an editable box, **How we read your data**, with one selector per role, the AI's reasons, warnings, and an optional filter ("analyse only plans X and Y"); *Apply and recompute* rebuilds every metric. Files already in the template format skip the AI.
   Python normalises the data in memory and computes per-segment metrics (active customers, monthly churn, tenure, usage, NPS, annual contracts, failed payments, churn and sign-ups after past price changes, and the split of the extra columns, e.g. churn reasons among churned customers) and pre-fills customers, price and segment shares.
   **Data interpreter agent (LLM call #0b, on upload).** It reads those aggregated metrics and drafts the rest of the form, like an example would: service name and value proposition (copied from the optional `business` table when present), a description of each segment in plain words that cites its metrics, a context note, warnings about the data, and a new price **chosen from options computed in Python** (each with expected retention, break-even and revenue change), or none when the data does not support one. The draft is clearly labelled, every field stays editable, fields the founder already wrote are never overwritten, and *Interpret again* generates a new draft.
2. **Analyst agent (LLM call #1).** It receives the inputs **plus the database metrics and a data-based retention estimate per segment**. For each segment it returns the likely reaction, concrete objections, reasoning, the data it relied on, a retention **range** and a confidence level, and it lists the weak assumptions in its own analysis. The output is JSON, validated against a Pydantic schema.
3. **Human checkpoint (mandatory).** The agent stops. Next to each AI range the founder sees the estimate computed from their own data. The founder keeps or discards objections and adds their own, sets pessimistic, expected and optimistic retention with sliders, and reviews the **proposed estimates**: the objective (minimise churn or maximise margin) and the new customers per scenario, both computed in Python from the database with a one-line explanation, both editable. A review box is mandatory, break-even retention is shown at the point of decision, and if every proposal is left untouched the app asks for an extra confirmation.
4. **a. Finance engine (no AI).** `pricepulse/finance.py` computes customers retained and lost, new MRR vs today, absolute and % change, gross profit and break-even for the three scenarios. Each segment uses the **average fee it pays today** (filled from the database, editable), and the price change applies as the same % to every fee, so a real export whose fees vary by plan starts from its real revenue.
   **b. Strategist agent (LLM call #2).** Using only the approved numbers, it drafts a key message and objection responses per segment, an announcement email with `[PLACEHOLDERS]`, and rollout tips. **The app never sends anything or changes any price.**

The founder downloads a **PDF report** of the run. Every run also keeps an internal **JSON trace** (inputs, database metrics, prompts, model, tokens, latency, retries, proposals vs human decisions, results); it is not shown in the UI, and the example traces are in [`docs/traces/`](docs/traces/).

## Try it

### Online (no install)
Open the live app link above, pick an example on the welcome page or in the sidebar (it loads its synthetic database), or upload your own customer export from the sidebar: any CSV or SQLite works, and the CSV template is only a suggestion. The AI mode is set by the server: with an OpenRouter key configured it uses free models; without one, or if every free model fails or takes more than 75 seconds, the app switches to **demo mode**, a clearly labelled rule-based stand-in (no AI) that still uses the database metrics.

### Locally
Requires Python 3.11+ (tested on 3.13).

```bash
git clone [REPO URL]
cd ai-agents-founders
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then paste your free OpenRouter key into .env
streamlit run app.py
```

With [uv](https://docs.astral.sh/uv/): `uv venv --python 3.13 && uv pip install -r requirements.txt && uv run streamlit run app.py`.

### Tests
```bash
pip install -r requirements-dev.txt
pytest
```
The 67 tests cover per-segment fees in the finance engine (computed by hand: when fees vary by plan, today's revenue matches the database and the same % change applies to every fee), the schema reader (no personal values in the profile, prompts or trace; synonym mapping on a fictional export with real-world Spanish columns; churn from a status column; price-band segments; an AI mapping with a missing column is rejected; the welcome page; editing the mapping in the app), the finance engine (values computed by hand), the customer-database metrics (on a hand-built database), CSV import, the data interpreter (the founder's text is never overwritten, `business` facts win, prices come only from Python options, upload flow and fallback), the proposed estimates, the PDF report, the JSON parser, the OpenRouter client (retries, fallback, rate limits, time budget, paid-model refusal, bad key) with a mocked network, and the full UI flow with Streamlit's `AppTest`, including **proof that phase 4 cannot be reached without the human checkpoint** and the automatic fallback to demo mode.

### Regenerate example databases and traces
```bash
python scripts/build_example_dbs.py                # data/fitflow.db, linguabox.db, datanest.db (synthetic, fixed seed)
python scripts/generate_traces.py                  # demo mode, no key
python scripts/generate_traces.py --live --lang en # real :free models
```

## Customer database

SQLite in the repository (not an external API): free, no extra service or key, works on Streamlit Community Cloud, and judges can try it without signing up. Uploaded files are opened **in memory** and never written to disk; only the computed metrics stay in the session.

| Table | Columns |
|---|---|
| `customers` (required) | `customer_id`, `segment`, `plan` (monthly/annual), `monthly_price`, `signup_date`, `churn_date` (empty while active), `monthly_usage`, `support_tickets`, `nps` |
| `payments` (optional) | `customer_id`, `month`, `amount`, `status` (paid/failed) |
| `price_changes` (optional) | `change_date`, `old_price`, `new_price`, `note` |
| `business` (optional, one row) | `service_name`, `value_proposition`, `currency`, `gross_margin_pct`: when present they win over the AI draft |

A CSV upload only needs the `customers` columns (`segment`, `monthly_price` and `signup_date` are mandatory). The three example databases are **synthetic**: fictional customers simulated month by month over 36 months with a fixed seed (`scripts/build_example_dbs.py`).

## Deploy for free (Streamlit Community Cloud)
1. Push this repository to a public GitHub repo (`.env` and `secrets.toml` are git-ignored).
2. On <https://share.streamlit.io> → *Create app* → pick the repo, branch `main`, file `app.py`, Python 3.13.
3. *Advanced settings → Secrets*: paste the content of [`.streamlit/secrets.toml.example`](.streamlit/secrets.toml.example) with your key.
4. Deploy and put the URL at the top of this README.

## Project structure
```
app.py                    Streamlit UI and the 4-stage state machine
pricepulse/
  schemas.py              Pydantic contracts (inputs, agent outputs, HumanDecision)
  prompts.py              Prompts for the analyst and strategist agents
  llm.py                  OpenRouter client: :free only, retries, fallback, JSON validation
  agents.py               Pipeline steps; the checkpoint sits between analyst and finance
  finance.py              Deterministic revenue engine (no AI)
  data.py                 Customer database: SQLite/CSV loading, validation, per-segment metrics
  estimates.py            Data-based proposals: retention, new customers, objective, price options (no AI)
  autofill.py             Merges a draft into the form without overwriting the founder's text
  demo.py                 Fictional examples + rule-based demo mode
  trace.py                Run traces (JSON, internal)
  pdf_report.py           PDF report the founder downloads
  report.py               Markdown report (used for docs/traces)
  i18n.py                 Spanish / English / French UI
tests/                    pytest + AppTest
data/                     Synthetic example databases (SQLite)
scripts/                  Example database builder, trace generator, architecture diagram builder
docs/                     Technical document, diagram, traces, Devpost text, video script, screenshots
```

---

## AI Disclosure Statement

**AI models used at runtime (by the agent)**

| Model | Provider | Role | Plan |
|---|---|---|---|
| `google/gemma-4-31b-it:free` | OpenRouter | Primary model for both agents | Free (`:free`, open weights) |
| `nvidia/nemotron-3.5-super-vl:free` | OpenRouter | Automatic fallback #1 | Free (`:free`) |
| `meta/muse-ember-1.1:free` | OpenRouter | Automatic fallback #2 | Free (`:free`) |

- The list was checked against OpenRouter's public model list on 2026-12-13. Free models change often, so the list can be overridden with `OPENROUTER_MODELS`. The code **refuses any model id that does not end in `:free`** (`pricepulse/llm.py → ensure_free`).
- **Calls per run:** 2 (analyst + strategist), plus 2 when the founder uploads a database outside the template (schema reader + data interpreter; 1 for a template file). If a model returns invalid JSON the client retries it once with the error; a rate-limited model (HTTP 429) is skipped at once; and a 75-second budget caps the wait, after which the app continues in demo mode.
- **Tokens per run (estimate):** prompts are about 1,600 tokens (analyst, including ~800 tokens of database metrics) + 1,000 tokens (strategist), measured from the three examples at ~4 characters per token. Outputs are about 600–900 tokens each. That makes **≈ 4,000–5,000 tokens per complete run**. Reading the columns of an uploaded export adds ≈ 1,900 prompt tokens (the profile of an 18-column, 250,000-row CSV is ≈ 800 tokens) + ≈ 600 output tokens (measured: 5,394 tokens in total on that file, including the reasoning tokens of the free model); interpreting it adds ≈ 1,500 prompt + 300–500 output tokens. The exact `prompt_tokens` and `completion_tokens` for each call appear in the in-app trace. `[TO UPDATE with the figures from a real run's trace]`
- **Demo mode** uses no AI model at all: it is a rule-based stand-in (`pricepulse/demo.py`), and the UI and traces label it as such.
- No paid credits, paid API plans or premium subscriptions are used at runtime.

**AI tools used to build the project**
- **Claude Code** (Anthropic) was used as a coding assistant: it helped write the code, tests and documentation and design the workflow, under the team's review. `[Each member: add any other AI tools you used, e.g. ChatGPT, Copilot]`
- The architecture diagram was generated from the `architecture-diagram` template (Cocoon AI, MIT).

**Third-party components:** Streamlit, Pydantic, httpx, pandas, python-dotenv, fpdf2 (open source). No pre-existing project code was reused.

---

## Time-Saved Report

**Task:** evaluating a price change across customer segments before applying it: listing segments, anticipating objections per segment, building a spreadsheet with scenarios, and drafting the customer communication.

| | Before (manual) | With PricePulse AI |
|---|---|---|
| Describe the segments and the change | ~5 min | ~2 min (form or example) |
| Anticipate objections and reactions per segment | ~15 min | ~30–40 s (agent) |
| Spreadsheet with 3 scenarios (churn, MRR, margin, break-even) | ~15–20 min | instant (Python) |
| Critical review of the assumptions | often skipped | ~3–5 min (mandatory checkpoint) |
| Draft objection responses and an announcement email | ~10–15 min | ~30–40 s (agent) + edits |
| **Total** | **~45–60 min** | **~5–8 min** |

**Estimated saving: 80–90% per price change.** This is a reasoned estimate, not yet a measurement. Protocol to measure it: two team members each handle the same fictional case (e.g. FitFlow), one with a spreadsheet and email client, the other with PricePulse AI. Each is timed from the brief to an approved scenario table plus an email draft.

| Case | Manual (min) | PricePulse (min) | Saving |
|---|---|---|---|
| FitFlow (increase) | `[TO MEASURE]` | `[TO MEASURE]` | |
| LinguaBox (decrease) | `[TO MEASURE]` | `[TO MEASURE]` | |

The time saved goes to the part no agent should do: deciding whether the change is worth it.

---

## Human Judgment

| The agent does | The human decides |
|---|---|
| Drafts the form from the uploaded database (name, value proposition, segment descriptions, a price option) | Whether the draft describes their business: every field is editable, nothing is analysed until they press *Analyse* |
| Reads the value proposition and segments, and suggests reactions and objections | Which objections are real for *their* customers (keep, edit, discard, add) |
| Proposes retention **ranges** with reasoning and a confidence level, anchored on the database | The pessimistic, expected and optimistic retention used in the numbers |
| Lists weak points of its own analysis | Whether to check them with real data before going on |
| Python proposes the objective and new customers from the database, with the reason | Whether to accept or change them |
| Python computes the scenarios from the human's numbers | Whether to apply the price change at all |
| Drafts responses and an email | What to send, to whom, and when (the app sends nothing) |

**Why this design:** an LLM can structure a fuzzy problem fast, but it cannot know a founder's contracts, switching costs or customer relationships, and it is unreliable at arithmetic. The checkpoint is therefore placed **before** any number is computed. The app **asks for critical thinking instead of a click-through**:
- The AI's ranges and the data-based estimate sit next to the founder's sliders.
- Break-even retention is shown at the point of decision.
- The review box is mandatory.
- Leaving every AI estimate and proposal untouched triggers a warning and an extra confirmation.
- Every edit is recorded in the trace (AI suggestion vs human decision).

---

## Responsible AI

- **Data used:** what the founder types plus the customer database they upload. The database is read in memory and never stored; only **aggregated per-segment metrics** (never customer rows) are sent to the model. The examples and their databases are synthetic. We recommend a database without names or emails (the template has none). The text and the aggregated metrics are sent to OpenRouter and the selected free model provider to generate the analysis. Free providers may log prompts under their own terms, so do not enter confidential data.
- **Secrets:** the key comes only from `st.secrets` or `.env` on the server; the UI has no key field. They are never written to traces, logs or the repository.
- **Known limitations:**
  - Retention ranges are **hypotheses**: the data-based estimate assumes a segment reacts to a new change roughly as it did to the last one, and confidence drops when the new change is much larger than any in the history. They are not econometric estimates. The agent is not a substitute for customer interviews, surveys or A/B price tests.
  - The finance model is a one-month snapshot. It does not model timing of churn, annual contracts, refunds, grandfathering, taxes or competitor responses.
  - Free models can be slow, rate-limited or temporarily unavailable. The app skips rate-limited models, caps the wait at 75 seconds and then continues in labelled demo mode.
  - Free models' quality varies, and an output can be valid JSON but shallow. That is why reasoning and evidence are shown and the human must review.
- **Bias and failure cases:**
  - LLMs may overestimate price sensitivity, or stereotype segments based on labels like "students" or "small shops".
  - They can ignore sector-specific switching costs, or invent facts despite instructions.
  - Mitigations: the prompts forbid data that is not in the input and require cited evidence, the model must list its own weak assumptions, the AI's numbers never reach the calculation without human approval, and arithmetic is done in code.
- **Manipulation safeguards:** the strategist prompt forbids fake urgency, false scarcity and manipulative tactics. Drafts are labelled as drafts.

## License
MIT
