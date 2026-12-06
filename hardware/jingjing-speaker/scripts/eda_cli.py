"""Capture the documented LCEDA Pro CLI without opening an interactive window.

Only `open --headless true` is allowed. The editor itself implements headless;
CREATE_NO_WINDOW only prevents a console window and is not the UI guarantee.
"""
from __future__ import annotations
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
EXE = Path(os.environ.get('JINGJING_EDA_EXE', r'C:\Program Files\lceda-pro\lceda-pro.exe'))

def main():
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser()
    parser.add_argument('--label', required=True)
    parser.add_argument('--code-file', type=Path)
    parser.add_argument('--timeout', type=int, default=120)
    parser.add_argument('--brief', action='store_true', help='Keep full evidence on disk, print only status')
    parser.add_argument('args', nargs=argparse.REMAINDER)
    opts = parser.parse_args()
    args = opts.args
    if args and args[0] == '--':
        args = args[1:]
    if not args or args[0] in ('activate', 'stop'):
        raise SystemExit('Explicit non-activating CLI command required')
    if args[0] == 'open' and '--help' not in args and not any(args[i:i+2] == ['--headless', 'true'] for i in range(len(args)-1)):
        raise SystemExit('open requires --headless true')
    source_evidence = None
    if opts.code_file:
        source_bytes = opts.code_file.read_bytes()
        source_sha = hashlib.sha256(source_bytes).hexdigest()
        archive = ROOT/'verification'/'cli_inputs'/f'{source_sha}.js'
        archive.parent.mkdir(parents=True, exist_ok=True)
        if not archive.exists():
            archive.write_bytes(source_bytes)
        source_evidence = {'path': str(opts.code_file.resolve()), 'sha256': source_sha,
                           'archive': str(archive), 'bytes': len(source_bytes)}
        # Official invoke --code-file avoids Windows' command-line length limit.
        args += ['--code-file', str(opts.code_file.resolve())]
    timed_out = False
    try:
        completed = subprocess.run([str(EXE), *args], capture_output=True,
            timeout=opts.timeout,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        completed = subprocess.CompletedProcess(args, 124, exc.stdout or b'', exc.stderr or b'')
    def decode(raw):
        try:
            return raw.decode('utf-8'), 'utf-8'
        except UnicodeDecodeError:
            return raw.decode('gb18030', errors='replace'), 'gb18030-with-replacement-if-required'
    out, encoding = decode(completed.stdout)
    err, err_encoding = decode(completed.stderr)
    out = out.strip()
    try:
        result = json.loads(out)
    except json.JSONDecodeError:
        result = {'text': out}
    record = {'executable': str(EXE), 'arguments': args,
        'source_evidence': source_evidence,
        'returncode': completed.returncode, 'timed_out': timed_out, 'result': result, 'stderr': err,
        'stdout_encoding': encoding, 'stderr_encoding': err_encoding}
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    safe = ''.join(c if c.isalnum() or c in '-_' else '_' for c in opts.label)
    dest = ROOT/'verification'/'cli'/f'{stamp}_{safe}.json'
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8')
    summary = {'evidence': str(dest), 'returncode': completed.returncode, 'timed_out': timed_out, 'ok': result.get('ok')}
    print(json.dumps(summary if opts.brief else {'evidence': str(dest), **record}, ensure_ascii=False))
    if completed.returncode or result.get('ok') is False:
        raise SystemExit(completed.returncode or 1)

if __name__ == '__main__':
    main()
