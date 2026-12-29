"""BiteLab's persistent, anonymous study database (PostgreSQL/Supabase)."""
import hashlib
import hmac
import json
import re
import uuid
from datetime import datetime, timezone

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

FREQUENCIES = ("Never", "Less than monthly", "1–3 times per month", "At least weekly")
ANSWERS = ("Strongly disagree", "Disagree", "Neutral", "Agree", "Strongly agree", "N/A")
TASKS = (
    {"address": "Home", "slot": "12:30–13:00", "handoff": "Leave at door", "payment": "Demo card"},
    {"address": "Office", "slot": "18:00–18:30", "handoff": "Meet at door", "payment": "Cash on delivery"},
)
ALLOWED = {k: tuple(t[k] for t in TASKS) for k in TASKS[0]}
SCHEMA = "bitelab_private"
SETTINGS = SCHEMA + ".study_settings"
SESSIONS = SCHEMA + ".study_sessions"


class StudyError(Exception):
    """Safe message to display to the participant or researcher."""


def now():
    return datetime.now(timezone.utc)


def order_for(seq):
    return ["A", "B"] if seq % 2 else ["B", "A"]


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def valid_token(token):
    return isinstance(token, str) and bool(re.fullmatch(r"[a-f0-9-]{36}", token, re.I))


def valid_number(value, low, high):
    return type(value) is int and low <= value <= high


def parse_trials(raw, seq):
    if not isinstance(raw, list) or len(raw) != 2:
        raise StudyError("Please complete both tasks and all required questionnaire items.")
    result = []
    for i, t in enumerate(raw):
        if not isinstance(t, dict):
            raise StudyError("Invalid checkout record.")
        if (t.get("task") != i or t.get("version") != order_for(seq)[i]
                or not valid_number(t.get("elapsedMs"), 1, 3_600_000)
                or not valid_number(t.get("interactions"), 1, 3000)
                or not valid_number(t.get("validationErrors"), 0, 1000)
                or not valid_number(t.get("hiddenMs"), 0, t["elapsedMs"])
                or not valid_number(t.get("restarts"), 0, 100)
                or not isinstance(t.get("fields"), dict)
                or any(t["fields"].get(k) not in vals for k, vals in ALLOWED.items())):
            raise StudyError("Invalid checkout record. Please complete both tasks.")
        fields = {k: t["fields"][k] for k in ALLOWED}
        incorrect = sum(fields[k] != TASKS[i][k] for k in fields)
        result.append({
            "version": t["version"], "task": i, "elapsedMs": t["elapsedMs"],
            "interactions": t["interactions"], "validationErrors": t["validationErrors"],
            "hiddenMs": t["hiddenMs"], "restarts": t["restarts"], "fields": fields,
            "incorrectFields": incorrect, "errors": t["validationErrors"] + incorrect,
            "success": incorrect == 0,
        })
    return result


def parse_questionnaire(raw):
    if (not isinstance(raw, dict) or raw.get("preference") not in ("Version A", "Version B", "No preference")
            or not isinstance(raw.get("comment"), str) or len(raw["comment"]) > 1500
            or not isinstance(raw.get("ratings"), dict)):
        raise StudyError("Please complete all required questionnaire items.")
    ratings = {}
    for i in range(2, 14):
        r = raw["ratings"].get(str(i))
        if not isinstance(r, dict) or any(r.get(v) not in ANSWERS for v in ("A", "B")):
            raise StudyError("Please complete all required questionnaire items.")
        ratings[str(i)] = {v: r[v] for v in ("A", "B")}
    return {"ratings": ratings, "preference": raw["preference"], "comment": raw["comment"].strip()}


def connect(dsn):
    return psycopg.connect(dsn, connect_timeout=10, row_factory=dict_row)


