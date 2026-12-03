import json
from pathlib import Path
from typing import Any, Dict, List

import google.generativeai as genai
from dotenv import dotenv_values

from app.config.settings import settings


_ENV_PATH = Path(__file__).resolve().parent.parent.parent / ".env"

# Ordered fallback list: each model carries its own separate Free Tier RPM/RPD quota
_MODEL_CANDIDATES: List[str] = [
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
]


def _get_active_api_key() -> str:
    """Read the latest GEMINI_API_KEY from backend/.env so key updates apply immediately."""
    if _ENV_PATH.exists():
        env_vals = dotenv_values(str(_ENV_PATH))
        key = (env_vals.get("GEMINI_API_KEY") or "").strip().strip('"').strip("'")
        if key:
            return key
    return (settings.GEMINI_API_KEY or "").strip()


def _parse_json_response(raw_text: str) -> Dict[str, Any]:
    text = (raw_text or "").strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()

    evaluation = json.loads(text)
    scores = [
        evaluation["novelty_score"],
        evaluation["methodology_score"],
        evaluation["feasibility_score"],
        evaluation["clarity_score"],
    ]
    overall_score = sum(scores) / len(scores)
    evaluation["overall_score"] = round(overall_score, 2)
    evaluation["overall_percentage"] = round(overall_score * 10, 2)
    return evaluation


def _summarize_error(exc: Exception) -> str:
    msg = str(exc)
    if "429" in msg or "quota" in msg.lower() or "ResourceExhausted" in msg:
        return "Gemini Free Tier rate/daily quota exceeded across available Flash models. Please wait ~1 minute (or use a new project API key) and click Evaluate Again."
    if "API_KEY_INVALID" in msg or "API key not valid" in msg:
        return "Invalid GEMINI_API_KEY configured in backend/.env. Please verify your API key."
    return f"Gemini Evaluation Failed: {msg[:350]}"


def evaluate_proposal(proposal_text: str) -> Dict[str, Any]:
    api_key = _get_active_api_key()
    if not api_key:
        return {"error": "GEMINI_API_KEY is missing in backend/.env."}

    genai.configure(api_key=api_key)

    trimmed_text = (proposal_text or "")[:5000]
    prompt = f"""
You are an expert university research proposal evaluator.

Evaluate the following research proposal.

Return ONLY valid JSON in this exact structure:

{{
    "summary": "Short summary of the proposal",
    "novelty_score": 0,
    "methodology_score": 0,
    "feasibility_score": 0,
    "clarity_score": 0,
    "strengths": [],
    "weaknesses": [],
    "suggestions": [],
    "overall_recommendation": "..."
}}

Rules:
- All scores must be integers from 0 to 10.
- Do not calculate the overall score.
- Do not add extra fields.
- Return valid JSON only.

Proposal:

{trimmed_text}
"""

    last_error: Exception | None = None
    for model_name in _MODEL_CANDIDATES:
        try:
            model = genai.GenerativeModel(model_name)
            response = model.generate_content(
                prompt,
                request_options={"timeout": 25},
            )
            evaluation = _parse_json_response(response.text)
            evaluation["model_used"] = model_name
            return evaluation
        except Exception as exc:
            last_error = exc
            print(f"Gemini Error ({model_name}):", exc)
            # Only fail fast on invalid API key; otherwise try next fallback model
            if "API_KEY_INVALID" in str(exc) or "API key not valid" in str(exc):
                break

    return {
        "error": _summarize_error(last_error) if last_error else "Gemini Evaluation Failed."
    }
