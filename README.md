<div align="center">

# iTa'leEM Real-Time Activity Notifier

<img src="https://readme-typing-svg.demolab.com?font=Inter&weight=600&size=20&duration=3200&pause=1200&color=4F46E5&center=true&vCenter=true&width=580&lines=Instant+IIUM+iTa'leEM+alerts+straight+to+your+inbox;Bypass+Moodle's+30-minute+forum+email+delay;Announcements%2C+Assignments%2C+Quizzes+%26+Resources;Runs+24%2F7+for+free+on+GitHub+Actions" alt="Typing SVG" />

<p>
  <img src="https://img.shields.io/badge/IIUM-iTa'leEM-4F46E5?style=for-the-badge&logo=moodle&logoColor=white" alt="IIUM iTa'leEM" />
  <img src="https://img.shields.io/badge/Python-3.12+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.12+" />
  <img src="https://img.shields.io/badge/GitHub_Actions-24%2F7_Free-2088FF?style=for-the-badge&logo=githubactions&logoColor=white" alt="GitHub Actions" />
  <img src="https://img.shields.io/badge/Gmail-SMTP-EA4335?style=for-the-badge&logo=gmail&logoColor=white" alt="Gmail SMTP" />
</p>

<p>
  <a href="https://github.com/tepjey/italeem-notifier/stargazers"><img src="https://img.shields.io/github/stars/tepjey/italeem-notifier?style=flat-square" alt="Stars" /></a>
  <a href="https://github.com/tepjey/italeem-notifier/network/members"><img src="https://img.shields.io/github/forks/tepjey/italeem-notifier?style=flat-square" alt="Forks" /></a>
  <a href="https://github.com/tepjey/italeem-notifier/actions/workflows/poll.yml"><img src="https://img.shields.io/github/actions/workflow/status/tepjey/italeem-notifier/poll.yml?style=flat-square&label=Poller" alt="Workflow Status" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/tepjey/italeem-notifier?style=flat-square" alt="MIT License" /></a>
</p>

</div>

---

## Why Do Official iTa'leEM Emails Arrive ~31 Minutes Late?

IIUM's **iTa'leEM** runs on Moodle, which holds forum notification emails for **30 minutes** (`maxeditingtime`) in case a lecturer edits their post. If a lecturer posts an online class link at `9:46 AM`, Moodle doesn't email you until `10:17 AM`.

However, the post is **published and readable immediately** via Moodle's Web Services API. This tool polls your enrolled courses automatically and emails you a clean, self-contained HTML card right away — so you don't even have to open iTa'leEM to read it or join class.

---

## What You Get in Your Inbox

| Activity Type | Details Included in Email |
| :--- | :--- |
| **Forum Announcements & Posts** | Full formatted message, lecturer name, MYT (`UTC+8`) timestamp, **Quick Join** button for Google Meet / Zoom / Teams, and attachments |
| **Assignments** | Instructions, Opens & Due Date (`MYT`), Cut-off Date, and attached briefs/templates |
| **Quizzes** | Description, Opens / Closes window (`MYT`), time limit, and allowed attempts |
| **Resources & Files** | New slides, PDFs, folders, pages, and external URLs with file sizes |
| **Group Self-Selections** | Title, section, description, and direct link to pick your group |

- **Direct Attachments + Download Links:** Files under `5 MB` (`12 MB` max per email) are attached directly **and** linked cleanly (with your `wstoken` stripped). Want zero Gmail storage used? Set `ATTACH_FILES=false` in GitHub Variables.
- **No Inbox Flooding:** On the first run, all existing activities are marked as seen in your private Gist, and you receive one **"iTa'leEM Notifier Connected"** confirmation email.

---

## Tech Stack

<p align="center">
  <img src="https://skillicons.dev/icons?i=py,githubactions,gmail,git" alt="Tech Stack" />
</p>

---

## Setup Guide for IIUM Students (3 Secrets, No Coding Needed!)

You can deploy this **100% in the cloud for free** by forking this repository. Keeping your fork **public** gives you unlimited free GitHub Actions minutes while keeping all your tokens and passwords encrypted in **GitHub Secrets**.

### Step 1: Fork This Repository

Click **Fork** (top right) to create your own copy at `https://github.com/<your-username>/italeem-notifier`.

---

### Step 2: Get Your `ITALEEM_TOKEN`

