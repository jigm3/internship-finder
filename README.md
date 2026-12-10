# Internship Finder

Finds 2027 internships in health, health-tech, and healthcare finance that an undergrad
(graduating May 2028) can apply to in NYC, Philly, NJ, California, Boston, Chicago, Seattle,
or remote, and lists them on a dashboard with links, fit tiers, and application status.

**Dashboard:** GitHub Pages from `/docs`. **Refresh:** GitHub Actions every 4 hours.

## How it works

1. **Collect.** `finder/sources.py` pulls [SimplifyJobs/Summer2027-Internships](https://github.com/SimplifyJobs/Summer2027-Internships)
   (structured JSON with degree levels and terms) and [zapplyjobs/Internships-2027](https://github.com/zapplyjobs/Internships-2027)
   (README tables; only the newest 100 per section are shown, so each run is merged into `data/store.json`).
2. **Filter.** `finder/filters.py` keeps listings in the target metros, open to bachelor's students,
   for terms between Spring 2027 and Spring 2028. It flags co-ops and roles that look freshman/sophomore-only.
3. **Score.** `finder/score.py` assigns a tier:
   - **A** health/biotech research, or software/data/AI in healthcare or life sciences
   - **B** other health-industry roles (business, operations, analytics, global health)
   - **C** healthcare-focused finance

   With an `ANTHROPIC_API_KEY` secret, Claude Haiku classifies companies and scores each new listing
   (results cached in `data/score_cache.json`, so each listing is scored once). Without a key, keyword rules run.
4. **Publish.** `finder/run.py` writes `docs/data.json`; `docs/index.html` renders it.

Statuses (To review / Interested / Applied / Skip) and notes are saved in your browser.
Use Export/Import on the dashboard to move them between devices.

## Setup

1. **Settings → Pages:** Source "Deploy from a branch", branch `main`, folder `/docs`.
2. **Settings → Secrets and variables → Actions:**
   - `ANTHROPIC_API_KEY` (optional, recommended): better tiers and a one-line "why it fits" per listing.
   - `SCORING_PROFILE` (optional): your profile text for scoring. Overrides `profile.md`;
     use it if this repo is public and you'd rather not publish the profile.
3. **Actions → Update listings → Run workflow** for the first refresh.

Run locally: `pip install -r requirements.txt && python -m finder.run`, then open `docs/index.html`
through a local server (`python -m http.server -d docs`).

## Data credits

Listings come from [SimplifyJobs](https://github.com/SimplifyJobs/Summer2027-Internships) and
[Zapply Internships 2027](https://github.com/zapplyjobs/Internships-2027) (data by Zapply). Tiers are
automated estimates; check each posting before applying. This is a personal tool and does not
republish listings to other job boards or feeds.

## Applying (Phase 2: apply-assist)

Applications are filled by Claude in your own Chrome and **you click Submit**. Nothing is submitted
automatically.

1. On the dashboard, click **Apply with Claude** on a listing (or mark several Interested and click
   **Copy Interested for Claude**). This copies a request to your clipboard.
2. Paste it into a Claude chat in the same Claude Project. The apply-assist skill:
   reads your apply profile (Project doc `claude/apply-profile.md`) and the posting, checks eligibility,
   drafts tailored answers for you to approve, fills the form in Chrome (uploading the right resume
   from the Project), and stops at the final review page.
3. You check the form, tick any certification boxes, and click Submit. Claude logs it to
   `claude/applications-log.md`; set the listing to Applied on the dashboard.

Your profile and resumes live in the Claude Project, not in this repo.
