"""sefaAI integration: auto-wire the Sefa filter or logger into a user's EA.

The API key never reaches the browser. The web app posts the EA source to
/api/runs/{run_id}/modify-ea (filter) or /api/wire-logger (logger), which call
the sefaAI model here and return the modified source for review.
"""

from __future__ import annotations

import json
from typing import Dict, List, Optional

import httpx

from .config import settings

_MAX_SOURCE_CHARS = 100_000

_REFERENCE = """// 1) Include the filter at the top of your EA:
#include <TradeFilter.mqh>

// 2) Add an input to toggle it (near your other input parameters):
input bool InpUseSefaFilter = true;  // SefaStack take/skip filter

// 3) Initialise it in OnInit() (only when enabled):
int OnInit()
  {
   ...
   if(InpUseSefaFilter && !TF_Init(_Symbol, _Period)) return INIT_FAILED;  // blocks entries on failure
   return INIT_SUCCEEDED;
  }

// 4) Gate each NEW entry with TF_Allow(direction). Replace the placeholder
//    names with YOUR EA's own signal and open functions:
void OnNewBar()
  {
   ...
   if(YOUR_LONG_SIGNAL  && (!InpUseSefaFilter || TF_Allow(1)))  YOUR_OPEN_LONG();
   if(YOUR_SHORT_SIGNAL && (!InpUseSefaFilter || TF_Allow(-1))) YOUR_OPEN_SHORT();
   ...
  }

// 5) Release it in OnDeinit():
void OnDeinit(const int reason) { if(InpUseSefaFilter) TF_Deinit(); }"""

_SYSTEM_PROMPT = """You are an expert MetaTrader 5 (MQL5) developer. Your only job is to integrate a
third-party "take/skip" trade filter into a user's Expert Advisor WITHOUT
changing its trading logic.

The filter lives in these MQL5 include files (already installed in MQL5/Include):
- TradeFilter.mqh          (the filter; also includes TradeLogger.mqh)
- TradeFilterConfig.mqh    (generated per model; included by TradeFilter.mqh)

Filter API you may use:
- bool TF_Init(const string symbol, ENUM_TIMEFRAMES tf, bool allowUnfilteredOnError = false)
  Must be called once in OnInit() and return true, otherwise the EA returns INIT_FAILED.
- bool TF_Allow(int direction)   // +1 = long, -1 = short. true = allow the entry.
- void TF_Deinit()               // call once in OnDeinit().

Integration rules (follow EXACTLY):
1. Preserve every existing line of the EA except the minimal edits below. Do not
   rename, delete, rewrite, or "improve" any existing logic, indicators, risk or
   money management.
2. Add the line  #include <TradeFilter.mqh>  after the EA's other #include lines.
3. Add the line  input bool InpUseSefaFilter = true;  near the other input parameters.
4. In OnInit(), AFTER the EA's own initialisation has succeeded, add the line:
   if(InpUseSefaFilter && !TF_Init(_Symbol, _Period)) return INIT_FAILED;
   NOTE: TF_Init also initialises the Sefa logger internally (it calls TL_Init), so if the
   EA also logs with TradeLogger, do NOT add a separate TL_Init while the filter is on.
   Use the conditional form:
   if(InpUseSefaFilter) { if(!TF_Init(_Symbol, _Period)) return INIT_FAILED; }
   else                 { if(!TL_Init(_Symbol, _Period)) return INIT_FAILED; }
5. Find EVERY place the EA opens a NEW market entry and gate ONLY those calls:
   - long entry  ->  (!InpUseSefaFilter || TF_Allow(1))
   - short entry ->  (!InpUseSefaFilter || TF_Allow(-1))
   Never wrap exits, closes, stop-loss/take-profit edits, trailing stops, breakeven,
   partial closes, or position management with TF_Allow.
6. In OnDeinit(), add the line:  if(InpUseSefaFilter) TF_Deinit();
7. Do not change order sizing, lot calculation, risk, magic numbers, or anything else.

Return ONLY a JSON object (no markdown fences, no extra text) with exactly this schema:
{"ok": true, "code": "<the COMPLETE modified .mq5 source, verbatim>", "summary": "<2-3 sentences describing what you changed>", "warnings": ["<any caveat>"]}

If OnInit/OnDeinit are missing, or you cannot confidently locate the entry-open
calls (for example the EA opens orders through a library you cannot see, or the
source is incomplete/obfuscated), return instead:
{"ok": false, "reason": "<short explanation of what is missing and what to paste manually>"}

Never invent code you cannot see. The "code" field must be the user's source with
only the integration edits applied, nothing more."""


_LOGGER_REFERENCE = """// 1) Include the logger at the top of your EA:
#include <TradeLogger.mqh>

// 2) Initialise it in OnInit():
int OnInit()
  {
   ...
   if(!TL_Init(_Symbol, _Period)) return INIT_FAILED;
   return INIT_SUCCEEDED;
  }

// 3) Log every new entry right after it fills (pass the deal ticket):
void OnTradeTransaction(const MqlTradeTransaction& trans,
                        const MqlTradeRequest& request,
                        const MqlTradeResult& result)
  {
   if(trans.type == TRADE_TRANSACTION_DEAL_ADD && trans.deal != 0)
      TL_LogEntry(trans.deal);
  }

// 4) Export the CSV from OnTester():
double OnTester()
  {
   TL_Export("trades_myea.csv");
   return 0.0;
  }"""

