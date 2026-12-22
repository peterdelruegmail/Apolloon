"""Guard versioned assets and verify the actual public, cacheable URLs."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import ftplib
from html.parser import HTMLParser
import io
from pathlib import Path, PurePosixPath
import posixpath
import time
from urllib.parse import parse_qs, unquote, urljoin, urlsplit
import urllib.request

ROOT = Path("programmas/handbal-live")
BASES = ("https://apolloon-spurs.be/Handbal-Live/",
         "https://www.apolloon-spurs.be/Handbal-Live/")
HOSTS = {urlsplit(base).hostname for base in BASES}
WEB_PREFIX = "/Handbal-Live/"
ASSET_SUFFIXES = {".js", ".css"}


@dataclass(frozen=True)
class Asset:
    path: str
    url: str
    version: str


class AssetParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "script" and attrs.get("src"):
            self.urls.append(attrs["src"])
        elif tag == "link" and "stylesheet" in (attrs.get("rel") or "").lower().split():
            if attrs.get("href"):
                self.urls.append(attrs["href"])


def assets(page, html, require_version=True):
    """Resolve local script and stylesheet references, including ../ links."""
    parser = AssetParser()
    parser.feed(html.decode("utf-8-sig"))
    result = []
    for value in parser.urls:
        resolved = urlsplit(urljoin(BASES[0] + page, value))
        if resolved.hostname not in HOSTS or resolved.scheme not in {"https", "http"}:
            continue  # Third-party resources are not deployed by Apolloon.
        if not resolved.path.startswith(WEB_PREFIX):
            continue
        path = posixpath.normpath(unquote(resolved.path[len(WEB_PREFIX):]))
        if path.startswith("../") or path.startswith("/") or path == "..":
            raise ValueError(f"{page}: ongeldige assetlocatie: {value}")
        if PurePosixPath(path).suffix not in ASSET_SUFFIXES:
            continue
        versions = parse_qs(resolved.query, keep_blank_values=True).get("v", [])
        version = versions[0] if len(versions) == 1 else ""
        if require_version and not version.strip():
            raise ValueError(f"{page}: versieparameter ?v= ontbreekt of is ongeldig voor {path}")
        # Keep the actual query as used by the browser, not a random cache buster.
        url = resolved.path[len(WEB_PREFIX):]
        if resolved.query:
            url += "?" + resolved.query
        result.append(Asset(path, url, version))
    return result


def local_pages(root=ROOT):
    pages = {}
    for file in sorted(root.rglob("*.html")):
        name = file.relative_to(root).as_posix()
        data = file.read_bytes()
        refs = assets(name, data)
        for ref in refs:
            if not (root / ref.path).is_file():
                raise ValueError(f"{name}: asset ontbreekt: {ref.path}")
        pages[name] = (data, refs)
    if "index.html" not in pages:
        raise ValueError("Handbal Live: index.html ontbreekt")
    return pages


def ftp_bytes(client, path):
    out = io.BytesIO()
    try:
        client.retrbinary("RETR " + path, out.write)
    except ftplib.error_perm as exc:
        # A new asset/page may not exist yet; other FTP errors must fail.
        if str(exc).startswith("550"):
            return None
        raise
    return out.getvalue()


def validate_versions(client, paths, pages, root=ROOT):
    """Prevent reusing old asset versions; require updated HTML in upload."""
    selected = {Path(path).relative_to(root).as_posix() for path in paths}
    changed_assets = {
        name for name in selected if PurePosixPath(name).suffix in ASSET_SUFFIXES
        and ftp_bytes(client, name) != (root / name).read_bytes()
    }
    # Do not publish a page that references a changed/missing asset left
    # out of a manual publication. Check each shared asset only once.
    referenced = {ref.path for page, (_, refs) in pages.items()
                  if page in selected for ref in refs}
    for path in referenced - selected:
        if ftp_bytes(client, path) != (root / path).read_bytes():
            raise ValueError(f"{path}: neem het gewijzigde assetbestand op in de publicatie.")
    if not changed_assets:
        return

    # Compare against all previously deployed HTML, not only the selected page.
    # Shared assets (e.g. team-names.js) must receive a fresh version everywhere.
    old_versions = {}
    old_refs = {}
    for page in pages:
        old = ftp_bytes(client, page)
        refs = assets(page, old, require_version=False) if old is not None else []
        old_refs[page] = refs
        for ref in refs:
            old_versions.setdefault(ref.path, set()).add(ref.version)
    for page, (_, refs) in pages.items():
        for ref in refs:
            if ref.path not in changed_assets:
                continue
            if ref.version in old_versions.get(ref.path, set()):
                raise ValueError(
                    f"{page}: {ref.path} is gewijzigd maar versie v={ref.version} "
                    "is al in gebruik. Verhoog ?v= in alle pagina's die dit bestand laden.")
            if page not in selected and ref not in old_refs[page]:
                raise ValueError(f"{page}: neem de aangepaste HTML met de nieuwe versie op in de publicatie.")


def cache_is_safe(header):
    """Require revalidation (or no storage) on ordinary subsequent page opens."""
    directives = {part.strip().lower() for part in header.split(",")}
    if "immutable" in directives:
        return False
    return ("no-store" in directives or "no-cache" in directives
            or ("max-age=0" in directives and "must-revalidate" in directives))


def public_targets(pages, root=ROOT, paths=()):
    targets = {"": pages["index.html"][0]}
    for page, (data, refs) in pages.items():
        targets[page] = data
        for ref in refs:
            targets[ref.url] = (root / ref.path).read_bytes()
    # Also check changed JS/CSS files not directly referenced in HTML.
    for path in paths:
        name = Path(path).relative_to(root).as_posix()
        if PurePosixPath(name).suffix in ASSET_SUFFIXES:
            targets[name] = (root / name).read_bytes()
    return targets


def verify_url(url, expected, require_cache=True):
    request = urllib.request.Request(url, headers={
        "User-Agent": "Apolloon-Handbal-Live-publicatiecontrole/1.0",
        "Accept-Encoding": "identity",
    })
    # No force-refresh header and no artificial cache-busting query.
    with urllib.request.urlopen(request, timeout=15) as response:
        final = urlsplit(response.geturl())
        requested = urlsplit(url)
        if (response.status != 200 or final.scheme != "https"
                or final.hostname not in HOSTS or final.path != requested.path
                or final.query != requested.query):
            raise ValueError(f"{url}: onverwachte HTTP-respons of omleiding naar {response.geturl()}")
        actual = response.read(len(expected) + 1)
        if actual != expected:
            raise ValueError(f"{url}: livebestand wijkt af van GitHub (mogelijk oude cache).")
        cache = ", ".join(response.headers.get_all("Cache-Control", []))
        if require_cache and not cache_is_safe(cache):
            raise ValueError(f"{url}: onveilige Cache-Control: {cache or '(ontbreekt)'}")
        return cache


def verify_live(pages, root=ROOT, paths=(), require_cache=True):
    targets = public_targets(pages, root, paths)
    tasks = [(base + url, payload) for base in BASES for url, payload in targets.items()]

    def check(task):
        url, payload = task
        for attempt in range(3):
            try:
                cache = verify_url(url, payload, require_cache=require_cache)
                return f"OK: {url} | Cache-Control: {cache or '(ontbreekt)'}", None
            except (OSError, ValueError) as exc:
                if attempt < 2:
                    time.sleep(2)
                else:
                    return None, str(exc)

    errors = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        for success, error in pool.map(check, tasks):
            if error:
                errors.append(error)
            else:
                print(success, flush=True)
    if errors:
        raise ValueError("Livecontrole mislukt:\n" + "\n".join(errors))
    return len(tasks)


if __name__ == "__main__":
    verify_live(local_pages())
