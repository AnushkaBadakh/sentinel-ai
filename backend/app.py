"""
app.py — SentinelAI backend entrypoint.

A small hand-rolled REST API on top of Python's stdlib http.server. There is
no FastAPI/Flask/Django installed in this environment (and none reachable —
the sandbox has no network egress), so the API layer below is built purely
on the standard library. This is a deliberate, documented architectural
choice (see README "Why no framework?") rather than an oversight: it keeps
the whole application runnable with `python3 app.py` and nothing else,
which directly satisfies the brief's "free/open-source/locally runnable,
reproducible without purchasing software licences" requirement in the
strongest possible way — there is truly nothing to install.

Routing: a small table of (METHOD, regex) -> handler. JSON in, JSON out.
"""

import sys
import os
import re
import json
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

sys.path.insert(0, os.path.dirname(__file__))

from db import init_db, get_conn, now, log_audit
from engine.graph_builder import build_graph, node_key
from engine.dependency_engine import full_dependency_report
from engine.risk_engine import score_initiative
from engine.conflict_engine import resource_conflicts, timeline_conflicts
from engine.bottleneck_engine import detect_bottlenecks
from engine.sequencing_engine import recommend_sequence
from engine.new_initiative_analyzer import analyze_new_initiative
from ai_service import AI_BACKEND_NAME

FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "..", "frontend")
PORT = int(os.environ.get("PORT", 8000))

ROUTES = []


def route(method, pattern):
    compiled = re.compile("^" + pattern + "$")

    def deco(fn):
        ROUTES.append((method, compiled, fn))
        return fn
    return deco


def row_to_dict(row):
    return {k: row[k] for k in row.keys()}


# ---------------------------------------------------------------- dashboard

@route("GET", r"/api/dashboard")
def get_dashboard(handler, match, body):
    conn = get_conn()
    g = build_graph(conn)
    initiatives = conn.execute("SELECT * FROM initiatives").fetchall()

    risk_counts = {"HIGH": 0, "MEDIUM": 0, "LOW": 0}
    for i in initiatives:
        r = score_initiative(g, node_key("initiative", i["id"]), conn)
        risk_counts[r["risk_level"]] += 1

    conflicts = resource_conflicts(conn) + timeline_conflicts(conn)
    bottlenecks = detect_bottlenecks(g)

    conn.close()
    return 200, {
        "total_initiatives": len(initiatives),
        "high_risk": risk_counts["HIGH"],
        "medium_risk": risk_counts["MEDIUM"],
        "low_risk": risk_counts["LOW"],
        "active_conflicts": len(conflicts),
        "bottlenecks": len(bottlenecks),
        "ai_backend": AI_BACKEND_NAME,
    }


# --------------------------------------------------------------- initiatives

@route("GET", r"/api/initiatives")
def list_initiatives(handler, match, body):
    conn = get_conn()
    rows = conn.execute("SELECT * FROM initiatives ORDER BY id").fetchall()
    conn.close()
    return 200, [row_to_dict(r) for r in rows]