1. Log in to **[italeemc.iium.edu.my](https://italeemc.iium.edu.my)** in Chrome or Edge.
2. Press **F12** → open the **Console** tab.
   *(If Chrome/Edge blocks pasting, type `allow pasting` and press **Enter** first.)*
3. Paste and press **Enter**:
   ```js
   window.location.href = "https://italeemc.iium.edu.my/admin/tool/mobile/launch.php?service=moodle_mobile_app&passport=italeem123&urlscheme=moodlemobile"
   ```
4. Copy the `moodlemobile://token=...` link from the red console message — you can paste the whole `moodlemobile://token=...` string directly as `ITALEEM_TOKEN` (the tool decodes it automatically!).

---

### Step 3: Get a Gmail App Password (`GMAIL_APP_PASSWORD`)

1. Go to [myaccount.google.com/security](https://myaccount.google.com/security) and ensure **2-Step Verification** is **ON**.
2. Open [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords).
3. Create an app password named `iTa'leEM Notifier` and copy the 16-character password.

---

### Step 4: Add 3 Encrypted Secrets & Start Polling

In your forked repo, go to **Settings → Secrets and variables → Actions → New repository secret** and add these **3 secrets**:

| Secret Name | Value |
| :--- | :--- |
| `ITALEEM_TOKEN` | Your `moodlemobile://token=...` link (or 32-char token) from Step 2 |
| `GMAIL_USER` | Your Gmail address (sends & receives the alerts) |
| `GMAIL_APP_PASSWORD` | Your 16-character Gmail App Password from Step 3 |

*(Optional: add `NOTIFY_EMAIL` if you want alerts delivered to a different inbox like Yahoo/Outlook.)*

Then go to **Actions → Poll iTa'leEM Activities → Run workflow** once:
- It seeds all existing activities (so you won't get spammed) and sends your **"iTa'leEM Notifier Connected"** confirmation email.
- From then on, it runs automatically **every 5 minutes, 24/7**!

---

## Optional Upgrades

### Persistent Private Gist State (Recommended for Long-Term Use)
By default, GitHub Actions saves your seen-activity history in its built-in cache (zero setup, works automatically). If you want permanent cloud state that never expires:
1. Create a **secret gist** at [gist.github.com](https://gist.github.com) named `italeem_state.json` with `{}` inside, and copy its **Gist ID** from the URL.
2. Create a GitHub token with the `gist` scope (`GIST_TOKEN`).
3. Add `GIST_ID` and `GIST_TOKEN` to your repository's **Actions Secrets**.

### Faster Exact 2-Minute Polling (via cron-job.org)
GitHub's built-in `schedule` runs every 5 minutes and can occasionally have 3–10 min queue delays. For exact **2-minute** polling:
1. Create a Fine-grained GitHub PAT scoped **only** to your `italeem-notifier` fork with **Actions: Read and write**.
2. On [cron-job.org](https://cron-job.org), create a job every **2 minutes** (`*/2 * * * *`):
   - **URL:** `https://api.github.com/repos/<your-username>/italeem-notifier/actions/workflows/poll.yml/dispatches`
   - **Method:** `POST`
   - **Headers:**
     - `Authorization: Bearer <YOUR_ACTIONS_PAT>`
     - `Accept: application/vnd.github+json`
     - `Content-Type: application/json`
     - `User-Agent: cron-job-org`
   - **Body:** `{"ref":"main"}`

### Save Gmail Storage (Links Only)
Go to **Repo Settings → Secrets and variables → Actions → Variables** and add `ATTACH_FILES` = `false` to send download links without attaching files.

### Optional Course Filtering
Add a repository variable `COURSE_FILTER` (e.g. `BICS 2302,BICS 2306`) to monitor only specific courses.

---

## Running Locally (For Developers)

> **Note for IIUM Campus Wi-Fi:** IIUM Wi-Fi blocks outbound SMTP ports (`465` / `587`), so `--test-email` will time out locally on campus Wi-Fi unless you use a mobile hotspot/VPN. GitHub Actions runners do not have this restriction.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

```powershell
python -m src.main --check-token                # Verify token & list courses
python -m src.main --test-email                 # Send sample announcement email
python -m src.main --test-match "Assignment 2"  # Send live test email for a real item
python -m src.main --seed                       # Mark current items as seen
python -m src.main                              # Run a normal poll
python -m pytest -v                             # Run unit tests
```

---

## Contributing & License

- Contributions from IIUM students and developers are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.
- Licensed under the [MIT License](LICENSE) © 2026 A'THIF UZAIR.

