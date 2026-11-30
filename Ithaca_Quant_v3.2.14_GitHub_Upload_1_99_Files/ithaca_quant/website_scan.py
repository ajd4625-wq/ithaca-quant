"""Website-controlled, isolated, self-refreshing universe scan process.

The browser launches and observes a bounded child process; it does not train
models on Streamlit's main thread. We keep the original full-universe selection
and forecast pipeline, with an incremental Yahoo history cache. This never
claims a 60-second cold-start deadline or silently reduces the universe.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

from .universe_snapshot import scan_config

ROOT = Path(__file__).resolve().parents[1]
# Local non-GitHub state: a restart may erase it. A persistent data volume can
# be configured by the server operator if available.
DEFAULT_STATE = Path(tempfile.gettempdir()) / 'ithaca_website_scans'
SCAN_TTL_SECONDS = 30 * 60
ERROR_COOLDOWN_SECONDS = 120
MAX_STATUS_BYTES = 20_000


def scan_paths(config: dict, *, root: Path | None = None) -> dict:
    folder = Path(root or os.getenv('ITHACA_WEBSITE_SCAN_DIR', '') or DEFAULT_STATE)
    # The canonical JSON hash prevents cache collisions across risk/forecast settings.
    digest = hashlib.sha256(json.dumps(config, sort_keys=True, separators=(',', ':')).encode()).hexdigest()[:18]
    job = folder / digest
    return dict(folder=job, snapshot=job / 'universe_snapshot_v1.json.gz',
                status=job / 'status.json', preview=job / 'screen_preview.json', log=job / 'worker.log',
                lock=job / '.lock')


def read_status(path: Path) -> dict:
    path = Path(path)
    try:
        if path.stat().st_size > MAX_STATUS_BYTES:
            return {'stage': 'error', 'error': 'Oversized progress file'}
        result = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(result, dict):
            raise ValueError('Status is not a JSON object')
        return result
    except (OSError, json.JSONDecodeError, ValueError):
        return {'stage': 'idle'}


def write_status(path: Path, status: dict):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp.' + str(os.getpid()))
    try:
        tmp.write_text(json.dumps(status, separators=(',', ':'), default=str), encoding='utf-8')
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def pid_alive(pid) -> bool:
    try:
        if int(pid) <= 0:
            return False
        os.kill(int(pid), 0)
        # Linux child zombies are no longer running; worker may exit without
        # being waited on when Streamlit reruns.
        try:
            stat = Path(f'/proc/{int(pid)}/stat').read_text().split()
            if len(stat) > 2 and stat[2] == 'Z':
                return False
        except (OSError, IndexError):
            pass
        return True
    except (ValueError, TypeError, OSError):
        return False


def release_unused_memory() -> None:
    """Best-effort allocator trim between large pipeline stages (Linux/Cloud).

    Trimming only free heap pages cannot change any feature or prediction.
    Streamlit Cloud normally uses glibc; other systems simply skip the trim.
    """
    import gc
    gc.collect()
    if sys.platform == 'linux':
        try:
            import ctypes
            ctypes.CDLL('libc.so.6').malloc_trim(0)
        except (OSError, AttributeError):
            pass


def worker_rss_mb(pid) -> float | None:
    try:
        for line in Path(f'/proc/{int(pid)}/status').read_text().splitlines():
            if line.startswith('VmRSS:'):
                return int(line.split()[1]) / 1024
    except (OSError, ValueError, IndexError):
        pass
    return None


def _memory_limit_mb() -> float:
    """Stay below Cloud's cgroup budget instead of letting the OS kill Streamlit."""
    try:
        hard = int(Path('/sys/fs/cgroup/memory.max').read_text())
        if 0 < hard < 1 << 50:
            return max(225., min(780., hard / (1024*1024) * 0.67))
    except (OSError, ValueError):
        pass
    return 800.


@contextmanager
def _locked(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a+b') as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def job_state(config: dict, *, root: Path | None = None) -> dict:
    paths = scan_paths(config, root=root)
    status = read_status(paths['status'])
    if status.get('stage') in ('starting', 'directory', 'screening', 'deep_prices', 'features', 'modeling', 'publishing'):
        if not pid_alive(status.get('pid')):
            # A worker killed by the host cannot update its own progress.
            status = {**status, 'stage': 'error', 'updated_epoch': time.time(),
                      'error': ('The research worker ended during ' + str(status.get('stage','unknown')) +
                                '. No completed forecast was published. Check worker.log for a memory/resource failure or traceback.')}
            write_status(paths['status'], status)
        else:
            rss = worker_rss_mb(status.get('pid'))
            limit = _memory_limit_mb()
            if rss is not None and rss > limit:
                try:
                    os.kill(int(status['pid']), signal.SIGTERM)
                except (ValueError, ProcessLookupError, PermissionError):
                    pass
                status = {**status, 'stage': 'error', 'updated_epoch': time.time(),
                          'error': f'Research worker reached its {limit:.0f} MB safety limit. Website protected; full scan incomplete.'}
                write_status(paths['status'], status)
    status['snapshot_available'] = paths['snapshot'].is_file()
    status['snapshot_path'] = str(paths['snapshot'])
    return status


def start_or_resume(config: dict, *, root: Path | None = None, force=False,
                    python_executable: str | None = None, worker_script: Path | None = None,
                    now: float | None = None) -> dict:
    paths = scan_paths(config, root=root)
    now = time.time() if now is None else float(now)
    with _locked(paths['lock']):
        status = job_state(config, root=root)
        if status.get('stage') in ('starting', 'directory', 'screening', 'deep_prices', 'features', 'modeling', 'publishing'):
            return status
        if paths['snapshot'].is_file() and not force:
            age = now - paths['snapshot'].stat().st_mtime
            if age < SCAN_TTL_SECONDS:
                return status
        if not force and status.get('stage') == 'error':
            if int(status.get('attempts', 1)) >= 3:
                return status  # Two automatic retries maximum.
            if now - float(status.get('updated_epoch', 0)) < ERROR_COOLDOWN_SECONDS:
                return status
        exe = python_executable or sys.executable
        script = worker_script or (ROOT / 'scripts' / 'run_website_universe.py')
        cmd = [exe, str(script), '--config-json', json.dumps(config, separators=(',', ':')),
               '--output', str(paths['snapshot']), '--status', str(paths['status']),
               '--preview', str(paths['preview'])]
        paths['folder'].mkdir(parents=True, exist_ok=True)
        paths['preview'].unlink(missing_ok=True)  # Never display an earlier run's shortlist.
        with paths['log'].open('ab') as log:
            process = subprocess.Popen(cmd, cwd=str(ROOT), stdout=log,
                                       stderr=subprocess.STDOUT,
                                       start_new_session=True,
                                       close_fds=True)
        initial = dict(stage='starting', pid=process.pid, updated_epoch=now,
                       attempts=(1 if force or status.get('stage') == 'done'
                                 else int(status.get('attempts', 0)) + 1),
                       finished=0, total=0, message='Starting website scan')
        write_status(paths['status'], initial)
        return {**initial, 'snapshot_available': paths['snapshot'].is_file(),
                'snapshot_path': str(paths['snapshot'])}
