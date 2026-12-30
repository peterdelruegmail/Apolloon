"""Compare public Clubee fixtures with the Apolloon Twizzit iCalendar."""
import argparse
import concurrent.futures
import datetime as dt
import html
import http.client
import json
import os
from pathlib import Path
import re
import smtplib
import ssl
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from email.message import EmailMessage
from zoneinfo import ZoneInfo

VERSION = "1.3.2"
ROOT = "https://www.clubee.com/handballbelgium"
TZ = ZoneInfo("Europe/Brussels")
DEFAULT_MAIL_FROM = "peter.delrue@gmail.com"
DEFAULT_MAIL_TO = "peter.delrue@gmail.com"
MAX_RESPONSE_BYTES = 12_000_000
TWIZZIT_SECRET_NAME = "TWIZZIT_CALENDAR_URL"


def twizzit_export_url():
    """Read the export credential only at execution time; never log its value."""
    url = os.environ.get(TWIZZIT_SECRET_NAME, "").strip()
    if not url:
        raise ValueError(f"{TWIZZIT_SECRET_NAME} ontbreekt.")
    try:
        if any(ord(char) < 33 or ord(char) == 127 for char in url):
            raise ValueError()
        parsed = urllib.parse.urlsplit(url)
        if (parsed.scheme != "https" or parsed.netloc.lower() != "static.twizzit.com"
                or parsed.path != "/v2/activity/export/ical" or not parsed.query
                or parsed.fragment):
            raise ValueError()
    except ValueError:
        # Even parsing errors may embed the original URL.
        raise ValueError(f"{TWIZZIT_SECRET_NAME} moet een geldige HTTPS-Twizzit-iCal-exportlink zijn.") from None
    return url


def twizzit_error_message(exc):
    """Report source failures without including credential-bearing URLs or content."""
    if isinstance(exc, urllib.error.HTTPError):
        return f"Twizzit: HTTP {exc.code}"
    if isinstance(exc, UnicodeDecodeError):
        return "Twizzit: ongeldige UTF-8 in bronantwoord."
    if isinstance(exc, ValueError):
        return "Twizzit: bronantwoord onleesbaar of te groot."
    if isinstance(exc, (TimeoutError, urllib.error.URLError, ConnectionError,
                        http.client.IncompleteRead)):
        return "Twizzit: netwerkfout of onderbroken bronantwoord."
    return "Twizzit: ophalen of verwerken mislukt."


def fetch(url, api=False):
    headers = {"User-Agent": "Apolloon-calendar-check/" + VERSION,
               "Accept": "application/json" if api else "*/*"}
    if api:
        headers["X-Website"] = "handballbelgium"
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=25) as response:
                body = response.read(MAX_RESPONSE_BYTES + 1)
            if len(body) > MAX_RESPONSE_BYTES:
                raise ValueError("Bronantwoord is te groot; de controle gebruikt geen afgekapt bestand.")
            return body.decode("utf-8")
        except urllib.error.HTTPError as exc:
            if exc.code not in {408, 429, 500, 502, 503, 504} or attempt == 2:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.IncompleteRead):
            if attempt == 2:
                raise
        time.sleep(attempt + 1)


def text(value):
    return " ".join(html.unescape(re.sub("<[^>]+>", " ", value)).split())


def normalize(value):
    value = unicodedata.normalize("NFKD", value.casefold())
    value = "".join(c for c in value if not unicodedata.combining(c))
    return " ".join(re.findall(r"[a-z0-9]+", value))


def same_venue(clubee_location, twizzit_location):
    left, right = normalize(clubee_location), normalize(twizzit_location)

    def is_mimosa(value):
        # Only the known hall and its Kortrijk address variants are equivalent.
        return bool(re.fullmatch(
            r"sportcentrum mimosa(?: (?:mimosalaan(?: \d+[a-z]?)? )?"
            r"(?:8500 )?kortrijk(?: belgium| belgie)?)?", value))

    if is_mimosa(left) or is_mimosa(right):
        return is_mimosa(left) and is_mimosa(right)
    return left in right


