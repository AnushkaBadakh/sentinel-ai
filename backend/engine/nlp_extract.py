"""
nlp_extract.py — grounded entity extraction for FR-09 (New Initiative
Analysis).

When an evaluator types a free-text description of a brand-new initiative
("Real-time fraud detection using transaction data..."), we must connect it
to the EXISTING enterprise landscape without letting an LLM invent
relationships that aren't in the data (see PRD section 24, "Handling AI
Hallucinations").

The approach: a synonym/keyword dictionary maps common transformation
vocabulary to the technologies, teams and initiatives already stored in the
database. Every match returned includes the literal keyword that triggered
it, so the result is fully traceable back to the input text — nothing here
is generated, only matched. This is intentionally simple (no embeddings, no
external NLP model) so it has zero dependencies and 100% explainable
behaviour; it can be swapped for a proper embedding-similarity match (e.g.
pgvector, per the original PRD) without changing the interface.
"""

import re

# keyword -> canonical technology/team name substrings to match against DB rows
KEYWORD_MAP = {
    "fraud": ["Enterprise Data Platform", "Customer Data Store", "Zero Trust Security Framework"],
    "transaction": ["Customer Data Store", "Enterprise Data Platform"],
    "payment": ["Digital Payment Platform", "Zero Trust Security Framework"],
    "customer data": ["Customer Data Store", "Enterprise Data Platform"],
    "customer": ["Customer Data Store"],
    "data platform": ["Enterprise Data Platform"],
    "data": ["Enterprise Data Platform"],
    "api": ["API Modernisation Platform", "Integration Middleware"],
    "integration": ["Integration Middleware", "API Modernisation Platform"],
    "real-time": ["API Modernisation Platform"],
    "realtime": ["API Modernisation Platform"],
    "security": ["Zero Trust Security Framework"],
    "cyber": ["Zero Trust Security Framework"],
    "fraud detection": ["Zero Trust Security Framework", "Enterprise Data Platform"],
    "ai": ["Enterprise Data Platform"],
    "machine learning": ["Enterprise Data Platform"],
    "ml": ["Enterprise Data Platform"],
    "chatbot": ["Knowledge Management System", "API Modernisation Platform"],
    "support": ["Knowledge Management System"],
    "knowledge": ["Knowledge Management System"],
    "cloud": ["Cloud Infrastructure Platform"],
    "infrastructure": ["Cloud Infrastructure Platform"],
    "erp": ["Legacy ERP System"],
    "hr": ["Employee Self-Service Portal"],
    "employee": ["Employee Self-Service Portal"],
    "workforce": ["Employee Self-Service Portal"],
    "analytics": ["BI & Analytics Platform", "Enterprise Data Platform"],
    "dashboard": ["BI & Analytics Platform"],
    "reporting": ["BI & Analytics Platform"],
    "compliance": ["Zero Trust Security Framework"],
    "identity": ["Zero Trust Security Framework"],
}

TEAM_KEYWORD_MAP = {
    "ai": "AI/ML Team",
    "machine learning": "AI/ML Team",
    "ml": "AI/ML Team",
    "fraud": "Cybersecurity Team",
    "security": "Cybersecurity Team",
    "cyber": "Cybersecurity Team",
    "data": "Data Engineering Team",
    "pipeline": "Data Engineering Team",
    "api": "Integration Team",
    "integration": "Integration Team",
    "cloud": "Cloud & Infrastructure Team",
    "infrastructure": "Cloud & Infrastructure Team",
    "app": "Application Development Team",
    "portal": "Application Development Team",
    "mobile": "Application Development Team",
    "web": "Application Development Team",
    "process": "Business Analysis Team",
    "workforce": "Business Analysis Team",
}


def extract_technology_matches(text, known_technology_names):
    text_l = text.lower()
    matches = {}
    for keyword, candidates in KEYWORD_MAP.items():
        if re.search(r"\b" + re.escape(keyword) + r"\b", text_l):
            for c in candidates:
                if c in known_technology_names:
                    matches.setdefault(c, set()).add(keyword)
    return {name: sorted(kw) for name, kw in matches.items()}


def extract_team_matches(text, known_team_names):
    text_l = text.lower()
    matches = {}
    for keyword, team in TEAM_KEYWORD_MAP.items():
        if re.search(r"\b" + re.escape(keyword) + r"\b", text_l) and team in known_team_names:
            matches.setdefault(team, set()).add(keyword)
    return {name: sorted(kw) for name, kw in matches.items()}
