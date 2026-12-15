#!/usr/bin/env python3
"""Download the third-party sources that this package does not redistribute.

The TCOF framework (github.com/d3scomp/tcoef, formerly d3scomp/tcof) and the
AFCEns application (github.com/smartarch/afcens) carry no licence file, so they
are not included in this repository. This script clones both at the revisions
used in the paper and then:

  1. exports each revision to ../step5_tools/<name>-<commit>/ (the layout the
     Step 5 scripts expect), and clones TCOF to validation/tools/tcof (the
     layout validation/bootstrap.py expects);
  2. recreates the copies of three TCOF example scenarios and the Java 17
     version of TCOF's Utils.scala that the experiments used, applying the
     changes recorded in tools/third_party_restore.json;
  3. checks every recreated file against the SHA-256 recorded when the
     experiments were run.

Usage:  python3 tools/fetch_third_party.py [--check]
        --check only verifies files that are already present.
Requires git and network access to github.com.
"""
import hashlib, json, pathlib, shutil, subprocess, sys, tarfile, io

ROOT = pathlib.Path(__file__).resolve().parents[1]
MANIFEST = json.loads((ROOT / 'tools/third_party_restore.json').read_text())
STEP5_TOOLS = ROOT.parent / 'step5_tools'


def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def git(*args, cwd=None):
    subprocess.run(['git', *args], cwd=cwd, check=True)


def clone(url, commit, dest):
    if not (dest / '.git').exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        git('clone', '--quiet', url, str(dest))
    git('-c', 'advice.detachedHead=false', 'checkout', '--quiet', '--detach', commit, cwd=dest)
    head = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=dest, check=True,
                          capture_output=True, text=True).stdout.strip()
    assert head == commit, (dest, head)


def export(clone_dir, commit, prefix):
    """Write the tree at `commit` to STEP5_TOOLS/prefix (same as GitHub's tarball)."""
    dest = STEP5_TOOLS / prefix
    if dest.exists():
        return dest
    data = subprocess.run(['git', 'archive', '--format=tar', f'--prefix={prefix}/', commit],
                          cwd=clone_dir, check=True, capture_output=True).stdout
    STEP5_TOOLS.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(data)) as tf:
        tf.extractall(STEP5_TOOLS, filter='data')
    return dest


def transform(data, steps):
    for step in steps:
        kind = step['op']
        if kind == 'crlf':
            data = data.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
        elif kind == 'append':
            data = data + step['text'].encode()
        elif kind == 'replace':
            old, new = step['old'].encode(), step['new'].encode()
            assert data.count(old) == 1, step
            data = data.replace(old, new)
        elif kind == 'insert_blank_line_after':
            lines = data.split(b'\n')
            lines.insert(step['line'], b'')
            data = b'\n'.join(lines)
        else:
            raise ValueError(kind)
    return data


def main():
    check_only = '--check' in sys.argv[1:]
    sources = {}
    for name, src in MANIFEST['sources'].items():
        prefix = f"{src['export_name']}-{src['commit']}"
        if not check_only:
            cache = ROOT / 'validation/tools' / src['clone_dir']
            clone(src['url'], src['commit'], cache)
            export(cache, src['commit'], prefix)
        sources[name] = STEP5_TOOLS / prefix
    bad = []
    for path, entry in MANIFEST['files'].items():
        target = ROOT / path
        if not check_only:
            data = (sources[entry['source']] / entry['upstream_path']).read_bytes()
            data = transform(data, entry.get('changes', []))
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        if not target.exists() or sha(target) != entry['sha256']:
            bad.append(path)
    for name, src in MANIFEST['sources'].items():
        for rel, h in src.get('check_files', {}).items():
            p = sources[name] / rel
            if not p.exists() or sha(p) != h:
                bad.append(f'{name}:{rel}')
    if bad:
        print('MISMATCH:', *bad, sep='\n  ')
        sys.exit(1)
    print(f"third-party sources ready: {len(MANIFEST['files'])} restored files and "
          f"{sum(len(s.get('check_files', {})) for s in MANIFEST['sources'].values())} upstream files match")


if __name__ == '__main__':
    main()