def opponent(value):
    value = re.sub(r"\([^)]*\)", "", value)
    category = re.search(r"\b(?:D1|D|G14|M14|B18|U12|U14|U16|U18)\b", value)
    if category:
        number = re.search(r"\b([1-9])\s*$", value[category.start():])
        value = value[:category.start()] + (number[1] if number else "")
    words = normalize(value).split()
    aliases = {"db": "", "don": "", "bosco": "", "handbalclub": "",
               "handbal": "", "hbc": "", "hc": "", "hkv": "", "hv": "",
               "dhc": "", "hk": "", "besox": "", "biobest": "", "sezoens": "",
               "achilles": "", "sporting": "", "derdaele": "", "sp": "",
               "estudiantes": "", "pentagoon": "", "p": "", "h": "",
               "renaissance": "", "handball": "", "club": "", "desselgemse": "desselgem", "1": "", "hestia": "", "elita": "", "ehc": ""}
    return " ".join(aliases.get(w, w) for w in words if aliases.get(w, w))


def parse_ical(body):
    if "BEGIN:VCALENDAR" not in body or "END:VCALENDAR" not in body:
        raise ValueError("Twizzit gaf geen volledige iCalendar terug.")
    body = re.sub(r"\r?\n[ \t]", "", body)
    found = {}
    for block in re.findall(r"BEGIN:VEVENT\r?\n(.*?)END:VEVENT", body, re.S):
        fields = {}
        params = {}
        for line in block.splitlines():
            key, separator, value = line.partition(":")
            if separator:
                name = key.split(";")[0]
                fields[name] = re.sub(r"\\([nN,;\\])",
                                      lambda m: "\n" if m[1].lower() == "n" else m[1], value)
                params[name] = key
        if fields.get("STATUS") == "CANCELLED":
            continue
        start = fields.get("DTSTART", "")
        if not start or "SUMMARY" not in fields:
            raise ValueError("Twizzit-wedstrijd mist datum of titel.")
        if start.endswith("Z"):
            stamp = dt.datetime.strptime(start, "%Y%m%dT%H%M%SZ").replace(tzinfo=dt.timezone.utc).astimezone(TZ)
        elif "T" in start:
            stamp = dt.datetime.strptime(start, "%Y%m%dT%H%M%S")
            zone = re.search(r"TZID=([^;:]+)", params["DTSTART"])
            stamp = stamp.replace(tzinfo=ZoneInfo(zone[1]) if zone else TZ).astimezone(TZ)
        else:
            stamp = dt.datetime.strptime(start, "%Y%m%d").replace(tzinfo=TZ)
        parts = fields["SUMMARY"].split(" - ", 1)
        fixture = {"id": fields.get("UID", block), "title": fields["SUMMARY"],
                   "date": stamp.date().isoformat(), "time": stamp.strftime("%H:%M"),
                   "location": fields.get("LOCATION", ""), "team": None,
                   "opponent": "", "home": None}
        for side, part in enumerate(parts if len(parts) == 2 else []):
            code = normalize(part).upper().replace(" ", "_")
            match = re.fullmatch(r"(H[123]|D1|J18|J16|JM16|J14|JM14|M14|U12(?:_P[WB])?)", code)
            if match:
                fixture.update(team={"JM16": "J16", "JM14": "J14"}.get(code, code.split("_")[0]),
                               opponent=opponent(parts[1 - side]), home=side == 0)
                break
        found[fixture["id"]] = fixture
    if not found:
        raise ValueError("Twizzit-export bevat geen wedstrijden; controleer de kalenderlink.")
    return list(found.values())


