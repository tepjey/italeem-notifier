# Contributing to iTa'leEM Real-Time Activity Notifier

Thank you for helping make iTa'leEM notifications faster and better for IIUM students!

## Ways to Contribute

- **Report bugs** (e.g., an iTa'leEM activity type not rendering properly or an API change on `italeemc.iium.edu.my`) via [Issues](../../issues).
- **Suggest improvements** (better email UI, new activity types, clearer docs for non-IT students).
- **Submit Pull Requests** with bug fixes, tests, or documentation updates.

## Local Development Setup

```powershell
git clone https://github.com/tepjey/italeem-notifier.git
cd italeem-notifier
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Run the test suite before opening a PR:

```powershell
python -m pytest -v
```

## Security & Privacy Rules

- **Never** commit `.env`, `state.json`, `ITALEEM_TOKEN`, `GMAIL_APP_PASSWORD`, or `GIST_TOKEN`.
- **Never** log or display `wstoken` in email bodies, URLs, or console output.
- Keep pull requests focused and include unit tests in `tests/` for any new parsing or rendering behavior.
