"""Build docs/arquitectura.html (architecture diagram) from the architecture-diagram skill template."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / ".claude/skills/architecture-diagram/resources/template.html"

FE = ("rgba(8, 51, 68, 0.4)", "#22d3ee")
BE = ("rgba(6, 78, 59, 0.4)", "#34d399")
DB = ("rgba(76, 29, 149, 0.4)", "#a78bfa")
CL = ("rgba(120, 53, 15, 0.3)", "#fbbf24")
SEC = ("rgba(136, 19, 55, 0.4)", "#fb7185")
EXT = ("rgba(30, 41, 59, 0.5)", "#94a3b8")


def box(x, y, w, h, col, title, *subs, accent=None, dash=None, tsize=11):
    fill, stroke = col
    cx = x + w / 2
    d = f' stroke-dasharray="{dash}"' if dash else ""
    out = [
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="#0f172a"/>',
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="1.5"{d}/>',
        f'<text x="{cx}" y="{y + 20}" fill="white" font-size="{tsize}" font-weight="600" text-anchor="middle">{title}</text>',
    ]
    yy = y + 36
    for s in subs:
        out.append(f'<text x="{cx}" y="{yy}" fill="#94a3b8" font-size="8.5" text-anchor="middle">{s}</text>')
        yy += 13
    if accent:
        out.append(f'<text x="{cx}" y="{y + h - 8}" fill="{stroke}" font-size="7.5" text-anchor="middle">{accent}</text>')
    return "\n".join(out)


def arrow(pts, color, label=None, lx=None, ly=None, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    path = "M " + " L ".join(f"{x} {y}" for x, y in pts)
    s = f'<path d="{path}" fill="none" stroke="{color}" stroke-width="1.5"{d} marker-end="url(#arrowhead)"/>'
    if label:
        s += f'\n<text x="{lx}" y="{ly}" fill="#94a3b8" font-size="8" text-anchor="middle">{label}</text>'
    return s


ARROWS = [
    arrow([(140, 125), (198, 125)], "#22d3ee", "form", 169, 118),
    arrow([(140, 225), (198, 160)], "#a78bfa", "upload", 158, 188),
    arrow([(380, 125), (418, 125)], "#22d3ee"),
    arrow([(600, 112), (918, 112)], "#34d399", "prompt 1 · JSON schema", 760, 105),
    arrow([(918, 140), (602, 140)], "#34d399", "validated JSON (retry / fallback)", 760, 153),
    arrow([(600, 166), (648, 195)], "#94a3b8", dash="4,3"),
    arrow([(510, 170), (510, 248)], "#fb7185", "AI hypotheses: objections, reasoning, ranges", 510, 212),
    arrow([(510, 372), (510, 438)], "#fb7185", "HumanDecision (only way forward)", 510, 408),
    arrow([(600, 480), (648, 480)], "#34d399"),
    arrow([(830, 465), (1000, 465), (1000, 182)], "#34d399", "prompt 2 (approved numbers)", 915, 458),
    arrow([(740, 520), (740, 575), (85, 575), (85, 522)], "#fb7185",
          "drafts only · the founder edits, decides and sends outside the app", 420, 590),
    arrow([(420, 300), (382, 300)], "#a78bfa", dash="3,3"),
    arrow([(420, 480), (382, 480)], "#22d3ee"),
    arrow([(1000, 280), (1000, 184)], "#fb7185", dash="3,3"),
]

COMPONENTS = [
    box(30, 95, 110, 60, EXT, "Founder", "browser · ES / EN"),
    box(30, 200, 110, 90, DB, "Customer DB", "any CSV / SQLite", "examples: synthetic", "PII never sent", accent="read in memory"),
    box(30, 450, 110, 70, SEC, "Founder decision", "apply the price?", "send the email?", accent="human only"),
    box(200, 80, 180, 90, FE, "1 · Inputs + data", "data.py: per-segment metrics", "0a schema reader (profile only)", "0b interpreter: form draft", accent="LLM calls #0a/#0b · Pydantic"),
    box(420, 80, 180, 90, BE, "2 · Analyst agent", "grounded on DB metrics", "reactions, objections,", "ranges · estimates.py", accent="LLM call #1"),
    box(650, 182, 180, 52, EXT, "Demo mode", "no key, failure or > 75 s", dash="4,3"),
    box(420, 250, 180, 122, SEC, "3 · HUMAN CHECKPOINT", "discard / add objections", "retention sliders",
        "proposed objective + new", "customers · review box", accent="the agent stops here", tsize=11.5),
    box(200, 250, 180, 90, DB, "trace.py (internal)", "DB metrics, prompts, models,", "tokens, retries, proposals", "vs human edits, results"),
    box(420, 440, 180, 80, BE, "4a · finance.py", "pure Python, no AI", "3 scenarios + break-even", accent="deterministic, unit-tested"),
    box(650, 440, 180, 80, BE, "4b · Strategist agent", "objection responses,", "email draft, rollout tips", accent="LLM call #2"),
    box(200, 440, 180, 80, FE, "Export", "PDF report", "(trace not shown in the UI)"),
    box(920, 80, 160, 102, CL, "OpenRouter API", ":free models only", "gemma-4-31b-it:free", "→ fallbacks :free", accent="paid ids refused in code"),
    box(920, 282, 160, 62, SEC, "API key", "st.secrets / .env", "server only, no UI field", accent="never logged"),
]

BOUNDARY = """<rect x="170" y="40" width="690" height="565" rx="12" fill="rgba(251, 191, 36, 0.04)" stroke="#fbbf24" stroke-width="1" stroke-dasharray="8,4"/>
<text x="182" y="58" fill="#fbbf24" font-size="10" font-weight="600">Streamlit app · Streamlit Community Cloud (free) · uploads never stored</text>"""

LEGEND_ITEMS = [(FE, "Interface"), (BE, "Agent / engine"), (SEC, "Human / security"), (DB, "Data / trace"), (CL, "Free model API"), (EXT, "External / fallback")]

CARDS = """
    <div class="cards">
      <div class="card"><div class="card-header"><div class="card-dot emerald"></div><h3>NLP does (2-3 free LLM calls)</h3></div>
        <ul><li>• Drafts the form from an uploaded database (text + a Python price option)</li><li>• Reads the value proposition, segments and customer-database metrics</li><li>• Predicts reactions and objections per segment, citing the data</li><li>• Proposes retention ranges and flags its own weak assumptions</li><li>• Drafts objection responses and an announcement email</li></ul></div>
      <div class="card"><div class="card-header"><div class="card-dot rose"></div><h3>The human decides (mandatory gate)</h3></div>
        <ul><li>• Reviews and edits the drafted form</li><li>• Keeps, discards or adds objections</li><li>• Sets pessimistic / expected / optimistic retention</li><li>• Accepts or changes the objective and new customers proposed from the data</li><li>• Applies the price and sends emails outside the app</li></ul></div>
      <div class="card"><div class="card-header"><div class="card-dot violet"></div><h3>Reliability</h3></div>
        <ul><li>• All money and data metrics in Python, unit-tested by hand</li><li>• JSON schema validation, retry with error feedback, model fallback</li><li>• Automatic demo mode: no key, all models failing or over 75 s</li><li>• Full JSON trace of every run; keys never stored</li></ul></div>
    </div>