def competitions(page):
    # Reassemble Next.js transport records before decoding the navigation tree.
    chunks = []
    for chunk in re.findall(r"self\.__next_f\.push\((\[.*?\])\)</script>", page, re.S):
        try:
            record = json.loads(chunk)
            if record[0] == 1 and isinstance(record[1], str):
                chunks.append(record[1])
        except (ValueError, IndexError, TypeError):
            pass
    result = {}

    def walk(node, inside=False):
        if isinstance(node, list):
            for child in node:
                walk(child, inside)
        elif isinstance(node, dict):
            inside = inside or node.get("name") == "COMPETITION"
            if (inside and node.get("page", {}).get("type") == "results"
                    and re.fullmatch(r"[\w-]+v4", node.get("url", ""))):
                result[ROOT + "/" + node["url"]] = text(node["name"])
            for child in node.values():
                if isinstance(child, (dict, list)):
                    walk(child, inside)
    for line in "".join(chunks).splitlines():
        try:
            walk(json.loads(line.split(":", 1)[1]))
        except (ValueError, IndexError):
            pass
    if len(result) < 20:
        raise ValueError("Clubee-competitielijst niet volledig herkenbaar.")
    return result


def team_code(name):
    if "D1 M (Senior M)" in name:
        return "H1"
    if "D1 W VHV" in name:
        return "D1"
    if "D1 M VHV" in name:
        return "H2"
    if "D M VHV OWV" in name:
        return "H3"
    for pattern, code in [(r"U12", "U12"), (r"(?:U14|G14|M14).*U14 F|M14-Beker", "M14"),
                          (r"U14", "J14"), (r"U16", "J16"), (r"B18|U18", "J18")]:
        if re.search(pattern, name):
            return code
    return None


def fixtures(page, competition):
    result = {}
    links = re.findall(r"/games/(\d+)", page)
    recognized = 0
    for card in re.findall(r"<li\b[^>]*>(.*?)</li>", page, re.S):
        identifier = re.search(r'href="[^"<>]*/games/(\d+)"', card)
        names = [text(n) for n in re.findall(
            r'<span\b[^>]*class="[^"]*\b[\w-]+_name\b[^"]*"[^>]*>(.*?)</span>', card, re.S)]
        date = re.search(r">(\d{2}[./]\d{2}[./]\d{4})<", card)
        if identifier and len(names) == 2 and date:
            recognized += 1
            sides = [i for i, name in enumerate(names) if re.search(r"\bapolloon\b", name, re.I)]
            if len(sides) != 1:
                continue
            side = sides[0]
            stamp = dt.datetime.strptime(date[1].replace("/", "."), "%d.%m.%Y").date()
            hour = re.search(r">(\d{1,2}:\d{2})<", card)
            result[identifier[1]] = {
                "id": identifier[1], "title": " - ".join(names), "date": stamp.isoformat(),
                "time": hour[1] if hour else "", "team": team_code(names[side]),
                "opponent": opponent(names[1 - side]), "home": side == 0,
                "competition": competition, "location": ""}
    if links and not recognized:
        raise ValueError("Clubee-wedstrijdkaarten niet herkenbaar: " + competition)
    return list(result.values())


def hydrate(game):
    data = json.loads(fetch("https://apiv3.clubee.com/scenes/" + game["id"] + "?language=en", True))
    if str(data.get("id")) != game["id"] or not data.get("start_date"):
        raise ValueError("Onvolledige Clubee-details voor " + game["id"])
    # Clubee's public page displays the literal API wall clock even though the API
    # adds +00:00. Converting this suffix would introduce a 1/2 hour difference.
    stamp = dt.datetime.fromisoformat(data["start_date"])
    return dict(game, date=stamp.date().isoformat(), time=stamp.strftime("%H:%M"),
                location=data.get("venue_name") or "", cancelled=bool(data.get("cancelled")),
                date_unknown=bool(data.get("date_unknown")), time_unknown=bool(data.get("time_unknown")))


