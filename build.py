"""Build AP at the pinned commit, then compose and validate the pipeline edition."""
import argparse
import fcntl
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
SOURCE = 'https://github.com/apexSolarKiss/asset-pipeline-ASK.git'
COMMIT = '83d5f1316d3589efe2ef6fb65c818b816cf3ae66'
PUBLISHER_DIGEST = 'b1a9149bbdf0d334973cdfa7434c86f7a1d35486b348aa10e0c2834f9e6798e7'


def git(checkout, *args):
    return subprocess.check_output(['git', '-C', checkout, *args], text=True).strip()


def source_checkout(target, local):
    origin = SOURCE
    if local:
        local = Path(local).resolve()
        if git(local, 'rev-parse', 'HEAD') != COMMIT or git(local, 'status', '--porcelain', '--untracked-files=no'):
            raise SystemExit('Local AP source needs the exact pinned HEAD and a clean tracked tree.')
        origin = str(local)
    subprocess.run(['git', 'init', '--quiet', str(target)], check=True)
    git(target, 'fetch', '--quiet', '--no-tags', '--depth=1', origin, COMMIT)
    if git(target, 'rev-parse', 'FETCH_HEAD') != COMMIT:
        raise SystemExit('Fetched AP revision differs from the source pin.')
    git(target, 'checkout', '--quiet', '--detach', COMMIT)


def site_digest(site):
    """The publisher hashes each sorted POSIX path, NUL, file digest and newline."""
    digest = hashlib.sha256()
    for item in sorted(site.rglob('*'), key=lambda p: p.relative_to(site).as_posix()):
        if item.is_file():
            rel = item.relative_to(site).as_posix()
            content_hash = hashlib.sha256(item.read_bytes()).hexdigest()
            digest.update(f'{rel}\0{content_hash}\n'.encode())
    return digest.hexdigest()


def check_routes(upstream):
    config = json.loads((upstream / 'docs/vercel.json').read_text())
    demo = json.loads((ROOT / 'vercel.json').read_text())
    if config['redirects'] != demo['redirects']:
        raise SystemExit('Serving redirects have diverged from the pinned AP deployment.')
    for rule in config['headers']:
        equivalents = [r for r in demo['headers'] if r['source'] == rule['source']]
        if not equivalents or any(h not in equivalents[0]['headers'] for h in rule['headers']):
            raise SystemExit(f"AP header missing on {rule['source']}")
    all_paths = next(r for r in demo['headers'] if r['source'] == '/(.*)')
    if {'key': 'X-Robots-Tag', 'value': 'noindex'} not in all_paths['headers']:
        raise SystemExit('Prototype-wide noindex header missing.')


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('--source', help='Read the exact pinned commit from a local AP checkout.')
    args.add_argument('--baseline-only', action='store_true', help='Keep verified AP output at .cache/publisher/<commit>.')
    options = args.parse_args()
    runtime = 'python' + (ROOT / '.python-version').read_text().strip()
    interpreter = shutil.which(runtime)
    if interpreter is None:
        raise SystemExit(f'Install {runtime} on PATH so the AP publisher uses the pinned minor version.')
    cache = ROOT / '.cache' / 'publisher'
    cache.mkdir(parents=True, exist_ok=True)
    # One publisher per checkout. A terminated local process releases the lock.
    with (cache / '.build.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        destination = ROOT / 'dist'
        previous = cache / 'previous-dist'
        for path in (destination, previous):
            if path.is_symlink() or (path.exists() and not path.is_dir()):
                raise SystemExit(f'Expected an ordinary build directory: {path}')
        if previous.exists():
            if destination.exists():
                shutil.rmtree(previous)
            else:
                previous.rename(destination)
        build(cache, options, interpreter, destination, previous)


def build(cache, options, interpreter, destination, previous):
    with tempfile.TemporaryDirectory(prefix='build-', dir=cache) as workspace:
        work = Path(workspace)
        checkout = work / 'ap'
        source_checkout(checkout, options.source)
        check_routes(checkout)
        subprocess.run(['sh', '../tools/read/vercel-build.sh'], cwd=checkout / 'docs', check=True)
        upstream_site = checkout / '_site'
        if site_digest(upstream_site) != PUBLISHER_DIGEST:
            raise SystemExit('Unchanged AP build differs from the verified public output digest.')
        if options.baseline_only:
            saved = cache / COMMIT
            if saved.exists():
                if site_digest(saved) != PUBLISHER_DIGEST:
                    raise SystemExit(f'Reference cache differs from verified output: {saved}')
            else:
                upstream_site.rename(saved)
            print(saved)
            return
        composed = work / 'composed'
        subprocess.run([interpreter, str(ROOT / 'compose.py'), str(upstream_site), str(composed)], check=True)
        subprocess.run([interpreter, str(ROOT / 'verify.py'), str(upstream_site), str(composed)], check=True)
        # Retain the last successful output until composition and verification both pass.
        if destination.exists():
            destination.rename(previous)
        try:
            composed.rename(destination)
        except OSError:
            if previous.exists():
                previous.rename(destination)
            raise
        if previous.exists():
            shutil.rmtree(previous)
        print(f'pipeline output: {destination} (SHA-256 tree digest {site_digest(destination)})')


if __name__ == '__main__':
    main()