"""


def main() -> None:
    tpl = TEMPLATE.read_text(encoding="utf-8")
    start = tpl.index("    <!-- Main Diagram -->")
    end = tpl.index("    <!-- Footer -->")
    legend = ['<text x="170" y="635" fill="white" font-size="10" font-weight="600">Legend</text>']
    x = 230
    for (fill, stroke), name in LEGEND_ITEMS:
        legend.append(
            f'<rect x="{x}" y="626" width="16" height="10" rx="2" fill="{fill}" stroke="{stroke}" stroke-width="1"/>'
            f'<text x="{x + 22}" y="634" fill="#94a3b8" font-size="8">{name}</text>'
        )
        x += 125
    nl = "\n        "
    svg = f"""    <!-- Main Diagram -->
    <div class="diagram-container">
      <svg viewBox="0 0 1100 655" role="img" aria-label="PricePulse AI architecture">
        <defs>
          <marker id="arrowhead" markerWidth="10" markerHeight="7" refX="9" refY="3.5" orient="auto">
            <polygon points="0 0, 10 3.5, 0 7" fill="#64748b" />
          </marker>
          <pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse">
            <path d="M 40 0 L 0 0 0 40" fill="none" stroke="#1e293b" stroke-width="0.5"/>
          </pattern>
        </defs>
        <rect width="100%" height="100%" fill="url(#grid)" />
        {BOUNDARY}
        {nl.join(ARROWS)}
        {nl.join(COMPONENTS)}
        {nl.join(legend)}
      </svg>
    </div>
{CARDS}"""
    html = tpl[:start] + svg + tpl[end:]
    html = html.replace("[PROJECT NAME] Architecture Diagram", "PricePulse AI · Architecture")
    html = html.replace("[PROJECT NAME] Architecture", "PricePulse AI · Architecture")
    html = html.replace("[Subtitle description]", "NLP agents + mandatory human checkpoint + deterministic Python finance")
    html = html.replace(
        "[Project Name] • [Additional metadata]",
        "PricePulse AI • AI Agents for Founders Challenge · HETIC 2026 • "
        "David Benítez Marín · Jaime Verdugo Serrano · Cristian Morales Canosa",
    )
    out = ROOT / "docs" / "arquitectura.html"
    out.write_text(html, encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
