"""AI Customer-Interview Simulator.

Streamlit app: passphrase/name gate -> persona briefing -> chat with a
simulated customer persona (Gemini) -> transcript download.
"""

import re
from datetime import datetime

import streamlit as st

from llm import BusyError, ConfigError, generate_reply, get_client
from personas import REGISTRY
from sheets import log_interview, sheets_configured

MAX_STUDENT_TURNS = 40
LOGO_PATH = "img/logo.png"
LOGO_WIDTH = 160

st.set_page_config(page_title="BSAD 335 — Consumer Behaviour", page_icon="🗣️")

get_cached_client = st.cache_resource(show_spinner=False)(get_client)


def render_header() -> None:
    col_logo, col_title = st.columns([1, 4], vertical_alignment="center")
    with col_logo:
        st.image(LOGO_PATH, width=LOGO_WIDTH)
    with col_title:
        st.markdown("## BSAD 335 — Consumer Behaviour")
        st.caption("Customer Discovery Interview Simulator")


# --- Configuration check -----------------------------------------------

def _missing_secrets() -> list[str]:
    missing = []
    if not st.secrets.get("GEMINI_API_KEY"):
        missing.append("GEMINI_API_KEY")
    if not st.secrets.get("CLASS_PASSPHRASE"):
        missing.append("CLASS_PASSPHRASE")
    return missing


missing = _missing_secrets()
if missing:
    st.error(
        "This app isn't configured yet. Missing secret(s): "
        + ", ".join(missing)
        + ". An instructor needs to set these in the Streamlit app's Settings → Secrets."
    )
    st.stop()


# --- Gate screen ---------------------------------------------------------

def render_gate() -> None:
    render_header()
    st.write("Enter the class passphrase and your name to begin.")
    with st.form("gate_form"):
        passphrase = st.text_input("Class passphrase", type="password")
        name = st.text_input("Your name")
        persona_label = st.selectbox("Who would you like to interview?", list(REGISTRY.keys()))
        submitted = st.form_submit_button("Start Interview")

    if not submitted:
        return

    if passphrase != st.secrets["CLASS_PASSPHRASE"]:
        st.error("Incorrect passphrase.")
        return
    if not name.strip():
        st.error("Please enter your name.")
        return

    st.session_state.authenticated = True
    st.session_state.student_name = name.strip()
    st.session_state.persona_label = persona_label
    st.session_state.messages = []
    st.session_state.logged = False
    st.rerun()


if not st.session_state.get("authenticated"):
    render_gate()
    st.stop()


# --- Helpers ---------------------------------------------------------------

def sanitize_filename(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", name.strip())
    return cleaned or "student"


def build_transcript(student_name: str, persona_public: dict, messages: list[dict]) -> str:
    lines = [
        "Customer Discovery Interview Transcript",
        f"Student: {student_name}",
        f"Interviewee persona: {persona_public['name']} ({persona_public['role']})",
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "-" * 60,
        "",
    ]
    for m in messages:
        speaker = student_name if m["role"] == "user" else persona_public["name"]
        lines.append(f"{speaker}: {m['text']}")
        lines.append("")
    return "\n".join(lines)


def reset_session() -> None:
    for key in list(st.session_state.keys()):
        del st.session_state[key]


# --- Main chat screen --------------------------------------------------

persona = REGISTRY[st.session_state.persona_label]
public = persona["public"]
client = get_cached_client(st.secrets["GEMINI_API_KEY"])

# Whether to disable the chat input for this render, based on turns completed
# going into this run (a fresh turn processed below is still allowed through).
cap_reached = sum(1 for m in st.session_state.messages if m["role"] == "user") >= MAX_STUDENT_TURNS

render_header()

for m in st.session_state.messages:
    with st.chat_message("user" if m["role"] == "user" else "assistant"):
        st.write(m["text"])

if cap_reached:
    st.info("You've reached the interview limit for this session. Please download your transcript.")

prompt = st.chat_input(
    "Ask your next question..." if not cap_reached else "Interview limit reached",
    disabled=cap_reached,
)

if prompt:
    st.session_state.messages.append({"role": "user", "text": prompt})
    with st.chat_message("user"):
        st.write(prompt)

    with st.chat_message("assistant"):
        with st.spinner("..."):
            try:
                reply = generate_reply(client, persona["system_prompt"], st.session_state.messages)
                st.session_state.messages.append({"role": "model", "text": reply})
                st.write(reply)
            except ConfigError as exc:
                st.session_state.messages.pop()  # drop the unanswered user turn
                st.error(f"Configuration error: {exc}")
            except BusyError as exc:
                st.session_state.messages.pop()  # drop the unanswered user turn; doesn't count against cap
                st.warning(str(exc))

# Sidebar is rendered after the chat turn above so the turn count, transcript,
# and download button always reflect this run's latest exchange.
turns_used = sum(1 for m in st.session_state.messages if m["role"] == "user")
transcript_text = build_transcript(st.session_state.student_name, public, st.session_state.messages)

if turns_used >= MAX_STUDENT_TURNS and not st.session_state.logged:
    log_interview(st.session_state.student_name, st.session_state.persona_label, turns_used, transcript_text)
    st.session_state.logged = True

with st.sidebar:
    st.subheader("Briefing")
    st.markdown(f"**Interviewee:** {public['name']}")
    st.markdown(f"**Role:** {public['role']}")
    st.markdown(public["scenario"])
    st.divider()
    st.caption(f"Turns used: {turns_used}/{MAX_STUDENT_TURNS}")
    if not sheets_configured():
        st.caption("Instructor log: not configured (optional).")
    st.divider()
    st.download_button(
        "Download transcript",
        data=transcript_text,
        file_name=f"transcript_{sanitize_filename(st.session_state.student_name)}_"
        f"{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
        mime="text/plain",
        disabled=not st.session_state.messages,
    )
    if st.button("Reset / New interview"):
        if st.session_state.messages and not st.session_state.logged:
            log_interview(
                st.session_state.student_name, st.session_state.persona_label, turns_used, transcript_text
            )
        reset_session()
        st.rerun()