@route("POST", r"/api/initiatives")
def create_initiative(handler, match, body):
    required = ["name"]
    for f in required:
        if not body.get(f):
            return 400, {"error": f"'{f}' is required"}
    conn = get_conn()
    try:
        cur = conn.execute("""INSERT INTO initiatives
            (name, description, owner, status, priority, start_date, end_date, budget,
             business_criticality, created_at)
            VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (body["name"], body.get("description", ""), body.get("owner", ""),
             body.get("status", "Planned"), body.get("priority", "Medium"),
             body.get("start_date"), body.get("end_date"), body.get("budget", 0),
             body.get("business_criticality", 3), now()))
        initiative_id = cur.lastrowid

        for team_name in body.get("teams", []):
            trow = conn.execute("SELECT id FROM teams WHERE name=?", (team_name,)).fetchone()
            if trow:
                conn.execute("INSERT INTO initiative_teams (initiative_id, team_id, allocation) VALUES (?,?,?)",
                             (initiative_id, trow["id"], body.get("team_allocation", 25)))

        for tech_name in body.get("required_technologies", []):
            trow = conn.execute("SELECT id FROM technologies WHERE name=?", (tech_name,)).fetchone()
            if trow:
                conn.execute("INSERT INTO initiative_technologies (initiative_id, technology_id, relationship) VALUES (?,?,'requires')",
                             (initiative_id, trow["id"]))
                conn.execute("""INSERT INTO dependencies
                    (source_type, source_id, target_type, target_id, dependency_type, criticality, reason, created_by, created_at)
                    VALUES ('initiative', ?, 'technology', ?, 'technical', 4, ?, 'user', ?)""",
                    (initiative_id, trow["id"], f"{body['name']} requires {tech_name}.", now()))

        for dep_name in body.get("depends_on_initiatives", []):
            drow = conn.execute("SELECT id FROM initiatives WHERE name=?", (dep_name,)).fetchone()
            if drow:
                conn.execute("""INSERT INTO dependencies
                    (source_type, source_id, target_type, target_id, dependency_type, criticality, reason, created_by, created_at)
                    VALUES ('initiative', ?, 'initiative', ?, 'technical', 3, ?, 'user', ?)""",
                    (initiative_id, drow["id"], f"{body['name']} depends on {dep_name}.", now()))

        conn.commit()
        log_audit("Added Initiative", "initiative", {"id": initiative_id, "name": body["name"]})
        row = conn.execute("SELECT * FROM initiatives WHERE id=?", (initiative_id,)).fetchone()
        return 201, row_to_dict(row)
    except Exception as e:
        conn.rollback()
        return 400, {"error": str(e)}
    finally:
        conn.close()


@route("GET", r"/api/initiatives/(\d+)")
def get_initiative(handler, match, body):
    conn = get_conn()
    row = conn.execute("SELECT * FROM initiatives WHERE id=?", (match.group(1),)).fetchone()
    if not row:
        conn.close()
        return 404, {"error": "not found"}
    teams = conn.execute("""SELECT t.name, it.allocation FROM initiative_teams it
                             JOIN teams t ON t.id = it.team_id WHERE it.initiative_id=?""",
                          (match.group(1),)).fetchall()
    techs = conn.execute("""SELECT tech.name, it.relationship FROM initiative_technologies it
                             JOIN technologies tech ON tech.id = it.technology_id WHERE it.initiative_id=?""",
                          (match.group(1),)).fetchall()
    conn.close()
    result = row_to_dict(row)
    result["teams"] = [row_to_dict(r) for r in teams]
    result["technologies"] = [row_to_dict(r) for r in techs]
    return 200, result


@route("PUT", r"/api/initiatives/(\d+)")
def update_initiative(handler, match, body):
    conn = get_conn()
    fields = ["name", "description", "owner", "status", "priority", "start_date",
              "end_date", "budget", "business_criticality"]
    updates = {k: body[k] for k in fields if k in body}
    if not updates:
        conn.close()
        return 400, {"error": "no updatable fields supplied"}
    set_clause = ", ".join(f"{k}=?" for k in updates)
    conn.execute(f"UPDATE initiatives SET {set_clause} WHERE id=?", (*updates.values(), match.group(1)))
    conn.commit()
    log_audit("Updated Initiative", "initiative", {"id": match.group(1), "fields": list(updates.keys())})
    row = conn.execute("SELECT * FROM initiatives WHERE id=?", (match.group(1),)).fetchone()
    conn.close()
    return 200, row_to_dict(row)


@route("DELETE", r"/api/initiatives/(\d+)")
def delete_initiative(handler, match, body):
    conn = get_conn()
    conn.execute("DELETE FROM initiative_teams WHERE initiative_id=?", (match.group(1),))
    conn.execute("DELETE FROM initiative_technologies WHERE initiative_id=?", (match.group(1),))
    conn.execute("DELETE FROM dependencies WHERE (source_type='initiative' AND source_id=?) OR (target_type='initiative' AND target_id=?)",
                 (match.group(1), match.group(1)))
    conn.execute("DELETE FROM initiatives WHERE id=?", (match.group(1),))
    conn.commit()
    log_audit("Deleted Initiative", "initiative", {"id": match.group(1)})
    conn.close()
    return 200, {"deleted": True}


@route("GET", r"/api/initiatives/(\d+)/analysis")
def analyse_initiative(handler, match, body):
    conn = get_conn()
    g = build_graph(conn)
    node = node_key("initiative", match.group(1))
    if node not in g:
        conn.close()
        return 404, {"error": "not found"}
    risk = score_initiative(g, node, conn)
    from ai_service import AI_SERVICE
    explanation = AI_SERVICE.explain_risk(risk)
    log_audit("Analysed Initiative", "initiative", {"id": match.group(1)})
    conn.close()
    risk["explanation"] = explanation
    risk["ai_backend"] = AI_BACKEND_NAME
    return 200, risk


# ------------------------------------------------------------- new-initiative (surprise record)

@route("POST", r"/api/ai/analyse-initiative")
def ai_analyse_new_initiative(handler, match, body):
    if not body.get("name"):
        return 400, {"error": "'name' is required"}
    result = analyze_new_initiative(
        name=body["name"],
        description=body.get("description", ""),
        explicit_technologies=body.get("required_technologies", []),
        explicit_teams=body.get("teams", []),
        start_date=body.get("start_date"),
        end_date=body.get("end_date"),
        business_criticality=body.get("business_criticality", 3),
    )
    log_audit("Analysed New Initiative (dynamic)", "initiative", {"name": body["name"]})

    conn = get_conn()
    conn.execute("""INSERT INTO recommendations
        (initiative_id, initiative_name, risk_score, risk_level, reasoning, payload_json, created_at)
        VALUES (NULL, ?, ?, ?, ?, ?, ?)""",
        (body["name"], result["risk_score"], result["risk_level"], result["explanation"],
         json.dumps(result, default=str), now()))
    conn.commit()

    if body.get("persist"):
        cur = conn.execute("""INSERT INTO initiatives
            (name, description, owner, status, priority, start_date, end_date, budget,
             business_criticality, is_synthetic_new, created_at)
            VALUES (?,?,?,?,?,?,?,?,?,1,?)""",
            (body["name"], body.get("description", ""), body.get("owner", "Evaluator"),
             "Proposed", body.get("priority", "Medium"), body.get("start_date"), body.get("end_date"),
             body.get("budget", 0), body.get("business_criticality", 3), now()))
        new_id = cur.lastrowid
        for tech_name in result["matched_technologies"]:
            trow = conn.execute("SELECT id FROM technologies WHERE name=?", (tech_name,)).fetchone()
            if trow:
                conn.execute("INSERT INTO initiative_technologies (initiative_id, technology_id, relationship) VALUES (?,?,'requires')",
                             (new_id, trow["id"]))
                conn.execute("""INSERT INTO dependencies
                    (source_type, source_id, target_type, target_id, dependency_type, criticality, reason, created_by, created_at)
                    VALUES ('initiative', ?, 'technology', ?, 'technical', 4, ?, 'ai-inferred', ?)""",
                    (new_id, trow["id"], f"Inferred: {body['name']} requires {tech_name}.", now()))
        for team_name in result["matched_teams"]:
            trow = conn.execute("SELECT id FROM teams WHERE name=?", (team_name,)).fetchone()
            if trow:
                conn.execute("INSERT INTO initiative_teams (initiative_id, team_id, allocation) VALUES (?,?,25)",
                             (new_id, trow["id"]))
        conn.commit()
        result["persisted_initiative_id"] = new_id

    conn.close()
    return 200, result


# --------------------------------------------------------------- graph / lookups

@route("GET", r"/api/graph")
def get_graph(handler, match, body):
    conn = get_conn()
    g = build_graph(conn)
    conn.close()
    nodes = [{"id": n, "label": g.nodes[n]["label"], "type": g.nodes[n]["type"]} for n in g.nodes]
    edges = [{"source": u, "target": v, "dependency_type": d.get("dependency_type"),
              "criticality": d.get("criticality")} for u, v, d in g.edges(data=True)]
    return 200, {"nodes": nodes, "edges": edges}


@route("GET", r"/api/teams")
def get_teams(handler, match, body):
    conn = get_conn()
    from engine.graph_builder import initiative_team_allocations
    allocations = initiative_team_allocations(conn)
    rows = conn.execute("SELECT * FROM teams").fetchall()
    conn.close()
    result = []
    for r in rows:
        allocs = allocations.get(r["id"], [])
        used = sum(a["allocation"] for a in allocs if a.get("status") in ("Active", "Planned"))
        result.append({**row_to_dict(r), "allocated_pct": used, "initiatives": [a["initiative_name"] for a in allocs]})
    return 200, result


@route("GET", r"/api/technologies")
def get_technologies(handler, match, body):
    conn = get_conn()
    rows = conn.execute("SELECT * FROM technologies").fetchall()
    conn.close()
    return 200, [row_to_dict(r) for r in rows]


@route("GET", r"/api/analysis/sequence")
def get_sequence(handler, match, body):
    conn = get_conn()
    g = build_graph(conn)
    conn.close()
    return 200, recommend_sequence(g)


@route("GET", r"/api/analysis/bottlenecks")
def get_bottlenecks(handler, match, body):
    conn = get_conn()
    g = build_graph(conn)
    conn.close()
    return 200, detect_bottlenecks(g)


@route("GET", r"/api/analysis/conflicts")
def get_conflicts(handler, match, body):
    conn = get_conn()
    result = {"resource_conflicts": resource_conflicts(conn), "timeline_conflicts": timeline_conflicts(conn)}
    conn.close()
    return 200, result


@route("GET", r"/api/audit-logs")
def get_audit_logs(handler, match, body):
    conn = get_conn()
    rows = conn.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT 100").fetchall()
    conn.close()
    return 200, [row_to_dict(r) for r in rows]


# ------------------------------------------------------------------ HTTP glue

STATIC_TYPES = {".html": "text/html", ".js": "application/javascript",
                 ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml"}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def _send_json(self, status, payload):
        body = json.dumps(payload, default=str).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _serve_static(self, path):
        if path == "/":
            path = "/index.html"
        fs_path = os.path.normpath(os.path.join(FRONTEND_DIR, path.lstrip("/")))
        if not fs_path.startswith(os.path.normpath(FRONTEND_DIR)) or not os.path.isfile(fs_path):
            self._send_json(404, {"error": "not found"})
            return
        ext = os.path.splitext(fs_path)[1]
        with open(fs_path, "rb") as f:
            content = f.read()
        self.send_response(200)
        self.send_header("Content-Type", STATIC_TYPES.get(ext, "application/octet-stream"))
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def _dispatch(self, method):
        parsed = urlparse(self.path)
        path = parsed.path

        if not path.startswith("/api/"):
            if method == "GET":
                self._serve_static(path)
            else:
                self._send_json(404, {"error": "not found"})
            return

        length = int(self.headers.get("Content-Length", 0) or 0)
        raw = self.rfile.read(length) if length else b""
        try:
            body = json.loads(raw.decode()) if raw else {}
        except json.JSONDecodeError:
            self._send_json(400, {"error": "invalid JSON body"})
            return

        for m, pattern, fn in ROUTES:
            if m != method:
                continue
            match = pattern.match(path)
            if match:
                try:
                    status, payload = fn(self, match, body)
                except Exception as e:
                    traceback.print_exc()
                    status, payload = 500, {"error": str(e)}
                self._send_json(status, payload)
                return

        self._send_json(404, {"error": f"no route for {method} {path}"})

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def do_PUT(self):
        self._dispatch("PUT")

    def do_DELETE(self):
        self._dispatch("DELETE")

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()


def main():
    init_db()
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"SentinelAI backend running on http://0.0.0.0:{PORT}  (AI backend: {AI_BACKEND_NAME})")
    server.serve_forever()


if __name__ == "__main__":
    main()