def compare(clubee, twizzit):
    pairs, used = {}, set()

    def strict_key(game):
        return (game["team"], game["home"], game["opponent"]) if game["team"] else None

    def dated_key(game):
        key = strict_key(game)
        return key + (game["date"],) if key else None

    def shortened_key(game):
        if not game["team"]:
            return None
        base = re.sub(r"\s+(?:[a-z]|[2-9])$", "", game["opponent"])
        return game["team"], game["home"], base, game["date"]

    def index(items, key, excluded):
        groups = {}
        for position, item in enumerate(items):
            if position in excluded:
                continue
            value = key(item)
            if value is not None:
                groups.setdefault(value, []).append(position)
        return groups

    def match_unique(left, right, shortened=False):
        for key, positions in left.items():
            others = right.get(key, [])
            if len(positions) == len(others) == 1:
                pairs[positions[0]] = others[0], shortened
                used.add(others[0])

    # Reserve every unambiguous exact-date pair before considering moved games.
    # Otherwise an earlier fixture can consume a later fixture's exact match.
    match_unique(index(clubee, dated_key, pairs), index(twizzit, dated_key, used))
    remaining_clubee = index(clubee, strict_key, pairs)
    remaining_twizzit = index(twizzit, strict_key, used)
    match_unique(remaining_clubee, remaining_twizzit)

    # A moved match must be unique from both sources, not merely the next
    # unused Twizzit candidate. Apply the same rule to shortened reserve names.
    remaining_clubee = index(clubee, strict_key, pairs)
    remaining_twizzit = index(twizzit, strict_key, used)
    shortened_clubee = {}
    for positions in remaining_clubee.values():
        for position in positions:
            game = clubee[position]
            if not remaining_twizzit.get(strict_key(game)):
                shortened_clubee.setdefault(shortened_key(game), []).append(position)
    shortened_twizzit = index(twizzit, shortened_key, used)
    for key, positions in shortened_clubee.items():
        others = shortened_twizzit.get(key, [])
        if len(positions) == len(others) == 1:
            # Do not take a candidate still contested by exact-name fixtures.
            if not remaining_clubee.get(strict_key(twizzit[others[0]])):
                pairs[positions[0]] = others[0], True
                used.add(others[0])

    remaining_twizzit = index(twizzit, strict_key, used)
    shortened_twizzit = index(twizzit, shortened_key, used)
    rows = []
    for position, game in enumerate(clubee):
        if position not in pairs:
            candidates = remaining_twizzit.get(strict_key(game), [])
            if not candidates:
                candidates = shortened_twizzit.get(shortened_key(game), [])
            rows.append(("Mogelijke koppeling onduidelijk" if candidates else "Niet gevonden in Twizzit", game, None))
            continue
        other_position, shortened = pairs[position]
        other = twizzit[other_position]
        changes = ["Ploegnummer controleren"] if shortened else []
        if game.get("cancelled"):
            changes.append("Afgelast in Clubee")
        if game["date"] != other["date"]:
            changes.append("Mogelijke datumwijziging; koppeling controleren")
        if game["time"] != other["time"]:
            changes.append("Uur verschilt")
        if game.get("date_unknown") or game.get("time_unknown"):
            changes.append("Datum/uur onbekend in Clubee")
        if game["home"] is True and other["location"] and game["location"]:
            if not same_venue(game["location"], other["location"]):
                changes.append("Locatie controleren")
        if changes:
            rows.append((", ".join(changes), game, other))
    extras = [t for position, t in enumerate(twizzit) if position not in used]
    return rows, extras, len(pairs)


TWIZZIT_PUBLIC_CALENDAR = "https://apolloon-spurs.be/?oid=40188&pid=134839"


