# Devpost project page (copy into the submission form)

**Project name:** PricePulse AI

**Elevator pitch (≤ 200 chars):**
Simulate how each customer segment reacts to a price change, check the assumptions yourself, then get exact revenue scenarios and a draft announcement. Free models only.

**Built with:** python, streamlit, openrouter, gemma, pydantic, httpx, pandas, echarts

**Links:**
- Try it: `[STREAMLIT CLOUD URL]`
- Code: `[GITHUB URL]`
- Video: `[YOUTUBE / VIMEO URL]`

---

## Inspiration
Changing a price is one of the scariest decisions for an early-stage founder. Get it wrong and the best customers quietly leave. Doing it properly means:
- listing your segments;
- guessing each one's objections;
- building a scenario spreadsheet;
- writing a careful email.

That takes about an hour, so most founders skip it and go with their gut. We wanted an agent that does the tedious part in minutes, but **makes the founder think harder, not less**.

## What it does
1. **Load your customer database and describe the change.** Upload your customer export as it is, CSV or SQLite with your own column names (or pick an example on the welcome page). A **schema reader agent** sees only a profile of the columns (personal columns flagged, their values never sent) and decides which column is the monthly fee, the sign-up date, the churn date or churned status, the segment, the plan and which extra columns are worth analysing; Python checks the answer against the data and you can correct it in **How we read your data**, or analyse only some plans. Python computes churn, tenure, usage, NPS, annual contracts, failed payments and how each segment reacted to past price changes, and pre-fills customers, price and segments. With your own database, a **data interpreter agent** drafts the rest of the form from those metrics: name and value proposition, a plain-language description of each segment that cites its numbers, a context note, data warnings, and a new price **picked from options computed in Python** (or none). It is labelled as a draft, everything stays editable, and it never overwrites what you wrote.
2. **Analyst agent (free LLM).** It gets your inputs **plus those metrics and a data-based retention estimate**. For each segment: likely reaction, objections in the customer's voice, reasoning that **cites your own data**, a retention **range** with a confidence level, and a list of the weak assumptions in its own analysis.
3. **Human checkpoint (mandatory).** The agent stops. You keep or discard objections and add your own, and set pessimistic, expected and optimistic retention with sliders next to the AI's range and the estimate from your data. Python also **proposes** the objective and the new customers per scenario, with a one-line reason; you accept or change them. Break-even retention is shown right there. The validate button stays locked until you confirm you reviewed the reasoning. If you leave every estimate and proposal untouched, the app asks you again.
4. **Deterministic finance (no AI).** Python computes customers lost, new MRR, gross profit and break-even for three scenarios.
5. **Strategist agent (free LLM).** Using only your approved numbers, it drafts objection responses per segment, an announcement email with placeholders, and rollout tips. **It never sends anything or changes a price.**

You download a PDF report of the run. Each run also keeps an internal JSON trace (database metrics, prompts, model, tokens, retries, proposals vs human decisions, results). The UI is available in English, Spanish, and French.

## How we built it
- **Streamlit** app with a 4-stage state machine. Stage 4 can only be reached through a `HumanDecision` object built at the checkpoint, and an automated test proves it.
- **OpenRouter `:free` models** (`google/gemma-4-31b-it:free`, with free fallbacks). A guard in code refuses any model id without `:free`.
- **Pydantic schemas** for every agent output. On invalid JSON, the client sends the validation error back to the model, then falls back to the next free model.
- **Pure-Python finance engine**, unit-tested against values computed by hand.
- **SQLite customer database** inside the project (no external API, no extra key): uploads are read in memory, only aggregated metrics reach the model. Three synthetic example databases are simulated month by month with a fixed seed.
- **Rule-based demo mode**, used automatically when there is no key, when every free model fails, or after a 75-second budget. It is clearly labelled as "no AI".
- 67 tests (pytest + Streamlit `AppTest`), including uploads simulated in the real app.

