"""Child worker started BY Streamlit (not GitHub) for all listed stocks.

Uses unchanged production feature builder and three-model tournament. Progress
is an atomic file; partial snapshots are never presented as complete forecasts.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import os
import sys
import time
import traceback
import threading

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ithaca_quant.website_scan import write_status, read_status, worker_rss_mb, _memory_limit_mb
from scripts.run_universe_snapshot import build_snapshot


def execute(config: dict, output: Path, status_path: Path, *, preview_path=None, builder=build_snapshot):
    began = time.monotonic()
    previous = read_status(status_path)
    attempts = int(previous.get('attempts', 1))
    finished = threading.Event()
    def monitor():
        # A child process that exceeds its safety budget must exit itself,
        # before the Streamlit process is at risk from cgroup OOM pressure.
        while not finished.wait(1.5):
            rss = worker_rss_mb(os.getpid())
            budget = _memory_limit_mb()
            if rss is not None and rss > budget:
                write_status(status_path, dict(stage='error', pid=os.getpid(),
                    attempts=attempts, updated_epoch=time.time(),
                    message=f'Worker exceeded {budget:.0f} MB safety budget; scan incomplete'))
                os._exit(86)
    threading.Thread(target=monitor, daemon=True, name='memory-safety').start()
    def progress(stage, finished=0, total=0, message=''):
        write_status(status_path, dict(stage=str(stage), pid=os.getpid(),
                     updated_epoch=time.time(), attempts=attempts, finished=int(finished), total=int(total),
                     elapsed_seconds=round(time.monotonic()-began, 1), message=str(message)))
    try:
        progress('directory', message='Loading eligible exchange listings')
        builder(scan_size=config['scan_size'], shortlist=config['shortlist_count'],
                years=config['years'], horizon=config['horizon'],
                boom_pct=config['boom_pct'], fast=config['fast_mode'],
                output=output, progress=progress, use_incremental_cache=True,
                preview_path=preview_path)
        progress('done', 1, 1, 'All requested listings processed; final forecasts published')
        finished.set()
        return 0
    except Exception as exc:
        # Keep a previously valid snapshot intact, but never label it current.
        progress('error', message=f'{type(exc).__name__}: {str(exc)[:350]}')
        finished.set()
        traceback.print_exc()
        return 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--config-json', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--status', type=Path, required=True)
    parser.add_argument('--preview', type=Path)
    args = parser.parse_args()
    config = json.loads(args.config_json)
    if set(config) != {'scan_size', 'shortlist_count', 'years', 'horizon', 'boom_pct', 'fast_mode'}:
        raise ValueError('Unexpected scan configuration')
    return execute(config, args.output, args.status, preview_path=args.preview)

if __name__ == '__main__':
    raise SystemExit(main())
