"""Validate tracked code and asset-version changes locally, without production access."""
import argparse
import ftplib
from pathlib import Path
import subprocess
import sys

import check_handbal_live_assets as assets
import publish_handbal_live as publish


def git(*args):
    return subprocess.check_output(['git', *args])


def names(*args):
    return [p.decode('utf-8') for p in git(*args).split(b'\0') if p]


class GitSnapshot:
    """Present a committed website snapshot to the existing version validator."""
    def __init__(self, base):
        self.base = git('rev-parse', '--verify', base + '^{commit}').decode().strip()
        self.files = set(names('ls-tree', '-r', '-z', '--name-only', self.base,
                               '--', publish.PREFIX))

    def retrbinary(self, command, callback):
        prefix = 'RETR '
        if not command.startswith(prefix):
            raise ValueError('Only read-only snapshot retrieval is allowed')
        path = publish.PREFIX + command[len(prefix):]
        if path not in self.files:
            raise ftplib.error_perm('550 File not present in the base commit')
        callback(git('show', f'{self.base}:{path}'))


def validate_sources(base=None):
    files = names('ls-files', '-z')
    syntax = [p for p in files if Path(p).suffix in {'.php', '.js', '.html'}]
    publish.validate(syntax)
    for path in files:
        if path.endswith('.cjs'):
            subprocess.run(['node', '--check', path], check=True)
    pages = assets.local_pages()
    print(f'{len(syntax)} PHP/JavaScript/HTML-bronbestanden en {len(pages)} Handbal Live-pagina’s gecontroleerd.')
    if base:
        snapshot = GitSnapshot(base)
        changed = [p for p in names('diff', '--name-only', '--diff-filter=ACMRT', '-z',
                                    snapshot.base, 'HEAD', '--', publish.PREFIX)
                   if publish.publishable(p)]
        assets.validate_versions(snapshot, changed, pages)
        print(f'Assetversies OK ten opzichte van basiscommit {snapshot.base[:12]}.')
    else:
        print('Geen basiscommit opgegeven; alleen lokale assetverwijzingen gecontroleerd.')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', help='Commit waartegen gewijzigde webassets vergeleken worden')
    args = parser.parse_args(argv)
    validate_sources(args.base)


if __name__ == '__main__':
    main(sys.argv[1:])
