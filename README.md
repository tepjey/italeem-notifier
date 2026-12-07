# iTa'leEM Real-Time Activity Notifier

A personal automation tool that polls **IIUM iTa'leEM** via Moodle Web Services and emails you **immediately** with a clean, self-contained HTML card whenever lecturers post:

- **Forum Announcements & Posts** (full message, author, MYT timestamp, **Quick Join** button for Google Meet / Zoom / Teams, and attachments)
- **Assignments** (instructions, due date, cut-off date, and attached briefs)
- **Quizzes** (open/close window, time limit, allowed attempts)
- **Resources & Files** (new slides, PDFs, folders, URLs, pages)
- **Group Self-Selections**

> **Why official iTa'leEM emails arrive ~31 minutes late:** Moodle holds forum notification emails for 30 minutes (`maxeditingtime`) in case the lecturer edits the post. The post itself is live on the Moodle API immediately.

---

## 1. Get Your Credentials

### A. Get your iTa'leEM Security Key (`ITALEEM_TOKEN`)
1. Log in to [italeem.iium.edu.my](https://italeem.iium.edu.my) in your browser.
2. Click your **Profile icon (top right) → Preferences → Security keys**.
3. Copy the key next to **Moodle mobile web service** (32-character hex string).
   *(If you don't see it, you can also obtain one via Moodle Mobile login or ask your admin.)*

### B. Get a Gmail App Password (`GMAIL_APP_PASSWORD`)
1. Go to [myaccount.google.com/security](https://myaccount.google.com/security) and ensure **2-Step Verification** is ON.
2. Search for **App passwords** (or visit `myaccount.google.com/apppasswords`).
3. Create one named `iTa'leEM Notifier` and copy the 16-character password.

---

## 2. Test Locally (Optional, Recommended)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Edit `.env` with your `ITALEEM_TOKEN`, `GMAIL_USER`, `GMAIL_APP_PASSWORD`, and `NOTIFY_EMAIL`, then run:

```powershell
# 1. Verify your iTa'leEM token & see monitored courses
python -m src.main --check-token

# 2. Send a sample announcement email to preview the UI
python -m src.main --test-email

# 3. Seed existing activities (marks current items as seen without spamming)
python -m src.main --seed

# 4. Run a normal poll
python -m src.main
```

---

## 3. Deploy 24/7 for Free on GitHub Actions (Public Repo + Encrypted Secrets)

1. **Create a Private GitHub Gist** (so your seen-activity history stays private):
   - Go to [gist.github.com](https://gist.github.com), name the file `italeem_state.json`, put `{}` as content, and click **Create secret gist**.
   - Copy the **Gist ID** from the URL (`https://gist.github.com/<username>/<GIST_ID>`).
2. **Create a GitHub Personal Access Token (`GIST_TOKEN`)**:
   - Go to **GitHub Settings → Developer settings → Personal access tokens → Fine-grained tokens** (or Classic token with only the `gist` scope).
   - If using a Fine-grained token, grant **Gists: Read and write** permission.
3. **Push this project to a Public GitHub Repository** (make sure `.env` and `state.json` are NOT committed — `.gitignore` already excludes them).
4. **Add Encrypted Secrets** in your repo's **Settings → Secrets and variables → Actions → New repository secret**:
   - `ITALEEM_TOKEN`
   - `GMAIL_USER`
   - `GMAIL_APP_PASSWORD`
   - `NOTIFY_EMAIL` (can be the same as `GMAIL_USER`)
   - `GIST_ID`
   - `GIST_TOKEN`
5. Go to the **Actions** tab → **Poll iTa'leEM Activities** → **Run workflow** once to seed your initial state and receive your confirmation email. After that, it runs automatically 24/7!

> **Tip for even faster (~2-minute) polling:** GitHub's built-in `schedule` runs every 5 minutes with occasional queue delay. If you want exact 2-minute polling, you can trigger the `workflow_dispatch` API endpoint from a free [cron-job.org](https://cron-job.org) job.