def report_entries(clubee, twizzit):
    rows, extras, matched = compare(clubee, twizzit)
    entries = [(label, game, other) for label, game, other in rows]

    def opponent_base(game):
        return re.sub(r"\s+(?:[a-z]|[2-9])$", "", game.get("opponent") or "")

    for other in extras:
        base = opponent_base(other)
        if not other.get("team") or not base:
            label = "Alleen in Twizzit: ploeg of tegenstander niet herkend"
        elif any(game.get("team") == other["team"] and game.get("home") == other.get("home")
                 and (game.get("opponent") == other.get("opponent")
                      or (game["date"] == other["date"] and opponent_base(game) == base))
                 for game in clubee):
            label = "Geen eenduidige koppeling in Clubee"
        else:
            label = "Niet gevonden in Clubee"
        entries.append((label, None, other))

    def slot(game):
        hour = game.get("time", "")
        return game["date"], hour.zfill(5) if hour and not game.get("time_unknown") else "99:99"

    def chronology(entry):
        _, game, other = entry
        sources = [item for item in (game, other) if item]
        known = [item for item in sources if not item.get("date_unknown")]
        return (*min(map(slot, known or sources)), (game or other)["title"].casefold())

    return sorted(entries, key=chronology), matched


def report_header(clubee, twizzit, matched, errors, today):
    lines = ["Versie wedstrijdcontrole: " + VERSION]
    revision = os.environ.get("GITHUB_SHA", "")
    if re.fullmatch(r"(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})", revision):
        lines.append("Broncodecommit: " + revision)
    return lines + ["Gecontroleerd: " + today.isoformat(),
                    "Bereik: komende wedstrijden in het huidige openbare Clubee-seizoen.",
                    "ONVOLLEDIGE CONTROLE: een ontbrekende wedstrijd kan nog in een bron zitten."
                    if errors else "Bronnen opgehaald.",
                    f"Clubee: {len(clubee)} wedstrijden; Twizzit: {len(twizzit)} activiteiten; gekoppeld: {matched}."]


REPORT_NOTES = (
    "Volgorde bij een datumverschil: de vroegste bekende datum en tijd uit beide bronnen.",
    "Niet gevonden betekent: geen kandidaat in de opgehaalde gegevens. Dat is geen afgelasting.",
    "Een activiteit die alleen in Twizzit staat, kan ook een tornooi of oefenmatch zijn.",
    "Locaties worden alleen bij thuiswedstrijden vergeleken, als beide bronnen een locatie vermelden. Uitwedstrijden: locatieverschillen worden genegeerd.",
    "Sportcentrum Mimosa Kortrijk en de vermelding met Mimosalaan-adres gelden als dezelfde zaal.",
    "Clubee-uren volgen de zichtbare wedstrijdpagina; 00:00 en opvallende datums eerst navragen.",
    "Er is niets in de kalenders aangepast.",
)


def report_values(game):
    return (game["date"] if not game.get("date_unknown") else "datum niet bevestigd",
            game["time"] if game.get("time") and not game.get("time_unknown") else "uur niet vermeld",
            game.get("location") or "locatie niet vermeld")


def clubee_match_url(game):
    identifier = game.get("id", "")
    return ROOT + "/games/" + identifier if re.fullmatch(r"[1-9][0-9]*", identifier) else ""


