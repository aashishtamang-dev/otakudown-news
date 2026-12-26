# OtakuDown -> Discord (free, 24/7, no PC)

Posts new [OtakuDown](https://otakudown.com/) articles into a Discord channel
using a webhook, run automatically on **GitHub Actions** (GitHub's free
servers — your computer stays off).

## What's in here
- `poster.py` — checks the OtakuDown RSS feed and posts new articles.
- `requirements.txt` — the two Python libraries it needs.
- `.github/workflows/post.yml` — runs `poster.py` every 5 minutes on GitHub.

## One-time setup (about 5 minutes)

### 1. Make a Discord webhook
- In your Discord server, open the **channel** you want posts in.
- *Edit Channel* -> *Integrations* -> *Webhooks* -> *New Webhook*.
- Name it (e.g. "OtakuDown"), optionally give it an avatar.
- **Copy the Webhook URL.**

### 2. Put these files in a GitHub repo
- Create a **free GitHub account** if you don't have one.
- Create a new **private** repository.
- Upload these three items into it:
  - `poster.py`
  - `requirements.txt`
  - `.github/workflows/post.yml`  (keep the folder structure)
- You do **not** edit any code — the webhook goes in as a secret (next step).

### 3. Add the webhook as a secret
- In the repo: *Settings* -> *Secrets and variables* -> *Actions* -> *New repository secret*.
- Name: `DISCORD_WEBHOOK_URL`
- Secret: paste your webhook URL from step 1.

### 4. Turn it on
- Go to the *Actions* tab, find "OtakuDown to Discord", and **Enable** it.
- Click *Run workflow* once to test. Within a minute, new OtakuDown
  articles will start appearing in your channel.

## Notes
- Posts only **new** articles — it remembers what it sent in `seen.json`.
- If GitHub ever disables the schedule (rare, after long inactivity), just
  re-enable it from the Actions tab.
- Want it faster than every 5 min, or a real "Online" bot account instead
  of a webhook? Ask and I'll adjust.
