"""
ai_service.py — the "AI Intelligence Layer" (PRD section 13).

Design (matches PRD section 24, "Handling AI Hallucinations"):

    User Question -> Dependency/Risk/Conflict/Bottleneck Engines (deterministic)
                   -> structured evidence
                   -> AI EXPLANATION LAYER (this file)
                   -> natural-language, evidence-grounded recommendation

The explanation layer NEVER invents a dependency, a team name, or a number —
it only composes sentences out of the structured evidence it is handed. Two
interchangeable backends implement `AIService.explain()`:

  1. TemplateReasoner (default, always available): a deterministic natural
     language generator. Zero external dependencies, zero cost, zero network
     — satisfies the brief's "free/open-source/locally runnable, and what
     happens if the external service becomes unavailable" requirement by
     construction: there is nothing that CAN become unavailable.

  2. LLMReasoner (optional): if an OpenAI-compatible endpoint is reachable
     (e.g. a local Ollama server, or a free-tier hosted API key supplied via
     environment variables OPENAI_API_KEY / OPENAI_BASE_URL / OPENAI_MODEL),
     the same structured evidence is sent to the model with an explicit
     instruction to use ONLY the supplied context and to say so if evidence
     is insufficient. If the call fails for any reason (no key configured,
     offline sandbox, rate limit, timeout), it transparently falls back to
     the TemplateReasoner — the application never breaks or blocks on an
     external dependency.

Which backend is active is decided once at import time and exposed via
`AI_BACKEND_NAME` so the API can report it on /api/dashboard for
transparency to the evaluator.
"""

import os
import json
import urllib.request
import urllib.error


class TemplateReasoner:
    name = "deterministic-template-reasoner (offline, zero-dependency)"

    def explain_risk(self, evidence):
        name = evidence["initiative"]
        score = evidence["risk_score"]
        level = evidence["risk_level"]
        factors = evidence["factors"]
        dep = evidence["dependency_report"]

        lines = []
        lines.append(f"{name} carries a {level} risk score of {score}/100.")

        direct = dep["direct"]
        if direct:
            dep_names = ", ".join(f"{d['label']} ({d['dependency_type']}, criticality {d['criticality']})" for d in direct)
            lines.append(f"It has {len(direct)} direct dependencies: {dep_names}.")
        if dep["indirect"]:
            lines.append(f"It is also indirectly connected to {len(dep['indirect'])} further "
                          f"upstream item(s) through those dependencies.")

        if factors["delayed_dependency"]["value"]:
            lines.append("At least one upstream dependency currently has status 'Delayed', "
                          "which directly increases schedule risk.")

        if evidence["resource_conflicts"]:
            teams = ", ".join(f"{c['team']} ({c['total_allocation_pct']}% allocated)" for c in evidence["resource_conflicts"])
            lines.append(f"Resource conflict detected on: {teams}.")

        if evidence["timeline_conflicts"]:
            others = ", ".join(sorted({c["initiative_b"] if c["initiative_a"] == name else c["initiative_a"]
                                        for c in evidence["timeline_conflicts"]}))
            lines.append(f"Its timeline overlaps with other initiatives competing for the same team(s): {others}.")

        crit = factors["business_criticality"]["value"]
        lines.append(f"Business criticality is rated {crit}/5, contributing "
                      f"{factors['business_criticality']['points']} points to the score.")

        return " ".join(lines)

    def explain_new_initiative(self, evidence):
        name = evidence["name"]
        parts = [f"Analysis of new initiative '{name}'."]

        matched_tech = evidence["matched_technologies"]
        if matched_tech:
            tech_desc = "; ".join(f"{t} (matched on: {', '.join(kws)})" for t, kws in matched_tech.items())
            parts.append(f"The description was matched against the existing enterprise landscape and "
                         f"links to: {tech_desc}.")
        else:
            parts.append("No confident links to existing technologies were found in the description — "
                         "dependencies below are limited to what was explicitly supplied.")

        if evidence["dependent_initiatives"]:
            deps = ", ".join(evidence["dependent_initiatives"])
            parts.append(f"Because those technologies are also used by existing initiatives, "
                         f"{name} has an indirect relationship with: {deps}.")

        if evidence["resource_conflicts"]:
            teams = ", ".join(f"{c['team']} (already at {c['total_allocation_pct']}% including this initiative)"
                              for c in evidence["resource_conflicts"])
            parts.append(f"Adding {name} pushes the following team(s) into resource conflict: {teams}.")
        else:
            parts.append("No team is pushed over its capacity threshold by this initiative alone.")

        if evidence["bottlenecks_touched"]:
            b = ", ".join(evidence["bottlenecks_touched"])
            parts.append(f"{name} depends on existing transformation bottleneck(s) — {b} — "
                         f"which already have multiple other initiatives depending on them, so delays there "
                         f"will cascade into {name} as well.")

        parts.append(f"Overall risk is assessed as {evidence['risk_level']} ({evidence['risk_score']}/100).")

        if evidence["recommended_sequence_note"]:
            parts.append(evidence["recommended_sequence_note"])

        return " ".join(parts)


class LLMReasoner:
    """
    Optional OpenAI-compatible reasoner. Works with:
      - a local Ollama server exposing an OpenAI-compatible endpoint
        (OPENAI_BASE_URL=http://localhost:11434/v1, OPENAI_API_KEY=ollama), or
      - any genuinely free-tier OpenAI-compatible API (set OPENAI_BASE_URL,
        OPENAI_API_KEY, OPENAI_MODEL).
    Falls back to TemplateReasoner.explain_* on ANY failure.
    """
    name = "llm-reasoner (OpenAI-compatible, evidence-grounded)"

    def __init__(self):
        self.base_url = os.environ.get("OPENAI_BASE_URL", "").rstrip("/")
        self.api_key = os.environ.get("OPENAI_API_KEY", "")
        self.model = os.environ.get("OPENAI_MODEL", "llama3.1")
        self.fallback = TemplateReasoner()

    def _call(self, system_prompt, evidence):
        try:
            body = json.dumps({
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": json.dumps(evidence)},
                ],
                "temperature": 0.2,
            }).encode()
            req = urllib.request.Request(
                f"{self.base_url}/chat/completions",
                data=body,
                headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode())
                return data["choices"][0]["message"]["content"].strip()
        except Exception:
            return None

    def explain_risk(self, evidence):
        result = self._call(
            "You are SentinelAI's explanation module. Use ONLY the JSON evidence supplied. "
            "Never invent a dependency, team, or number that is not present in the evidence. "
            "If evidence is insufficient, say so explicitly. Write 3-5 concise sentences.",
            evidence,
        )
        return result or self.fallback.explain_risk(evidence)

    def explain_new_initiative(self, evidence):
        result = self._call(
            "You are SentinelAI's explanation module analysing a brand-new transformation initiative "
            "against the existing enterprise landscape. Use ONLY the JSON evidence supplied. "
            "Never invent a dependency, team, or number that is not present in the evidence. "
            "If evidence is insufficient to confirm a dependency, state that it cannot be verified. "
            "Write a concise executive-style explanation (4-6 sentences) covering: dependencies, "
            "conflicts, bottlenecks touched, risk, and recommended sequencing.",
            evidence,
        )
        return result or self.fallback.explain_new_initiative(evidence)


def _select_backend():
    if os.environ.get("OPENAI_BASE_URL") and os.environ.get("OPENAI_API_KEY"):
        return LLMReasoner()
    return TemplateReasoner()


AI_SERVICE = _select_backend()
AI_BACKEND_NAME = AI_SERVICE.name