def initialize(dsn):
    """Create private schema only. No participant data is written during setup.
    Advisory lock prevents racing table creation on concurrent Streamlit startup.
    """
    with connect(dsn) as conn:
        conn.execute("SELECT pg_advisory_xact_lock(57128306)")
        conn.execute("CREATE SCHEMA IF NOT EXISTS bitelab_private")
        conn.execute("REVOKE ALL ON SCHEMA bitelab_private FROM PUBLIC")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS bitelab_private.study_settings(
                id smallint PRIMARY KEY CHECK(id = 1), collection_open bool NOT NULL DEFAULT false
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS bitelab_private.study_sessions(
                seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                code text UNIQUE NOT NULL, token_hash text UNIQUE NOT NULL,
                frequency text NOT NULL, created_at timestamptz NOT NULL,
                consent_version text NOT NULL, device text NOT NULL,
                completed_at timestamptz, trials jsonb, questionnaire jsonb
            )
        """)
        conn.execute("REVOKE ALL ON ALL TABLES IN SCHEMA bitelab_private FROM PUBLIC")
        conn.execute(f"INSERT INTO {SETTINGS} (id, collection_open) VALUES (1, false) ON CONFLICT (id) DO NOTHING")


def is_open(conn, lock=False):
    row = conn.execute(f"SELECT collection_open FROM {SETTINGS} WHERE id=1" + (" FOR UPDATE" if lock else "")).fetchone()
    return bool(row and row["collection_open"])


def authorized(provided, passphrase):
    return isinstance(provided, str) and len(provided) <= 256 and hmac.compare_digest(digest(provided), digest(passphrase))


def handle(dsn, passphrase, body):
    if not isinstance(body, dict) or len(json.dumps(body, ensure_ascii=False).encode("utf-8")) > 20000:
        raise StudyError("Invalid or oversized request.")
    action = body.get("action")
    if action in ("admin", "setCollection") and not authorized(body.get("passphrase"), passphrase):
        raise StudyError("Incorrect researcher passphrase.")
    if action not in ("status", "admin", "setCollection", "start", "withdraw", "submit"):
        raise StudyError("Unknown action.")
    with connect(dsn) as conn:
        if action == "status":
            return {"open": is_open(conn)}
        if action == "admin":
            rows = conn.execute(f"""
                SELECT seq, code, frequency, created_at, completed_at, device, trials, questionnaire
                FROM {SESSIONS} WHERE completed_at IS NOT NULL ORDER BY seq
            """).fetchall()
            pending = conn.execute(f"SELECT COUNT(*) AS count FROM {SESSIONS} WHERE completed_at IS NULL").fetchone()["count"]
            for row in rows:
                for k in ("created_at", "completed_at"):
                    row[k] = row[k].isoformat(timespec="milliseconds").replace("+00:00", "Z")
            return {"open": is_open(conn), "pending": pending, "rows": rows}
        if action == "setCollection":
            if type(body.get("open")) is not bool:
                raise StudyError("Invalid collection status.")
            conn.execute(f"UPDATE {SETTINGS} SET collection_open=%s WHERE id=1", (body["open"],))
            return {"open": body["open"]}
        if action == "start":
            if not is_open(conn, lock=True):
                raise StudyError("Data collection is currently closed.")
            if body.get("adult") is not True or body.get("consent") is not True or body.get("frequency") not in FREQUENCIES:
                raise StudyError("Consent, adult eligibility and experience are required.")
            count = conn.execute(f"SELECT COUNT(*) AS count FROM {SESSIONS}").fetchone()["count"]
            if count >= 500:
                raise StudyError("Study has reached its capacity. Contact the researcher.")
            token = str(uuid.uuid4())
            code = "BL-" + uuid.uuid4().hex[:8].upper()
            device = body.get("device") if body.get("device") in ("Mobile", "Tablet", "Desktop") else "Other"
            row = conn.execute(f"""
                INSERT INTO {SESSIONS} (code,token_hash,frequency,created_at,consent_version,device)
                VALUES (%s,%s,%s,%s,%s,%s) RETURNING seq
            """, (code, digest(token), body["frequency"], now(), "v1", device)).fetchone()
            return {"code": code, "token": token, "order": order_for(row["seq"])}
        if not valid_token(body.get("token")):
            raise StudyError("Check your private withdrawal code." if action == "withdraw" else "Invalid session.")
        token_hash = digest(body["token"])
        if action == "withdraw":
            if not is_open(conn, lock=True):
                raise StudyError("The collection period has closed; contact the researcher with your code.")
            result = conn.execute(f"DELETE FROM {SESSIONS} WHERE token_hash=%s", (token_hash,))
            if result.rowcount != 1:
                raise StudyError("No matching session found.")
            return {"ok": True}
        if action == "submit":
            row = conn.execute(f"SELECT seq,completed_at FROM {SESSIONS} WHERE token_hash=%s FOR UPDATE", (token_hash,)).fetchone()
            if not row:
                raise StudyError("This session no longer exists.")
            if row["completed_at"]:
                return {"ok": True, "duplicate": True}
            trials = parse_trials(body.get("trials"), row["seq"])
            questionnaire = parse_questionnaire(body.get("questionnaire"))
            conn.execute(f"""
                UPDATE {SESSIONS} SET trials=%s,questionnaire=%s,completed_at=%s
                WHERE token_hash=%s AND completed_at IS NULL
            """, (Jsonb(trials), Jsonb(questionnaire), now(), token_hash))
            return {"ok": True}
