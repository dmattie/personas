# AI Customer-Interview Simulator

A Streamlit app where students practice customer-discovery interview technique
against a simulated customer persona (Google Gemini). Students enter a shared
class passphrase and their name, pick a persona, chat, and download a
transcript to submit for grading. No student accounts, no student API keys —
the app holds one shared Gemini key server-side.

## For students

1. Open the app URL your instructor gives you.
2. Enter the class passphrase and your name.
3. Pick who you're interviewing from the dropdown and read the briefing in
   the sidebar — that's everything you "know" going in.
4. Interview them: ask open-ended questions, probe, listen. You have a
   limited number of turns (shown in the sidebar), so don't waste them on
   yes/no questions.
5. When you're done, click **Download transcript** in the sidebar and submit
   that file.

## For instructors: local setup

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Copy the secrets template and fill in real values:
   ```bash
   cp .streamlit/secrets.toml.example .streamlit/secrets.toml
   ```
   Edit `.streamlit/secrets.toml` and set `GEMINI_API_KEY` and
   `CLASS_PASSPHRASE`. This file is git-ignored — it will never be committed.
3. Run locally:
   ```bash
   streamlit run app.py
   ```

## For instructors: deploying to Streamlit Community Cloud

1. Push this repo to a **public** GitHub repo (Community Cloud requires a
   public repo on the free tier). `.streamlit/secrets.toml` is git-ignored,
   so your real key and passphrase never leave your machine via git.
2. Go to https://share.streamlit.io, sign in, and deploy `app.py` from that
   repo.
3. In the deployed app's **Settings → Secrets**, paste in:
   ```toml
   GEMINI_API_KEY = "..."
   CLASS_PASSPHRASE = "..."
   ```
   (See `.streamlit/secrets.toml.example` for the full format, including the
   optional Sheets logging block.)
4. In Google AI Studio / Cloud Console, **enable billing** on the Gemini
   project before class — this moves you from the free tier (~10 requests/
   minute) to Tier 1 (150–300 RPM), which matters with ~30 students hitting
   the app at once. **Set a budget cap and alert** so a runaway session can't
   run up a real bill.
5. If 30 concurrent users ever strain the shared 1 GB RAM limit, submit
   Streamlit's educational resource-increase request form from the app
   dashboard.

## Changing or adding personas

Each persona lives in its own file in `personas/`. `personas/dana_bakery.py`
and `personas/jess_freelancer.py` are two working examples — copy one as a
template.

Each persona module defines:

- `PERSONA_ID` — a short unique slug.
- `PERSONA_LABEL` — the text shown in the student's dropdown.
- `PERSONA_PUBLIC` — the briefing shown to students (`name`, `role`,
  `scenario`). Only this is ever visible to students.
- `PERSONA_SYSTEM_PROMPT` — the full character sheet sent to Gemini,
  including hidden pain points the persona should only reveal in response to
  good, open-ended questioning. **Never shown to students.**

To add a new persona:

1. Copy `personas/dana_bakery.py` to a new file, e.g. `personas/acme_persona.py`.
2. Edit the four fields above for your new customer.
3. Register it in `personas/__init__.py`: add the import and add the module
   to the `_MODULES` list.

No changes to `app.py` are needed — the dropdown picks up personas
automatically from the registry.

## Optional: instructor log via Google Sheets

By default, the app works with no Sheets setup at all — students just
download their own transcript. If you also want a durable copy of every
interview in one place:

1. Create a Google Cloud service account and download its JSON key.
2. Create a Google Sheet and share it (Editor access) with the service
   account's email address (`...@....iam.gserviceaccount.com`).
3. In the app's secrets (locally or in Streamlit Cloud), add the
   `[gcp_service_account]` table (the fields from the JSON key) and
   `SHEET_ID` (the ID from the sheet's URL) — see
   `.streamlit/secrets.toml.example` for the exact format.
4. Each completed interview (turn cap reached, or a student clicks
   Reset / New interview) appends a row: student name, timestamp, persona,
   turn count, full transcript.

If these secrets are absent, logging is silently skipped — nothing breaks.

## Notes on how it works

- The Gemini key and class passphrase live only in `st.secrets`, read at
  runtime. They are never written to the repo or shown to students.
- Conversation history lives in `st.session_state`; each turn rebuilds the
  full `contents` list from that history rather than relying on a stateful
  chat object surviving a Streamlit rerun.
- Only the persona's system prompt and the conversation turns are sent to
  Gemini — never the student's name or the class passphrase.
- API calls retry transient failures (`429` rate limits, `503` unavailable)
  with exponential backoff (1s, 2s, 4s + jitter). Auth/bad-request errors
  (`400`/`401`/`403`) are not retried and surface as a configuration error.
- The interview turn cap defaults to 40 student turns (`MAX_STUDENT_TURNS` in
  `app.py`); the model is `gemini-2.5-flash` (`MODEL_NAME` in `llm.py`) —
  both are single constants, easy to change.
