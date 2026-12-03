"""Allow at most one scheduled calendar check per Brussels Thursday.

The workflow concurrency group serializes this decision and the actual check.
Keep CHECK_STEP in sync with the workflow step that fetches calendars/sends mail.
"""
import datetime as dt
import json
import os
from pathlib import Path
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Brussels")
PRIMARY = "56 5 * * 4"
BACKUP = "47 8 * * 4"
CHECK_STEP = "Controleer wedstrijden"


def api_pages(path, key):
    separator = "&" if "?" in path else "?"
    for page in range(1, 101):
        url = (f"{os.environ['GITHUB_API_URL']}/repos/"
               f"{os.environ['GITHUB_REPOSITORY']}/{path}"
               f"{separator}per_page=100&page={page}")
        request = urllib.request.Request(url, headers={
            "Authorization": "Bearer " + os.environ["GH_TOKEN"],
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        })
        with urllib.request.urlopen(request, timeout=30) as response:
            items = json.load(response)[key]
        yield from items
        if len(items) < 100:
            return
    raise RuntimeError("Te veel uitvoeringen om veilig op dubbele verzending te controleren")


def check_started_today(now):
    midnight = dt.datetime.combine(now.date(), dt.time(), TZ).astimezone(dt.timezone.utc)
    query = urllib.parse.urlencode({"event": "schedule", "created": ">=" + midnight.isoformat()})
    for run in api_pages("actions/workflows/check-match-calendar.yml/runs?" + query, "workflow_runs"):
        # Include earlier attempts, so rerunning a run cannot send a second mail.
        for job in api_pages(f"actions/runs/{run['id']}/jobs?filter=all", "jobs"):
            for step in job.get("steps", []):
                if (step["name"] == CHECK_STEP and step.get("started_at")
                        and step.get("conclusion") != "skipped"
                        and step.get("status") in ("in_progress", "completed")):
                    started = dt.datetime.fromisoformat(step["started_at"].replace("Z", "+00:00"))
                    if started.astimezone(TZ).date() == now.date():
                        return True
    return False


def decision(event_name, schedule, now):
    if event_name != "schedule":
        return True, "Handmatige uitvoering of pushtest"
    if now.weekday() != 3:
        return False, "Vertraagde planning buiten donderdag overgeslagen"
    if schedule == PRIMARY and now.time() >= dt.time(8, 47):
        return False, "Vroege uitvoering vervallen: vanaf 08:47 is de inhaalcontrole aan zet"
    if schedule not in (PRIMARY, BACKUP):
        return False, "Verouderde of onbekende planning overgeslagen"
    if check_started_today(now):
        return False, "De wedstrijdcontrole is vandaag al gestart; geen tweede verzending"
    return True, "Nog geen wedstrijdcontrole gestart vandaag"


def main():
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    allowed, reason = decision(os.environ["GITHUB_EVENT_NAME"], event.get("schedule"),
                               dt.datetime.now(TZ))
    print(reason)
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        output.write(f"run={str(allowed).lower()}\n")


if __name__ == "__main__":
    main()
