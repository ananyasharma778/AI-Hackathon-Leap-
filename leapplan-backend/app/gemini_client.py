import os
import json
import re
import time
from google import genai
from google.genai import types
from dotenv import load_dotenv

load_dotenv()

_client = None

# Model priority list — tries each in order on rate-limit errors
# Only gemini-2.5-flash confirmed working; gemini-2.0-flash and gemini-2.0-flash-lite
# have limit:0 / exhausted quota on free tier.
MODELS = [
    os.getenv("GEMINI_BULK_MODEL", "gemini-2.5-flash"),
    "gemini-2.5-flash",
]
# Deduplicate while preserving order
seen = set()
MODELS = [m for m in MODELS if not (m in seen or seen.add(m))]


def get_client() -> genai.Client:
    global _client
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY not set in environment")
    # Always create a fresh client so key changes take effect without restart
    if _client is None:
        _client = genai.Client(api_key=api_key)
    return _client


def reset_client():
    """Force re-initialise the client (call after changing GEMINI_API_KEY at runtime)."""
    global _client
    _client = None


def generate_text(prompt: str, use_search: bool = False, temperature: float = 0.3, max_tokens: int = 65536) -> str:
    """Generate text using Gemini — tries model list with retry on rate limits."""
    client = get_client()

    last_error = None
    for model in MODELS:
        for attempt in range(4):          # up to 4 attempts per model
            try:
                if use_search:
                    config = types.GenerateContentConfig(
                        temperature=temperature,
                        max_output_tokens=max_tokens,
                        tools=[types.Tool(google_search=types.GoogleSearch())],
                    )
                else:
                    config = types.GenerateContentConfig(
                        temperature=temperature,
                        max_output_tokens=max_tokens,
                    )
                response = client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=config,
                )
                return response.text

            except Exception as e:
                err = str(e)
                last_error = e
                is_rate_limit = "429" in err or "RESOURCE_EXHAUSTED" in err or "quota" in err.lower()
                is_not_found  = "404" in err or "not found" in err.lower()
                # Skip models with limit: 0 (fully exhausted free tier quota)
                is_zero_limit = "limit: 0" in err

                if is_not_found or is_zero_limit:
                    print(f"[gemini] Skipping {model} — not available or zero quota")
                    break                  # try next model immediately
                if is_rate_limit:
                    # Extract retry-after seconds if present
                    wait = 20
                    m = re.search(r'retry in ([\d.]+)', err)
                    if m:
                        wait = min(int(float(m.group(1))) + 2, 65)
                    print(f"[gemini] Rate limit on {model} (attempt {attempt+1}/4), waiting {wait}s...")
                    time.sleep(wait)
                    # After 3 retries on same model, move to next
                    if attempt >= 3:
                        break
                else:
                    raise                  # unexpected error — surface it

    raise RuntimeError(f"All Gemini models exhausted. Last error: {last_error}")


def extract_json(text: str) -> dict:
    """Extract JSON from Gemini response that may contain markdown."""
    try:
        return json.loads(text)
    except Exception:
        pass
    match = re.search(r'```(?:json)?\s*([\s\S]+?)\s*```', text)
    if match:
        try:
            return json.loads(match.group(1))
        except Exception:
            pass
    match = re.search(r'\{[\s\S]+\}', text)
    if match:
        try:
            return json.loads(match.group(0))
        except Exception:
            pass
    return {}
