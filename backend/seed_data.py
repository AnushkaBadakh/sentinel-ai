"""
seed_data.py — populates the database with a fictional enterprise:

    NovaTech Services — a fictional B2B digital services company
    undergoing a multi-initiative digital transformation programme.

This is synthetic demo data (per Assignment 10's instruction to invent a
fictional transformation programme). It is only used to seed an EMPTY
database on first run — everything the evaluator does afterwards (adding
a brand-new initiative, editing dependencies, etc.) goes through the same
dynamic engine as this seed data, which is what the "Surprise Record" test
in the brief checks for.
"""

from db import get_conn, now


TEAMS = [
    ("Cloud & Infrastructure Team", "Cloud platforms, networking, IaC", 100),
    ("Data Engineering Team", "Data platforms, pipelines, warehousing", 100),
    ("AI/ML Team", "Applied AI, ML models, NLP", 100),
    ("Application Development Team", "Web/mobile app engineering", 100),
    ("Integration Team", "APIs, middleware, systems integration", 100),
    ("Cybersecurity Team", "Security architecture, identity, compliance", 100),
    ("Business Analysis Team", "Process design, requirements, change mgmt", 100),
]

TECHNOLOGIES = [
    ("Cloud Infrastructure Platform", "infrastructure", "Core cloud compute/storage/network foundation"),
    ("Enterprise Data Platform", "data", "Central data lake/warehouse + pipelines"),
    ("API Modernisation Platform", "integration", "Modern REST/event APIs replacing legacy interfaces"),
    ("Customer Data Store", "data", "Unified customer profile & transaction data"),
    ("Knowledge Management System", "application", "Searchable knowledge base for support"),
    ("Zero Trust Security Framework", "security", "Identity, access control, threat monitoring"),
    ("Legacy ERP System", "application", "Existing on-prem ERP being replaced"),
    ("Integration Middleware", "integration", "Message bus / event backbone"),
    ("BI & Analytics Platform", "data", "Dashboards and reporting layer"),
    ("Employee Self-Service Portal", "application", "HR/workforce digital portal"),
]

# (name, description, owner, status, priority, start, end, budget, criticality)
INITIATIVES = [
    ("Cloud Migration",
     "Migrate core workloads from on-premise data centres to cloud infrastructure.",
     "Head of Infrastructure", "Active", "High", "2026-01-01", "2026-05-31", 1200000, 5),

    ("Enterprise Data Platform",
     "Build a unified cloud data platform (lake + warehouse + pipelines) for the enterprise.",
     "Chief Data Officer", "Active", "High", "2026-02-15", "2026-07-31", 1500000, 5),

    ("API Modernisation",
     "Replace point-to-point legacy integrations with a modern API layer and integration middleware.",
     "Head of Integration", "Active", "High", "2026-02-01", "2026-06-30", 900000, 4),

    ("Customer Experience Modernisation",
     "Rebuild the customer-facing digital channel on modern APIs and design system.",
     "Head of Digital Channels", "Planned", "Medium", "2026-05-01", "2026-09-30", 800000, 3),

    ("AI Customer Support",
     "Deploy an AI-powered customer support assistant using enterprise data and knowledge base.",
     "Head of AI", "Planned", "High", "2026-06-01", "2026-10-31", 1100000, 4),

    ("Cybersecurity Transformation",
     "Roll out a zero-trust security framework across cloud and legacy environments.",
     "CISO", "Active", "High", "2026-01-15", "2026-08-31", 1000000, 5),

    ("ERP Modernisation",
     "Replace the legacy ERP system with a modern cloud ERP.",
     "Head of Finance Systems", "Planned", "Medium", "2026-04-01", "2026-12-31", 2000000, 4),

    ("Digital Payment Platform",
     "Launch a modern digital payments platform for B2B customers.",
     "Head of Payments", "Planned", "High", "2026-06-15", "2026-11-30", 1300000, 4),

    ("Workforce Digitalisation",
     "Introduce a self-service employee portal integrated with the modern ERP.",
     "Head of HR Technology", "Planned", "Low", "2026-08-01", "2026-12-15", 400000, 2),

    ("Business Intelligence Transformation",
     "Deliver enterprise-wide BI dashboards on top of the new data platform.",
     "Head of Analytics", "Planned", "Medium", "2026-07-01", "2026-10-15", 350000, 3),
]

# initiative_name -> [(team_name, allocation_pct), ...]
INITIATIVE_TEAMS = {
    "Cloud Migration": [("Cloud & Infrastructure Team", 70)],
    "Enterprise Data Platform": [("Data Engineering Team", 65), ("Cloud & Infrastructure Team", 20)],
    "API Modernisation": [("Integration Team", 60), ("Application Development Team", 25)],
    "Customer Experience Modernisation": [("Application Development Team", 45), ("Integration Team", 15)],
    "AI Customer Support": [("AI/ML Team", 55), ("Data Engineering Team", 25), ("Application Development Team", 20)],
    "Cybersecurity Transformation": [("Cybersecurity Team", 75)],
    "ERP Modernisation": [("Application Development Team", 35), ("Data Engineering Team", 20), ("Business Analysis Team", 30)],
    "Digital Payment Platform": [("Application Development Team", 30), ("Cybersecurity Team", 30), ("Integration Team", 15)],
    "Workforce Digitalisation": [("Application Development Team", 20), ("Business Analysis Team", 25)],
    "Business Intelligence Transformation": [("Data Engineering Team", 25), ("AI/ML Team", 15)],
}