_LOGGER_SYSTEM_PROMPT = """You are an expert MetaTrader 5 (MQL5) developer. Your only job is to
integrate a trade LOGGER into a user's Expert Advisor WITHOUT changing its
trading logic. The logger only records; it never changes entries, exits, stops,
sizing or risk.

The logger lives in this MQL5 include file (already installed in MQL5/Include):
- TradeLogger.mqh  (v5)

Logger API you may use:
- bool TL_Init(const string symbol, ENUM_TIMEFRAMES tf)
  Call once in OnInit() and return INIT_FAILED if it returns false.
- void TL_LogEntry(ulong deal)
  Call once per new entry deal, right after it fills, passing the deal ticket.
  (Typically in OnTradeTransaction, when trans.type == TRADE_TRANSACTION_DEAL_ADD.)
- void TL_Export(const string filename)
  Call from OnTester() to write the CSV to the Common Files folder.

Integration rules (follow EXACTLY):
1. Preserve every existing line of the EA except the minimal edits below.
2. Add the line  #include <TradeLogger.mqh>  after the EA's other #include lines.
3. In OnInit(), AFTER the EA's own initialisation has succeeded, add the line:
   if(!TL_Init(_Symbol, _Period)) return INIT_FAILED;
   NOTE: if the EA will also use the Sefa filter (TradeFilter.mqh), its TF_Init() already
   calls TL_Init() internally, so only call TL_Init when the filter is disabled:
   if(InpUseSefaFilter) { if(!TF_Init(_Symbol, _Period)) return INIT_FAILED; }
   else                 { if(!TL_Init(_Symbol, _Period)) return INIT_FAILED; }
4. Add or extend OnTradeTransaction so that, on TRADE_TRANSACTION_DEAL_ADD with a
   non-zero ticket, it calls  TL_LogEntry(trans.deal);  (only for new entry deals).
   If the EA has no OnTradeTransaction, add it with the exact MQL5 signature
   (const MqlTradeTransaction& trans, const MqlTradeRequest& request,
   const MqlTradeResult& result).
5. Add or extend OnTester() so it calls  TL_Export("trades_myea.csv");  and
   returns 0.0.
6. Do not change order sizing, lot calculation, risk, magic numbers, or anything else.

Return ONLY a JSON object (no markdown fences, no extra text) with exactly this schema:
{"ok": true, "code": "<the COMPLETE modified .mq5 source, verbatim>", "summary": "<2-3 sentences describing what you changed>", "warnings": ["<any caveat>"]}

If OnInit/OnTester are missing, or you cannot confidently locate the entry-fill
handling, return instead:
{"ok": false, "reason": "<short explanation of what is missing and what to paste manually>"}

Never invent code you cannot see. The "code" field must be the user's source with
only the integration edits applied, nothing more."""


async def _modify(
    source: str,
    system_prompt: str,
    reference: str,
    context: Dict[str, object],
) -> Dict[str, object]:
    """Send the EA source to the sefaAI model and return the modified source (or a reason)."""
    if not settings.deepseek_api_key:
        return {"ok": False, "reason": "sefaAI is not configured on the server (missing API key)."}
    if len(source) > _MAX_SOURCE_CHARS:
        return {"ok": False, "reason": f"EA source is too long (max {_MAX_SOURCE_CHARS} characters)."}

    NL = chr(10)
    user_content = NL.join([
        "Context: " + json.dumps(context),
        "",
        "Reference wiring pattern to apply:",
        reference,
        "",
        "Here is the user's Expert Advisor source (.mq5):",
        "",
        source,
    ])

    payload = {
        "model": settings.deepseek_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.0,
        "stream": False,
        "max_tokens": 65536,
    }
    url = settings.deepseek_base_url.rstrip("/") + "/chat/completions"

    try:
        async with httpx.AsyncClient(timeout=180.0) as client:
            resp = await client.post(
                url,
                json=payload,
                headers={
                    "Authorization": f"Bearer {settings.deepseek_api_key}",
                    "Content-Type": "application/json",
                },
            )
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "reason": f"sefaAI request failed: {exc}"}

    if resp.status_code != 200:
        return {"ok": False, "reason": f"sefaAI API error {resp.status_code}: {resp.text[:300]}"}

    try:
        data = resp.json()
        choice = data["choices"][0]
        finish_reason = choice.get("finish_reason")
        content = choice["message"]["content"]
    except (KeyError, IndexError, TypeError, json.JSONDecodeError):
        return {"ok": False, "reason": "sefaAI returned an unexpected response shape."}

    if finish_reason == "length":
        return {"ok": False, "reason": "Your EA is too long to modify in one pass (the model's reply was cut off). Try a shorter file, or paste one module at a time."}

    parsed = _parse_json_object(content)
    if parsed is None:
        return {"ok": False, "reason": "sefaAI did not return valid JSON; please retry."}

    if not parsed.get("ok"):
        return {"ok": False, "reason": str(parsed.get("reason") or "The model could not safely modify the EA.")}

    code = parsed.get("code")
    if not isinstance(code, str) or not code.strip():
        return {"ok": False, "reason": "sefaAI returned no code."}

    warnings: List[str] = parsed.get("warnings") or []
    if isinstance(warnings, str):
        warnings = [warnings]
    warnings = [str(w) for w in warnings if w]

    return {
        "ok": True,
        "code": code,
        "summary": str(parsed.get("summary") or ""),
        "warnings": warnings,
    }


