"""Streamlit Community Cloud entrypoint for the original BiteLab study."""
from pathlib import Path
import os
import time

import streamlit as st
from backend import initialize, handle, StudyError

st.set_page_config(page_title="BiteLab | Checkout study", page_icon="🍴", layout="wide", initial_sidebar_state="collapsed")
st.markdown("""
    <style>
    .stMainBlockContainer,[data-testid="stMainBlockContainer"] {
      max-width:100% !important; width:100% !important; padding:0 !important;
    }
    [data-testid="stAppViewContainer"],[data-testid="stMain"] {background:#f5f7f4 !important;}
    [data-testid="stHeader"] {background:transparent !important; height:0 !important;}
    [data-testid="stMainBlockContainer"] > div {gap:0 !important;}
    </style>
""", unsafe_allow_html=True)

ROOT = Path(__file__).resolve().parent
def secret(name):
    try:
        return str(st.secrets[name])
    except (FileNotFoundError, KeyError):
        return os.environ.get(name, "")

@st.cache_resource(show_spinner=False)
def configure(dsn):
    initialize(dsn)
    return True

dsn = secret("DATABASE_URL")
passphrase = secret("RESEARCHER_PASSPHRASE")
configured = False
if dsn and len(passphrase) >= 12:
    try:
        configured = configure(dsn)
    except Exception:
        configured = False
# A missing database NEVER silently uses temporary local storage.
st.session_state.setdefault("bitelab_response", None)
st.session_state.setdefault("bitelab_auth_failures", 0)
st.session_state.setdefault("bitelab_auth_block_until", 0.0)

def process_request():
    event = st.session_state.get("bitelab")
    req = event.get("request") if hasattr(event, "get") else getattr(event, "request", None)
    if not isinstance(req, dict) or not isinstance(req.get("id"), str):
        return
    request_id = req["id"]
    old = st.session_state.get("bitelab_response")
    if old and old.get("id") == request_id:
        return
    body = req.get("body")
    action = body.get("action") if isinstance(body, dict) else None
    response = {"id": request_id, "ok": False}
    if not configured:
        response["error"] = "The research database is not configured or is unavailable. Contact the researcher."
    elif action in ("admin", "setCollection") and time.monotonic() < st.session_state.bitelab_auth_block_until:
        response["error"] = "Too many unsuccessful attempts. Wait 30 seconds before trying again."
    else:
        try:
            response.update(ok=True, data=handle(dsn, passphrase, body))
            if action in ("admin", "setCollection"):
                st.session_state.bitelab_auth_failures = 0
        except StudyError as e:
            response["error"] = str(e)
            if action in ("admin", "setCollection") and response["error"] == "Incorrect researcher passphrase.":
                st.session_state.bitelab_auth_failures += 1
                if st.session_state.bitelab_auth_failures >= 5:
                    st.session_state.bitelab_auth_block_until = time.monotonic() + 30
                    st.session_state.bitelab_auth_failures = 0
        except Exception:
            response["error"] = "The study database is unavailable. Please retry; your study answers remain on this device."
    st.session_state.bitelab_response = response

component = st.components.v2.component(
    "bitelab_checkout_study",
    html='<div class="bitelab-root"></div>',
    css=(ROOT / "frontend" / "style.css").read_text(encoding="utf-8"),
    js=(ROOT / "frontend" / "bundle.js").read_text(encoding="utf-8"),
    isolate_styles=True,
)
component(key="bitelab", data={"response": st.session_state.bitelab_response}, on_request_change=process_request)