def render_report(clubee, twizzit, errors, today):
    entries, matched = report_entries(clubee, twizzit)
    header = report_header(clubee, twizzit, matched, errors, today)
    heading = "Apolloon: wekelijkse wedstrijdcontrole"
    lines = [heading, *header, ""]
    if errors:
        lines += ["Problemen bij ophalen (geen volledige vergelijking):", *errors, ""]
    if not entries and not errors:
        lines += ["Geen verschillen gevonden volgens de gecontroleerde velden.", ""]
    escape = html.escape

    def missing(label, source):
        if label == "Niet gevonden in " + source:
            return ("Niet gevonden in opgehaalde gegevens van " + source) if errors else label
        return "Geen eenduidige koppeling in " + source

    def cell(item, source, label, changes):
        style = "padding:9px;vertical-align:top;border-bottom:1px solid #d3dae4;overflow-wrap:anywhere"
        if item is None:
            return (f'<td style="{style};background:#ffe5e5;color:#731e24">'
                    f'<strong>{escape(missing(label, source))}</strong></td>')
        date, hour, venue = report_values(item)

        def field(name, value, highlighted):
            safe = escape(value)
            if highlighted:
                safe = f'<strong style="background:#fff1b8;color:#543a00">{safe}</strong>'
            return f'<div>{name}: {safe}</div>'

        link = clubee_match_url(item) if source == "Clubee" else ""
        return (f'<td style="{style}">'
                + field("Datum", date, changes[0] or bool(item.get("date_unknown")))
                + field("Uur", hour, changes[1] or bool(item.get("time_unknown")))
                + field("Locatie", venue, changes[2])
                + (f'<a href="{escape(link)}">Open wedstrijd in Clubee</a>' if link else "") + "</td>")

    rows = []
    for label, game, other in entries:
        title = (game or other)["title"]
        lines.append(f"{label}: {title}")
        for source, item in (("Clubee", game), ("Twizzit", other)):
            lines.append(source + ": " + (" | ".join(report_values(item)) if item else missing(label, source)))
        if game and clubee_match_url(game):
            lines.append(clubee_match_url(game))
        lines.append("")
        changes = ("Mogelijke datumwijziging" in label, "Uur verschilt" in label, "Locatie controleren" in label)
        color = "#ffe5e5" if game is None or other is None or "Afgelast in Clubee" in label else "#fff1b8"
        rows.append(f'<tr><th colspan="2" style="text-align:left;background:{color};padding:8px">'
                    f'{escape(title)}<br><span style="font-weight:normal">{escape(label)}</span></th></tr>'
                    '<tr>' + cell(game, "Clubee", label, changes) + cell(other, "Twizzit", label, changes) + '</tr>')
    lines += [*REPORT_NOTES, "Clubee: " + ROOT, "Twizzit-kalender: " + TWIZZIT_PUBLIC_CALENDAR]
    metadata = "<br>".join(map(escape, header))
    warnings = ('<p style="background:#ffe5e5;padding:8px">Onvolledige broncontrole:</p><ul>'
                + "".join(f"<li>{escape(error)}</li>" for error in errors) + "</ul>") if errors else ""
    table = ('<table aria-label="Chronologische afwijkingen" style="border-collapse:collapse;'
             'table-layout:fixed;width:100%;margin-top:12px"><thead><tr>'
             '<th scope="col" style="width:50%;background:#342252;color:white;text-align:left;padding:8px">Clubee</th>'
             '<th scope="col" style="width:50%;background:#342252;color:white;text-align:left;padding:8px">Twizzit</th>'
             '</tr></thead><tbody>' + "".join(rows) + '</tbody></table>') if rows else (
                 '<p>Geen verschillen gevonden volgens de gecontroleerde velden.</p>' if not errors else "")
    notes = "".join(f"<li>{escape(note)}</li>" for note in REPORT_NOTES)
    markup = (f'<main class="calendar-report" style="font:15px/1.5 Arial,sans-serif;'
              f'color:#232032;max-width:900px;margin:auto"><h1 style="font-size:21px">{heading}</h1>'
              f'<p>{metadata}</p>{warnings}{table}<ul>{notes}</ul>'
              f'<p><a href="{ROOT}">Clubee</a> · '
              f'<a href="{TWIZZIT_PUBLIC_CALENDAR}">Twizzit-kalender</a></p></main>')
    return "\n".join(lines), markup


def render(clubee, twizzit, errors, today):
    return render_report(clubee, twizzit, errors, today)[0]


