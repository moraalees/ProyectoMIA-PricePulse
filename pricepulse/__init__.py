"""PricePulse AI: simulate customer reactions and revenue impact before a price change.

Layers (kept apart on purpose):
- ``llm`` + ``prompts``: natural-language analysis and drafting (OpenRouter ``:free`` models).
- ``finance``: deterministic arithmetic. The LLM never computes money.
- ``trace``: a full, downloadable record of every run, including human edits.
"""

__version__ = "1.0.0"