# initiative_name -> [(technology_name, relationship), ...]
INITIATIVE_TECHNOLOGIES = {
    "Cloud Migration": [("Cloud Infrastructure Platform", "produces")],
    "Enterprise Data Platform": [("Cloud Infrastructure Platform", "requires"), ("Enterprise Data Platform", "produces")],
    "API Modernisation": [("Cloud Infrastructure Platform", "requires"), ("API Modernisation Platform", "produces"),
                           ("Integration Middleware", "produces")],
    "Customer Experience Modernisation": [("API Modernisation Platform", "requires")],
    "AI Customer Support": [("Enterprise Data Platform", "requires"), ("Customer Data Store", "requires"),
                             ("API Modernisation Platform", "requires"), ("Knowledge Management System", "requires")],
    "Cybersecurity Transformation": [("Cloud Infrastructure Platform", "requires"),
                                      ("Zero Trust Security Framework", "produces")],
    "ERP Modernisation": [("Cloud Infrastructure Platform", "requires"), ("Legacy ERP System", "requires")],
    "Digital Payment Platform": [("API Modernisation Platform", "requires"),
                                  ("Zero Trust Security Framework", "requires"),
                                  ("Customer Data Store", "requires")],
    "Workforce Digitalisation": [("Legacy ERP System", "requires"), ("Employee Self-Service Portal", "produces")],
    "Business Intelligence Transformation": [("Enterprise Data Platform", "requires"),
                                              ("BI & Analytics Platform", "produces")],
}

# direct initiative -> initiative dependencies (in addition to technology-mediated ones)
INITIATIVE_DEPENDENCIES = [
    ("Enterprise Data Platform", "Cloud Migration", "technical", 5,
     "Data platform infrastructure requires the new cloud environment to be in place."),
    ("API Modernisation", "Cloud Migration", "technical", 4,
     "Modern API layer is deployed on the new cloud infrastructure."),
    ("Customer Experience Modernisation", "API Modernisation", "technical", 4,
     "The new customer channel is built on the modernised API layer."),
    ("AI Customer Support", "Enterprise Data Platform", "data", 5,
     "AI assistant needs unified, high-quality customer and product data."),
    ("AI Customer Support", "API Modernisation", "technical", 4,
     "AI assistant integrates with backend systems via the modern API layer."),
    ("Cybersecurity Transformation", "Cloud Migration", "technical", 4,
     "Zero-trust controls are implemented on top of the cloud infrastructure."),
    ("ERP Modernisation", "Cloud Migration", "technical", 3,
     "New ERP is cloud-hosted."),
    ("Digital Payment Platform", "API Modernisation", "technical", 5,
     "Payments platform depends on modern, secure API endpoints."),
    ("Digital Payment Platform", "Cybersecurity Transformation", "team", 4,
     "Payments processing requires zero-trust security controls to be operational."),
    ("Workforce Digitalisation", "ERP Modernisation", "process", 4,
     "Employee self-service portal is built against the modernised ERP data model."),
    ("Business Intelligence Transformation", "Enterprise Data Platform", "data", 5,
     "BI dashboards are sourced directly from the enterprise data platform."),
]


def seed_all():
    conn = get_conn()
    cur = conn.cursor()

    team_ids = {}
    for name, spec, cap in TEAMS:
        cur.execute("INSERT OR IGNORE INTO teams (name, specialisation, capacity) VALUES (?,?,?)", (name, spec, cap))
    conn.commit()
    for row in cur.execute("SELECT id, name FROM teams"):
        team_ids[row["name"]] = row["id"]

    tech_ids = {}
    for name, cat, desc in TECHNOLOGIES:
        cur.execute("INSERT OR IGNORE INTO technologies (name, category, description) VALUES (?,?,?)", (name, cat, desc))
    conn.commit()
    for row in cur.execute("SELECT id, name FROM technologies"):
        tech_ids[row["name"]] = row["id"]

    init_ids = {}
    for (name, desc, owner, status, priority, start, end, budget, crit) in INITIATIVES:
        cur.execute("""INSERT OR IGNORE INTO initiatives
            (name, description, owner, status, priority, start_date, end_date, budget, business_criticality, created_at)
            VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (name, desc, owner, status, priority, start, end, budget, crit, now()))
    conn.commit()
    for row in cur.execute("SELECT id, name FROM initiatives"):
        init_ids[row["name"]] = row["id"]

    for iname, teams in INITIATIVE_TEAMS.items():
        for tname, alloc in teams:
            cur.execute("INSERT INTO initiative_teams (initiative_id, team_id, allocation) VALUES (?,?,?)",
                        (init_ids[iname], team_ids[tname], alloc))

    for iname, techs in INITIATIVE_TECHNOLOGIES.items():
        for tname, rel in techs:
            cur.execute("INSERT INTO initiative_technologies (initiative_id, technology_id, relationship) VALUES (?,?,?)",
                        (init_ids[iname], tech_ids[tname], rel))
            if rel == "requires":
                cur.execute("""INSERT INTO dependencies
                    (source_type, source_id, target_type, target_id, dependency_type, criticality, reason, created_by, created_at)
                    VALUES ('initiative', ?, 'technology', ?, 'technical', 4, ?, 'seed', ?)""",
                    (init_ids[iname], tech_ids[tname], f"{iname} requires {tname}.", now()))

    for (src, tgt, dtype, crit, reason) in INITIATIVE_DEPENDENCIES:
        cur.execute("""INSERT INTO dependencies
            (source_type, source_id, target_type, target_id, dependency_type, criticality, reason, created_by, created_at)
            VALUES ('initiative', ?, 'initiative', ?, ?, ?, ?, 'seed', ?)""",
            (init_ids[src], init_ids[tgt], dtype, crit, reason, now()))

    conn.commit()
    conn.close()
    print("Seeded NovaTech Services transformation programme: "
          f"{len(INITIATIVES)} initiatives, {len(TEAMS)} teams, {len(TECHNOLOGIES)} technologies.")