def send_report(report, recipient, report_html=None):
    required = ["SMTP_PASSWORD"]
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise ValueError("E-mail niet verstuurd: ontbrekende GitHub Secrets: " + ", ".join(missing))
    message = EmailMessage()
    sender = (os.environ.get("MAIL_FROM") or os.environ.get("SMTP_FROM")
              or os.environ.get("SMTP_USERNAME") or DEFAULT_MAIL_FROM)
    username = os.environ.get("SMTP_USERNAME") or sender
    message["From"] = sender
    message["To"] = recipient
    message["Subject"] = "Apolloon - wekelijkse controle Clubee / Twizzit - v" + VERSION
    message.set_content(report)
    if report_html is not None:
        message.add_alternative(report_html, subtype="html")
    with smtplib.SMTP(os.environ.get("SMTP_HOST") or "smtp.gmail.com", int(os.environ.get("SMTP_PORT") or "587"), timeout=30) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        smtp.login(username, os.environ["SMTP_PASSWORD"].replace(" ", ""))
        smtp.send_message(message)


def arguments(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version="Wedstrijdcontrole " + VERSION)
    parser.add_argument("--send-email", action="store_true")
    parser.add_argument("--recipient", default=os.environ.get("MAIL_TO") or DEFAULT_MAIL_TO)
    parser.add_argument("--output", default="wedstrijdcontrole")
    return parser.parse_args(argv)


def main():
    args = arguments()
    try:
        export_url = twizzit_export_url()
    except ValueError as exc:
        # Configuration errors must fail before network requests, reports or mail.
        print(str(exc), file=sys.stderr)
        return 2
    today = dt.datetime.now(TZ).date()
    errors, games, twizzit = [], {}, []
    verified = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        # Share the worker limit across all sources. Detail requests can start
        # while the last competition pages are still downloading.
        twizzit_request = pool.submit(fetch, export_url)
        menu_request = pool.submit(fetch, ROOT)
        details = {}
        try:
            sources = competitions(menu_request.result())
            pending = {pool.submit(fetch, url): name for url, name in sources.items()}
            for future in concurrent.futures.as_completed(pending):
                name = pending[future]
                try:
                    for game in fixtures(future.result(), name):
                        if game["id"] not in games:
                            games[game["id"]] = game
                            details[pool.submit(hydrate, game)] = game
                except Exception as exc:
                    errors.append("Clubee " + name + ": " + str(exc))
        except Exception as exc:
            errors.append("Clubee-competities: " + str(exc))
        # Include old fixtures so rescheduled games cannot disappear from the scan.
        for future in concurrent.futures.as_completed(details):
            try:
                game = future.result()
                if game["date"] >= today.isoformat():
                    verified.append(game)
            except Exception as exc:
                errors.append("Clubee-wedstrijd " + details[future]["id"] + ": " + str(exc))
        try:
            twizzit = parse_ical(twizzit_request.result())
        except Exception as exc:
            errors.append(twizzit_error_message(exc))
    if not games:
        errors.append("Geen Apolloon-wedstrijden herkend in Clubee.")
    twizzit = [t for t in twizzit if t["date"] >= today.isoformat()]
    verified.sort(key=lambda g: (g["date"], g["time"], g["id"]))
    report, markup = render_report(verified, twizzit, sorted(errors), today)
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    (output / "rapport.txt").write_text(report, encoding="utf-8")
    report_css = Path(__file__).with_name("calendar-report.css").read_text(encoding="utf-8")
    (output / "rapport.html").write_text(
        '<!doctype html><html lang="nl"><meta charset="utf-8"><title>Apolloon wedstrijdcontrole</title>'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<style>' + report_css + '</style><body>' + markup + "</body></html>", encoding="utf-8")
    print(f"Rapport gemaakt (wedstrijdcontrole v{VERSION}): {len(verified)} Clubee, {len(twizzit)} Twizzit; {len(errors)} bronfouten.")
    if args.send_email:
        send_report(report, args.recipient, markup)
        print("Rapport aangeboden aan de mailserver voor " + args.recipient)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