## Challenges we ran into
- **Free models change.** The models we planned on in our design were no longer free when we built it, so the model list is configurable and checked at runtime.
- **Getting reliable JSON from free models.** Solved with schema-in-prompt, tolerant extraction, validation-error feedback and fallback.
- **Slow, rate-limited free models.** In our tests the primary model sometimes returned HTTP 429 and answers took 30–80 s. A rate-limited model is now skipped at once and the wait is capped at 75 s.
- **Reading any customer export without sending personal data.** A 250,000-row export with names and e-mails had to be understood by a model that may never see them. We send a column profile instead (types, ranges, frequent values of category columns only) and validate the model's mapping in Python; synonym rules take over if it does not fit.
- **Letting the AI fill a form from raw data without inventing numbers.** The interpreter only sees aggregated metrics and chooses among price options that Python computed; a price that is not one of them is discarded, and facts in the optional `business` table always win.
- **Making the AI more accurate without letting it do maths.** The database metrics and a Python-computed estimate are given to the model as facts it must cite, so its ranges are grounded in what each segment actually did after the last price change.
- **Designing a checkpoint that is not a rubber stamp.** Solved by showing AI ranges next to the founder's sliders, showing break-even at the point of decision, and adding friction when nothing is changed.

## Accomplishments that we're proud of
- The LLM never touches the money arithmetic, and every number is reproducible.
- The founder's edits are recorded against the AI's suggestions in the trace.
- It runs end to end at zero cost.

## What we learned
LLMs are great at turning a fuzzy business description into structured hypotheses and drafts. They are not a source of truth. The most valuable design work was deciding **where the human must step in** and what the human needs to see to judge well.

## What's next
- Import real churn history to calibrate the ranges.
- Model the timing of churn and annual contracts.
- Generate a short customer survey to test the riskiest assumption before deciding.

---

## AI Disclosure Statement
- **Runtime models:**
  - `google/gemma-4-31b-it:free` (primary)
  - `nvidia/nemotron-3.5-super-vl:free` and `meta/muse-ember-1.1:free` (automatic fallbacks)

  All are via OpenRouter, on the **free plan (`:free`)**. Their role: the analyst agent (segment reactions, objections, retention ranges) and the strategist agent (drafts). Demo mode uses no model.
- **Calls and tokens per run:** 2 calls, plus 2 when a database is uploaded (schema reader + interpreter) (a few more with retries and fallback, capped at 75 s per agent). ≈ 4,000–5,000 tokens per complete run, about 800 of them for the database metrics (estimate; exact per-call tokens are in each run's trace). `[UPDATE with real trace figures]`
- **AI used to build:** Claude Code (Anthropic) as a coding and documentation assistant, reviewed by the team. `[add any other tools]`
- No paid AI at runtime. No keys in the repo, video or exports.

## Time-Saved Report
| Step | Manual | With PricePulse AI |
|---|---|---|
| Describe segments and the change | ~5 min | ~2 min |
| Objections and reactions per segment | ~15 min | ~40 s |
| 3-scenario spreadsheet + break-even | ~15–20 min | instant |
| Critical review of assumptions | often skipped | ~3–5 min (built in) |
| Objection responses + email draft | ~10–15 min | ~40 s + edits |
| **Total** | **~45–60 min** | **~5–8 min (≈ 80–90% saved)** |

These are estimates. Measured times: `[ADD MEASUREMENTS — see README protocol]`.

## Human Judgment
**The agent:**
- structures the problem;
- suggests reactions, objections and retention ranges, with reasoning and evidence;
- flags its own weak assumptions;
- drafts communication.

**The human:**
- reviews and edits the form the interpreter drafted from their data;
- decides which objections are real;
- sets every retention figure used in the numbers;
- accepts or changes the objective and new customers proposed from their data;
- must confirm the review;
- decides whether to change the price and what to send.

**Why:** only the founder knows their contracts, switching costs and customers, and LLMs are unreliable at arithmetic. So the checkpoint sits **before** any number is computed.

## Responsible AI
- **Data:** what the user types plus the customer database they upload, read in memory and never stored. Only aggregated per-segment metrics (never customer rows) are sent to OpenRouter and the free model's provider. The examples and their databases are synthetic; a database without names or emails is recommended.
- **Limitations:**
  - Hypotheses, not econometric estimates: the data-based estimate assumes a segment reacts roughly as it did to the last change.
  - A one-month snapshot model (no churn timing, contracts or competitor reaction).
  - Free models may be slow or rate-limited.
- **Bias and failure cases:**
  - Possible overestimation of price sensitivity.
  - Stereotyping by segment label.
  - Ignored switching costs and invented facts.
  - Mitigated by cited evidence, self-listed weak assumptions, the mandatory human review and code-only arithmetic.
- **Safeguards:** no fake urgency or manipulative copy in drafts. Drafts are labelled as drafts, and the app never acts externally.

**Architecture diagram:** upload `docs/arquitectura.png` (export it from `docs/arquitectura.html` → `⋯` → PNG).