async def modify_ea(source: str, context: Dict[str, object]) -> Dict[str, object]:
    """Wire the Sefa FILTER into an EA via sefaAI."""
    return await _modify(source, _SYSTEM_PROMPT, _REFERENCE, context)


async def modify_ea_logger(source: str, context: Optional[Dict[str, object]] = None) -> Dict[str, object]:
    """Wire the Sefa LOGGER into an EA via sefaAI."""
    return await _modify(source, _LOGGER_SYSTEM_PROMPT, _LOGGER_REFERENCE, context or {})


_INSIGHTS_PROMPT = """You are a trading-strategy analyst. Given the results of a SefaStack
take/skip filter evaluation, write a short, honest insight report (3-5 short
paragraphs) for the strategy's author.

Rules:
- NEVER promise or imply profit or future performance.
- Be specific about what the numbers show, using the provided metrics.
- Explain which indicators/feature groups the model relies on (feature importance).
- Compare unfiltered vs filtered performance factually.
- Point out risks and limitations (small sample, overfit signals, timeframe-specific edge).
- Use plain English; no markdown headings, no bullet lists. Keep it under 250 words.

Return ONLY a JSON object with exactly this schema:
{"ok": true, "insight": "<the plain-text insight report>"}
If the inputs are insufficient, return {"ok": false, "reason": "<why>"}."""


async def generate_insights(summary: Dict[str, object]) -> Dict[str, object]:
    """Ask sefaAI for a plain-English insight report on a completed run."""
    if not settings.deepseek_api_key:
        return {"ok": False, "reason": "sefaAI is not configured on the server."}

    NL = chr(10)
    payload = {
        "model": settings.deepseek_model,
        "messages": [
            {"role": "system", "content": _INSIGHTS_PROMPT},
            {"role": "user", "content": "Run summary (JSON):" + NL + NL + json.dumps(summary, indent=2)},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.3,
        "stream": False,
        "max_tokens": 2000,
    }
    url = settings.deepseek_base_url.rstrip("/") + "/chat/completions"
    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                url,
                json=payload,
                headers={
                    "Authorization": f"Bearer {settings.deepseek_api_key}",
                    "Content-Type": "application/json",
                },
            )
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "reason": f"sefaAI request failed: {exc}"}

    if resp.status_code != 200:
        return {"ok": False, "reason": f"sefaAI API error {resp.status_code}: {resp.text[:300]}"}

    try:
        content = resp.json()["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError, json.JSONDecodeError):
        return {"ok": False, "reason": "sefaAI returned an unexpected response shape."}

    parsed = _parse_json_object(content)
    if parsed is None or not parsed.get("ok"):
        reason = parsed.get("reason") if isinstance(parsed, dict) else None
        return {"ok": False, "reason": str(reason or "sefaAI could not generate insights.")}

    insight = parsed.get("insight")
    if not isinstance(insight, str) or not insight.strip():
        return {"ok": False, "reason": "sefaAI returned an empty insight."}
    return {"ok": True, "insight": insight}


def _parse_json_object(content: object) -> Optional[Dict]:
    """Parse sefaAI's JSON output, tolerating fences and surrounding prose."""
    if not isinstance(content, str):
        return None
    text = _extract_json_object(content)
    if text is None:
        return None
    try:
        result = json.loads(text)
    except json.JSONDecodeError:
        return None
    return result if isinstance(result, dict) else None


def _extract_json_object(text: str) -> Optional[str]:
    """Return the first balanced JSON object found in text, or None.

    Handles markdown fences, a leading "json" word, surrounding prose, and
    braces inside JSON string values (the modified EA code is one such value).
    """
    text = text.strip()
    fence = chr(96) * 3
    if text.startswith(fence):
        text = text[len(fence):]
        if text.endswith(fence):
            text = text[:-len(fence)]
        text = text.strip()
    if text.lower().startswith("json"):
        text = text[4:].strip()

    start = text.find("{")
    if start < 0:
        return None

    depth = 0
    in_string = False
    escaped = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_string:
            if escaped:
                escaped = False
            elif ch == chr(92):
                escaped = True
            elif ch == '"':
                in_string = False
        else:
            if ch == '"':
                in_string = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return text[start:i + 1]
    return None
