# Codeforces Contributions Sync

Mirrors Codeforces submission activity for handle `PeyalHasan` onto the GitHub contribution graph for `peyalhasan`.

## Setup & Push

1. Create an empty repository named `codeforces-contributions` under `https://github.com/peyalhasan` (do not initialize it with a README).
2. Push this local repository to GitHub:
   ```bash
   git push -u origin main
   ```

## How It Works

- `sync_cf.ps1` (Windows PowerShell) and `sync_cf.py` (Python / GitHub Actions) query `https://codeforces.com/api/user.status?handle=PeyalHasan`.
- New accepted (`OK`) submissions are appended to `submissions.log` and committed with `GIT_AUTHOR_DATE` and `GIT_COMMITTER_DATE` matching the Codeforces submission timestamp.
- `.github/workflows/sync.yml` runs automatically once a day (and can be triggered manually from the **Actions** tab) to keep future submissions in sync.
