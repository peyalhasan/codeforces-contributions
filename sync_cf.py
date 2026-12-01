import json
import os
import subprocess
import urllib.request
from datetime import datetime, timezone

HANDLE = os.environ.get("CF_HANDLE", "PeyalHasan")
ONLY_ACCEPTED = os.environ.get("CF_ONLY_ACCEPTED", "true").lower() == "true"
LOG_FILE = "submissions.log"


def load_seen_ids(path: str) -> set[int]:
    """Load already-committed Codeforces submission IDs from the log file."""
    seen: set[int] = set()
    if not os.path.exists(path):
        return seen
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                seen.add(int(line.split(" | ", 1)[0]))
    return seen


def main() -> None:
    """Fetch Codeforces submissions and create backdated commits for new ones."""
    url = f"https://codeforces.com/api/user.status?handle={HANDLE}"
    with urllib.request.urlopen(url, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    if data.get("status") != "OK":
        raise RuntimeError(f"Codeforces API error: {data}")

    seen_ids = load_seen_ids(LOG_FILE)
    submissions = list(reversed(data["result"]))
    created = 0

    for sub in submissions:
        if ONLY_ACCEPTED and sub.get("verdict") != "OK":
            continue
        sub_id = int(sub["id"])
        if sub_id in seen_ids:
            continue

        ts = int(sub["creationTimeSeconds"])
        iso_date = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        prob = sub.get("problem", {})
        prob_label = f"{prob.get('contestId', '?')}{prob.get('index', '')} - {prob.get('name', 'Unknown')}"
        verdict = sub.get("verdict", "UNKNOWN")

        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"{sub_id} | {iso_date} | {verdict} | {prob_label}\n")

        env = {**os.environ, "GIT_AUTHOR_DATE": iso_date, "GIT_COMMITTER_DATE": iso_date}
        subprocess.run(["git", "add", LOG_FILE], check=True)
        subprocess.run(
            ["git", "commit", "-m", f"CF: {prob_label} ({verdict})"],
            env=env,
            check=True,
            stdout=subprocess.DEVNULL,
        )
        seen_ids.add(sub_id)
        created += 1

    print(f"Created {created} commits.")


if __name__ == "__main__":
    main()
