
import json
import os
import re
import subprocess
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from bs4 import BeautifulSoup


HANDLE = os.environ.get("CF_HANDLE", "PeyalHasan")
ONLY_ACCEPTED = (
    os.environ.get("CF_ONLY_ACCEPTED", "true").lower() == "true"
)

LOG_FILE = Path("submissions.log")
OUTPUT_DIR = Path("Codeforces")

API_URL = "https://codeforces.com/api/user.status"


def request(url):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 CodeforcesSync/1.0"}
    )

    with urllib.request.urlopen(req, timeout=30) as response:
        return response.read()



def load_seen_ids():
    seen = set()

    if LOG_FILE.exists():
        with LOG_FILE.open("r", encoding="utf-8-sig") as file:
            for line in file:
                line = line.strip()

                if not line:
                    continue

                submission_id = line.split("|", 1)[0].strip()
                submission_id = submission_id.lstrip("\ufeff")

                if submission_id.isdigit():
                    seen.add(int(submission_id))
                else:
                    print(f"Skipping invalid log entry: {line}")

    return seen



def get_extension(language):
    lang = language.lower()

    extensions = [
        ("c++", ".cpp"),
        ("gnu c++", ".cpp"),
        ("cpp", ".cpp"),
        ("c#", ".cs"),
        ("csharp", ".cs"),
        ("java", ".java"),
        ("python", ".py"),
        ("pypy", ".py"),
        ("javascript", ".js"),
        ("node.js", ".js"),
        ("typescript", ".ts"),
        ("go", ".go"),
        ("rust", ".rs"),
        ("kotlin", ".kt"),
        ("swift", ".swift"),
        ("php", ".php"),
        ("ruby", ".rb"),
        ("scala", ".scala"),
        ("haskell", ".hs"),
        ("perl", ".pl"),
        ("pascal", ".pas"),
        ("delphi", ".pas"),
        ("c", ".c"),
    ]

    for keyword, extension in extensions:
        if keyword in lang:
            return extension

    return ".txt"


def slugify(value):
    value = re.sub(r"[^a-zA-Z0-9]+", "_", value)
    return value.strip("_") or "unknown"


def fetch_submissions():
    params = urllib.parse.urlencode({
        "handle": HANDLE,
        "from": 1,
        "count": 1000
    })

    url = f"{API_URL}?{params}"

    data = json.loads(request(url).decode("utf-8"))

    if data.get("status") != "OK":
        raise RuntimeError(f"Codeforces API error: {data}")

    return data["result"]


def fetch_source(submission):
    contest_id = submission.get("contestId")
    submission_id = submission["id"]

    if not contest_id:
        raise RuntimeError(
            f"Missing contest ID: {submission_id}"
        )

    url = (
        f"https://codeforces.com/contest/"
        f"{contest_id}/submission/{submission_id}"
    )

    html = request(url)
    soup = BeautifulSoup(html, "html.parser")

    source = soup.select_one("#program-source-text")

    if source is None:
        raise RuntimeError(
            f"Source code unavailable: {submission_id}"
        )

    return source.get_text()


def save_source(submission):
    problem = submission.get("problem", {})

    rating = problem.get("rating", "unrated")
    contest_id = submission.get("contestId", "unknown")
    index = problem.get("index", "unknown")
    name = problem.get("name", "Unknown")

    submission_id = submission["id"]

    language = submission.get(
        "programmingLanguage", "unknown"
    )

    extension = get_extension(language)

    folder = OUTPUT_DIR / str(rating)
    folder.mkdir(parents=True, exist_ok=True)

    filename = (
        f"{contest_id}_{slugify(index)}_"
        f"{slugify(name)}_{submission_id}{extension}"
    )

    path = folder / filename

    if path.exists():
        return path

    source = fetch_source(submission)

    path.write_text(source, encoding="utf-8")

    return path


def create_commit(submission, file_path, seen_ids):
    submission_id = int(submission["id"])

    timestamp = int(submission["creationTimeSeconds"])

    iso_date = datetime.fromtimestamp(
        timestamp,
        tz=timezone.utc
    ).strftime("%Y-%m-%dT%H:%M:%SZ")

    problem = submission.get("problem", {})

    label = (
        f"{problem.get('contestId', '?')}"
        f"{problem.get('index', '')} - "
        f"{problem.get('name', 'Unknown')}"
    )

    verdict = submission.get("verdict", "UNKNOWN")

    with LOG_FILE.open("a", encoding="utf-8") as file:
        file.write(
            f"{submission_id} | {iso_date} | "
            f"{verdict} | {label}\n"
        )

    env = {
        **os.environ,
        "GIT_AUTHOR_DATE": iso_date,
        "GIT_COMMITTER_DATE": iso_date
    }

    subprocess.run(
        ["git", "add", str(file_path), str(LOG_FILE)],
        check=True
    )

    subprocess.run(
        [
            "git",
            "commit",
            "-m",
            f"CF: {label} (Accepted)"
        ],
        env=env,
        check=True
    )

    seen_ids.add(submission_id)


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    seen_ids = load_seen_ids()

    submissions = fetch_submissions()

    if ONLY_ACCEPTED:
        submissions = [
            sub for sub in submissions
            if sub.get("verdict") == "OK"
        ]

    submissions.sort(
        key=lambda sub: sub["id"]
    )

    created = 0
    failed = 0

    print(f"Syncing Codeforces: {HANDLE}")
    print(f"Accepted submissions found: {len(submissions)}")

    for sub in submissions:
        submission_id = int(sub["id"])

        if submission_id in seen_ids:
            continue

        try:
            file_path = save_source(sub)

            create_commit(
                sub,
                file_path,
                seen_ids
            )

            created += 1

            print(f"Saved: {file_path}")

            time.sleep(2)

        except Exception as error:
            failed += 1
            print(f"Failed {submission_id}: {error}")

            time.sleep(3)

    print("\n========== SYNC SUMMARY ==========")
    print(f"New submissions: {created}")
    print(f"Failed submissions: {failed}")
    print(f"Total processed: {len(seen_ids)}")
    print("==================================")


if __name__ == "__main__":
    main()
