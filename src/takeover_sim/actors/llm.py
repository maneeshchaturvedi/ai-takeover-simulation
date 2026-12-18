"""LLM-driven actors.

Design constraints, in order of importance:

1. The model can only pick an action from the menu. Anything else is rejected,
   re-asked a bounded number of times, and finally replaced by the rule-based
   policy (recorded as a 'fallback' so the run is honest about it).
2. A run cannot spend without bound: ``llm.max_calls_per_run`` is a hard cap.
3. Runs are repeatable: valid decisions are cached on disk, keyed by everything
   that determines them, so re-running a scenario costs nothing and gives the
   same answer.
4. No SDK dependency: two small wire formats over the standard library.

API keys are read from the environment, never from scenario files.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from takeover_sim.actions import action_names
from takeover_sim.actors.base import Actor, Decision, Observation
from takeover_sim.actors.prompts import system_prompt, user_prompt
from takeover_sim.config import LLMConfig, SimConfig

ANTHROPIC_DEFAULT_URL = "https://api.anthropic.com"
ANTHROPIC_VERSION = "2023-06-01"
OPENAI_DEFAULT_URL = "https://api.openai.com/v1"
DEFAULT_KEY_ENV = {"anthropic": "ANTHROPIC_API_KEY", "openai_compatible": "OPENAI_API_KEY"}
RETRYABLE_STATUS = frozenset({408, 409, 425, 429, 500, 502, 503, 504, 529})
TRANSIENT_ATTEMPTS = 4
MAX_RATIONALE_CHARS = 500
MAX_CONSECUTIVE_PROVIDER_FAILURES = 3  # then stop asking for the rest of the run

Message = dict[str, str]
Transport = Callable[[str, Mapping[str, str], bytes, float], tuple[int, bytes]]


class LLMError(RuntimeError):
    """The provider could not be reached or returned something unusable."""


class LLMBudgetExceeded(LLMError):
    """The per-run call budget is spent."""


def urllib_transport(
    url: str, headers: Mapping[str, str], body: bytes, timeout: float
) -> tuple[int, bytes]:
    request = urllib.request.Request(url, data=body, headers=dict(headers), method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise LLMError(f"network error calling {url}: {exc}") from exc


class LLMClient:
    """One provider connection, shared by every LLM actor in a run."""

    def __init__(
        self,
        cfg: LLMConfig,
        transport: Transport = urllib_transport,
        sleep: Callable[[float], None] = time.sleep,
        env: Mapping[str, str] | None = None,
    ) -> None:
        if not cfg.model:
            raise LLMError("llm.model is not set")
        self.cfg = cfg
        self.transport = transport
        self.sleep = sleep
        self.calls = 0
        environment = os.environ if env is None else env
        key_env = cfg.api_key_env or DEFAULT_KEY_ENV[cfg.provider]
        self.api_key = environment.get(key_env, "")
        local_endpoint = cfg.provider == "openai_compatible" and bool(cfg.base_url)
        if not self.api_key and not local_endpoint:
            raise LLMError(
                f"no API key: set the {key_env} environment variable "
                "(or llm.base_url for a keyless local endpoint)"
            )

    # -- wire formats ---------------------------------------------------------

    def _is_reasoning_anthropic(self) -> bool:
        model_l = self.cfg.model.lower()
        return self.cfg.provider == "anthropic" and (
            "-5" in model_l
            or "fable-" in model_l
            or "claude-opus-4-7" in model_l
            or "claude-opus-4-8" in model_l
        )

    def _supports_temperature(self) -> bool:
        if self.cfg.temperature < 0:
            return False
        return not self._is_reasoning_anthropic()

    def _request(
        self, system: str, messages: list[Message], *, include_temperature: bool = True
    ) -> tuple[str, dict[str, str], bytes]:
        cfg = self.cfg
        payload: dict[str, Any] = {"model": cfg.model}
        if include_temperature and self._supports_temperature():
            payload["temperature"] = cfg.temperature
        headers = {"content-type": "application/json"}
        if cfg.provider == "anthropic":
            url = (cfg.base_url or ANTHROPIC_DEFAULT_URL).rstrip("/") + "/v1/messages"
            headers["x-api-key"] = self.api_key
            headers["anthropic-version"] = ANTHROPIC_VERSION
            # Claude 5+ models spend internal thinking_tokens out of max_tokens;
            # enforce a >=1600 floor so visible text is never clipped mid-sentence.
            payload["max_tokens"] = (
                max(cfg.max_output_tokens, 1600)
                if self._is_reasoning_anthropic()
                else cfg.max_output_tokens
            )
            payload["system"] = system
            payload["messages"] = messages
        else:
            url = (cfg.base_url or OPENAI_DEFAULT_URL).rstrip("/") + "/chat/completions"
            if self.api_key:
                headers["authorization"] = f"Bearer {self.api_key}"
            if cfg.max_tokens_param:
                payload[cfg.max_tokens_param] = cfg.max_output_tokens
            payload["messages"] = [{"role": "system", "content": system}, *messages]
        return url, headers, json.dumps(payload).encode("utf-8")

    def _extract(self, data: Any) -> str:
        try:
            if self.cfg.provider == "anthropic":
                blocks = data["content"]
                return "".join(b.get("text", "") for b in blocks if b.get("type") == "text")
            content = data["choices"][0]["message"]["content"]
            return content if isinstance(content, str) else ""
        except (KeyError, IndexError, TypeError, AttributeError) as exc:
            raise LLMError(f"unexpected response shape from {self.cfg.provider}") from exc

    # -- calling --------------------------------------------------------------

    def complete(self, system: str, messages: list[Message]) -> str:
        include_temp = True
        url, headers, body = self._request(system, messages, include_temperature=include_temp)
        last_error = "no attempt made"
        for attempt in range(TRANSIENT_ATTEMPTS):
            if self.calls >= self.cfg.max_calls_per_run:
                raise LLMBudgetExceeded(
                    f"llm.max_calls_per_run ({self.cfg.max_calls_per_run}) reached"
                )
            self.calls += 1
            try:
                status, raw = self.transport(url, headers, body, self.cfg.timeout_s)
            except LLMError as exc:
                last_error = str(exc)
            else:
                if status == 200:
                    try:
                        return self._extract(json.loads(raw))
                    except json.JSONDecodeError as exc:
                        raise LLMError("provider returned a non-JSON body") from exc
                snippet = raw[:300].decode("utf-8", "replace")
                if status == 400 and include_temp and "temperature" in snippet.lower():
                    include_temp = False
                    url, headers, body = self._request(system, messages, include_temperature=False)
                    continue
                last_error = f"HTTP {status}: {snippet}"
                if status not in RETRYABLE_STATUS:
                    raise LLMError(last_error)
            if attempt < TRANSIENT_ATTEMPTS - 1:
                self.sleep(float(2**attempt))
        raise LLMError(f"gave up after {TRANSIENT_ATTEMPTS} attempts; last error: {last_error}")


# ------------------------------------------------------------------ reply parsing


def parse_decision(text: str, legal: tuple[str, ...]) -> tuple[str, str]:
    """Extract (action, rationale) from a model reply, or raise ValueError."""
    decoder = json.JSONDecoder()
    candidate: Any = None
    position = text.find("{")
    while position != -1:
        try:
            candidate, _ = decoder.raw_decode(text, position)
        except json.JSONDecodeError:
            candidate = None
        if isinstance(candidate, dict) and "action" in candidate:
            break
        candidate = None
        position = text.find("{", position + 1)
    if candidate is None:
        raise ValueError("no JSON object with an 'action' field was found")
    action = candidate["action"]
    if not isinstance(action, str) or action.strip() not in legal:
        raise ValueError(f"'{action}' is not on the menu ({', '.join(legal)})")
    rationale = candidate.get("rationale", "")
    if not isinstance(rationale, str):
        rationale = str(rationale)
    return action.strip(), " ".join(rationale.split())[:MAX_RATIONALE_CHARS]


# -------------------------------------------------------------------------- cache


class DecisionCache:
    """Valid decisions on disk, one small JSON file per distinct prompt."""

    def __init__(self, directory: str | Path) -> None:
        self.directory = Path(directory)

    @staticmethod
    def key(cfg: LLMConfig, seed: int, system: str, user: str) -> str:
        identity = [cfg.provider, cfg.base_url, cfg.model, cfg.temperature, seed, system, user]
        return hashlib.sha256(json.dumps(identity).encode("utf-8")).hexdigest()

    def get(self, key: str) -> tuple[str, str] | None:
        try:
            data = json.loads((self.directory / f"{key}.json").read_text(encoding="utf-8"))
            return str(data["action"]), str(data["rationale"])
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def put(self, key: str, action: str, rationale: str) -> None:
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            temporary = self.directory / f"{key}.tmp"
            temporary.write_text(
                json.dumps({"action": action, "rationale": rationale}), encoding="utf-8"
            )
            temporary.replace(self.directory / f"{key}.json")
        except OSError:
            pass  # the cache is an optimisation; a read-only disk must not fail a run


# -------------------------------------------------------------------------- actor


class LLMActor:
    def __init__(
        self,
        name: str,
        cfg: SimConfig,
        client: LLMClient,
        fallback: Actor,
        cache: DecisionCache | None = None,
    ) -> None:
        self.name = name
        self.cfg = cfg
        self.client = client
        self.fallback = fallback
        self.cache = cache
        self.legal = action_names(name)
        self.system = system_prompt(name, cfg)
        self.disabled_reason: str | None = None
        self.provider_failures = 0

    def _fall_back(self, obs: Observation, reason: str) -> Decision:
        decision = self.fallback.decide(obs)
        return Decision(
            decision.action, f"LLM unavailable ({reason}); rule policy used.", "fallback"
        )

    def decide(self, obs: Observation) -> Decision:
        if self.disabled_reason is not None:
            return self._fall_back(obs, self.disabled_reason)
        user = user_prompt(obs)
        key = DecisionCache.key(self.cfg.llm, self.cfg.run.seed, self.system, user)
        if self.cache is not None:
            hit = self.cache.get(key)
            if hit is not None and hit[0] in self.legal:
                return Decision(hit[0], hit[1], "llm-cache")

        messages: list[Message] = [{"role": "user", "content": user}]
        problem = "no reply"
        for _ in range(self.cfg.llm.max_retries + 1):
            try:
                reply = self.client.complete(self.system, messages)
            except LLMBudgetExceeded as exc:
                self.disabled_reason = str(exc)  # stop asking for the rest of the run
                return self._fall_back(obs, self.disabled_reason)
            except LLMError as exc:
                # Circuit breaker: a dead provider must not stall every remaining decision.
                self.provider_failures += 1
                if self.provider_failures >= MAX_CONSECUTIVE_PROVIDER_FAILURES:
                    self.disabled_reason = f"provider failed {self.provider_failures} times: {exc}"
                return self._fall_back(obs, str(exc))
            self.provider_failures = 0
            try:
                action, rationale = parse_decision(reply, self.legal)
            except ValueError as exc:
                problem = str(exc)
                messages.append({"role": "assistant", "content": reply or "(empty reply)"})
                messages.append(
                    {
                        "role": "user",
                        "content": f"That reply could not be used: {problem}. Reply with only "
                        'a JSON object like {"action": "<name>", "rationale": "<why>"} '
                        "using an action name from the menu.",
                    }
                )
                continue
            if self.cache is not None:
                self.cache.put(key, action, rationale)
            return Decision(action, rationale, "llm")
        return self._fall_back(obs, f"invalid replies: {problem}")
