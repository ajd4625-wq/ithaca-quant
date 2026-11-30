"""Small, auditable results from an OFFLINE universe job, never model work in Streamlit.

No predictions are changed here: the worker runs the same feature builder,
forecast_asof and signal planner as the original web path. The website reads
only the completed snapshot. These public *current* listings do not resolve
survivorship bias, and a stale snapshot must be explicitly labelled as stale.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path
import gzip
import json
import os
import tempfile

import pandas as pd

from .data import MarketData

SCHEMA = 1
DEFAULT_PATH = Path(__file__).resolve().parents[1] / 'snapshots' / 'universe_snapshot_v1.json.gz'
MAX_COMPRESSED_BYTES = 30 * 1024 * 1024
MAX_EXPANDED_BYTES = 200 * 1024 * 1024


class SnapshotError(ValueError):
    pass


def scan_config(scan_size, shortlist_count, years, horizon, boom_pct, fast_mode):
    return dict(scan_size=str(scan_size), shortlist_count=int(shortlist_count),
                years=int(years), horizon=int(horizon), boom_pct=int(boom_pct),
                fast_mode=bool(fast_mode))


def _frame(frame: pd.DataFrame) -> str:
    return frame.to_json(orient='split', date_format='iso', date_unit='ms', double_precision=15)


def _read_frame(value: str, date_index: bool = False) -> pd.DataFrame:
    frame = pd.read_json(StringIO(value), orient='split', convert_dates=False)
    if date_index:
        frame.index = pd.to_datetime(frame.index, utc=True, errors='raise').tz_localize(None).normalize()
    if 'date' in frame.columns:
        frame['date'] = pd.to_datetime(frame['date'], errors='raise')
    if 'label_end' in frame.columns:
        frame['label_end'] = pd.to_datetime(frame['label_end'], errors='coerce')
    return frame


@dataclass
class UniverseSnapshot:
    config: dict
    updated: datetime
    asof: pd.Timestamp
    market: MarketData
    selected: pd.DataFrame
    all_screened: pd.DataFrame
    rank: pd.DataFrame
    listings: pd.DataFrame
    scanned: int
    downloaded: int
    excluded: int
    pipeline_note: str


def write_snapshot(path, *, config, market: MarketData, selected, all_screened,
                   rank, listings, scanned, downloaded, excluded, pipeline_note=''):
    """Atomic replace only after a complete job. Never persist partial model results."""
    if 'SPY' not in market.close.columns or rank.empty or selected.empty:
        raise SnapshotError('Refusing an incomplete/empty universe forecast')
    asof = pd.Timestamp(rank['date'].max())
    if pd.isna(asof) or asof > market.close.index.max():
        raise SnapshotError('Model as-of date is invalid or ahead of price history')
    if not set(rank['ticker']).issubset(set(market.close.columns)):
        raise SnapshotError('Ranked tickers are not covered by the price history')
    doc = {
        'schema': SCHEMA, 'config': config, 'updated_utc': datetime.now(timezone.utc).isoformat(),
        'asof': asof.isoformat(), 'source': market.source, 'pipeline_note': str(pipeline_note),
        'excluded_symbols': market.excluded,
        'scanned': int(scanned), 'downloaded': int(downloaded), 'excluded': int(excluded),
        'market_close': _frame(market.close), 'market_volume': _frame(market.volume),
        'market_raw_close': _frame(market.raw_close) if market.raw_close is not None else None,
        'selected': _frame(selected), 'all_screened': _frame(all_screened),
        'rank': _frame(rank), 'listings': _frame(listings),
    }
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix='.snapshot-', suffix='.gz')
    try:
        with os.fdopen(fd, 'wb') as out:
            with gzip.GzipFile(filename='', mode='wb', fileobj=out, compresslevel=6, mtime=0) as archive:
                archive.write(json.dumps(doc, allow_nan=False, separators=(',', ':')).encode('utf-8'))
        if os.path.getsize(temp) > MAX_COMPRESSED_BYTES:
            raise SnapshotError('Snapshot exceeds bounded web reader size')
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
    return path


def read_snapshot(path=DEFAULT_PATH, *, expected_config=None) -> UniverseSnapshot:
    """Load only a complete, matching, size-bounded and current-schema snapshot."""
    path = Path(path)
    if not path.is_file():
        raise SnapshotError('No offloaded universe snapshot has been published')
    if path.stat().st_size > MAX_COMPRESSED_BYTES:
        raise SnapshotError('Snapshot is too large for the Streamlit web process')
    try:
        with gzip.open(path, 'rb') as src:
            content = src.read(MAX_EXPANDED_BYTES + 1)
        if len(content) > MAX_EXPANDED_BYTES:
            raise SnapshotError('Snapshot expanded beyond the memory-safe bound')
        doc = json.loads(content)
    except (OSError, ValueError, UnicodeDecodeError) as exc:
        raise SnapshotError('Offloaded snapshot is corrupt or not valid JSON') from exc
    if doc.get('schema') != SCHEMA:
        raise SnapshotError('Snapshot format changed; rerun the GitHub research job')
    if expected_config is not None and doc.get('config') != expected_config:
        raise SnapshotError('Published snapshot settings differ from this dashboard')
    try:
        prices = _read_frame(doc['market_close'], True)
        volumes = _read_frame(doc['market_volume'], True)
        raw = _read_frame(doc['market_raw_close'], True) if doc.get('market_raw_close') else None
        market = MarketData(prices, volumes, str(doc['source']), list(doc['excluded_symbols']),
                            raw_close=raw)
        rank = _read_frame(doc['rank'])
        selected = _read_frame(doc['selected'])
        all_screened = _read_frame(doc['all_screened'])
        listings = _read_frame(doc['listings'])
        asof = pd.Timestamp(doc['asof'])
        stamp = datetime.fromisoformat(doc['updated_utc'])
        if stamp.tzinfo is None:
            raise ValueError('No timestamp timezone')
        if ('SPY' not in prices.columns or rank.empty or selected.empty or
                pd.Timestamp(rank['date'].max()) != asof or
                asof > prices.index.max() or
                not set(rank['ticker']).issubset(set(prices.columns))):
            raise ValueError('Inconsistent stock universe snapshot')
        return UniverseSnapshot(dict(doc['config']), stamp, asof, market, selected,
                                all_screened, rank, listings, int(doc['scanned']),
                                int(doc['downloaded']), int(doc['excluded']),
                                str(doc.get('pipeline_note', '')))
    except (KeyError, ValueError, TypeError) as exc:
        raise SnapshotError('Incomplete or inconsistent offloaded snapshot') from exc
