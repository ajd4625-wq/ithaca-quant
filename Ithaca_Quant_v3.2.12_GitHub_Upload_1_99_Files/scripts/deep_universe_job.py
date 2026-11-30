"""OFFLINE batched per-stock three-agent tournament over a listed or supplied universe.

Examples:
  python scripts/deep_universe_job.py --all-listed --offset 0 --count 50 --out deep_results
  python scripts/deep_universe_job.py --all-listed --count 0 --out deep_results
  python scripts/deep_universe_job.py --tickers NVDA AAPL MSFT --out deep_results
  python scripts/deep_universe_job.py --panel-csv exported_panel.csv --out deep_results

No model training takes place in Streamlit; free Yahoo access may be throttled.
A current-listed universe is NOT a complete historical/delisted-stock universe.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd

from ithaca_quant.data import download_market_data
from ithaca_quant.universe import fetch_current_universe
from ithaca_quant.features import build_panel
from ithaca_quant.historical_archive import load_historical_archive
from ithaca_quant.deep_stock_research import DepthConfig, evaluate_stock, finalize_universe, _blank


def _json_safe(item):
    if isinstance(item, dict):
        return {k:_json_safe(v) for k,v in item.items()}
    if isinstance(item, (list, tuple)):
        return [_json_safe(v) for v in item]
    if isinstance(item, (bool,np.bool_)):
        return bool(item)
    if isinstance(item, (np.integer,int)):
        return int(item)
    if isinstance(item, (np.floating,float)):
        return float(item) if np.isfinite(item) else None
    if isinstance(item, pd.Timestamp):
        return item.isoformat()
    return item


def _atomic_csv(frame:pd.DataFrame, dest:Path):
    tmp=dest.with_suffix(dest.suffix+".tmp")
    frame.to_csv(tmp,index=False)
    tmp.replace(dest)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    choice=p.add_mutually_exclusive_group(required=True)
    choice.add_argument("--all-listed", action="store_true", help="Use Nasdaq Trader's CURRENT listing directory")
    choice.add_argument("--tickers", nargs="+", help="Selected current symbols")
    choice.add_argument("--panel-csv", type=Path, help="Existing feature panel; provenance is unverified")
    choice.add_argument("--archive", type=Path, help="Private historical archive ZIP with permanent security IDs")
    p.add_argument("--years", type=int, default=6)
    p.add_argument("--horizon", type=int, choices=(5,10,20,40,60), default=20)
    p.add_argument("--offset", type=int, default=0)
    p.add_argument("--count", type=int, default=40, help="Current-list symbols in this run; 0 means all")
    p.add_argument("--batch-size", type=int, default=4)
    p.add_argument("--out", type=Path, default=Path("deep_results"))
    p.add_argument("--no-resume", action="store_true")
    args=p.parse_args(argv)
    if not 3<=args.years<=15 or not 0<=args.offset or not 0<=args.count or not 1<=args.batch_size<=20:
        p.error("Invalid years, offset, count or bounded batch size")
    cfg=DepthConfig(horizon=args.horizon)
    args.out.mkdir(parents=True,exist_ok=True)
    panel=None; archive_market=None; archive=None
    if args.panel_csv:
        panel=pd.read_csv(args.panel_csv,parse_dates=["date","label_end"])
        symbols=sorted(panel.ticker.astype(str).unique().tolist())
        source="Unverified supplied historical panel (no independently certified delistings)"
    elif args.archive:
        archive=load_historical_archive(args.archive.read_bytes())
        archive_market=archive.market
        symbols=[s for s in archive_market.close.columns if s!="SPY"]
        source="Private archive (supplier identity and terminal payoffs require independent audit)"
    elif args.tickers:
        symbols=list(dict.fromkeys(str(t).upper() for t in args.tickers if t.upper()!="SPY"))
        source="Yahoo Finance requested current tickers (survivorship-biased)"
    else:
        directory=fetch_current_universe()
        symbols=directory.listings.data_ticker.astype(str).tolist()
        source="Nasdaq Trader CURRENT-listed universe + Yahoo Finance (NOT point-in-time)"
    total_available=len(symbols)
    end=total_available if args.count==0 else min(total_available,args.offset+args.count)
    selected=symbols[args.offset:end]
    if not selected:
        p.error("No stocks in selected offset/count range")
    # Resume only a run with exactly the same ordered scope and research settings.
    fingerprint=hashlib.sha256(json.dumps({"symbols":selected,"horizon":args.horizon,
                  "years":args.years,"source":source,"offset":args.offset},sort_keys=True).encode()).hexdigest()
    manifest_path=args.out/"deep_stock_manifest.json"
    output=args.out/"deep_stock_scores.csv"
    rows=[]
    if output.exists() and not args.no_resume:
        if not manifest_path.exists():
            raise ValueError("Existing scores without manifest: use another output directory")
        old=json.loads(manifest_path.read_text())
        if old.get("fingerprint")!=fingerprint:
            raise ValueError("Previous data scope differs; choose a new output directory")
        rows=pd.read_csv(output).to_dict("records")
    visited={str(r["ticker"]) for r in rows}
    for i in range(0,len(selected),args.batch_size):
        group=selected[i:i+args.batch_size]
        todo=[s for s in group if s not in visited]
        if not todo: continue
        try:
            if panel is not None:
                sub=panel.loc[panel.ticker.astype(str).isin(todo)].copy()
            elif archive_market is not None:
                market=archive_market
                close=market.close.reindex(columns=["SPY",*todo])
                volume=market.volume.reindex(columns=["SPY",*todo])
                raw=market.raw_close.reindex(columns=["SPY",*todo]) if market.raw_close is not None else None
                sub=build_panel(close,volume,horizon=args.horizon,raw_close=raw,
                                fundamentals=archive.fundamentals or None)
            else:
                market=download_market_data(todo,years=args.years,min_history=300,batch_size=len(todo)+1)
                sub=build_panel(market.close,market.volume,horizon=args.horizon,raw_close=market.raw_close)
            asof=pd.Timestamp(sub.date.max()).normalize() if len(sub) else pd.Timestamp.today().normalize()
            for ticker in todo:
                f=sub.loc[sub.ticker.astype(str)==ticker]
                if f.empty:
                    result=_blank(ticker,asof,"NO_VERIFIED_HISTORY")
                else:
                    try:
                        result=evaluate_stock(f,asof,cfg)
                    except (ValueError,TypeError,KeyError,ArithmeticError) as exc:
                        result=_blank(ticker,asof,"INVALID_SOURCE_DATA")
                        result["diagnostic"] = f"{type(exc).__name__}: {str(exc)[:120]}"
                rows.append(result); visited.add(ticker)
        except Exception as exc:
            # A failed source fetch is never treated as a zero return or a signal.
            for ticker in todo:
                result=_blank(ticker,pd.Timestamp.today().normalize(),"SOURCE_UNAVAILABLE")
                result["diagnostic"]=f"{type(exc).__name__}: {str(exc)[:120]}"
                rows.append(result); visited.add(ticker)
        completed=len(visited)==len(selected)
        # Global FDR is disabled for partial subsets and source failures.
        full_scope=(completed and args.offset==0 and end==total_available and
                    all(row["status"]!="SOURCE_UNAVAILABLE" for row in rows))
        final=finalize_universe(pd.DataFrame(rows),full_coverage=full_scope)
        final["source"] = source
        _atomic_csv(final,output)
        counts=final.status.value_counts().to_dict()
        summary=dict(version="3.2.10",source=source,fingerprint=fingerprint,
                    requested_scope_count=len(selected),available_universe_count=total_available,
                    processed_count=len(visited),fully_processed=completed,
                    covers_entire_input_universe=full_scope,
                    covers_every_current_listed_stock=bool(full_scope and args.all_listed),
                    complete_historical_delisting_coverage=False,
                    audited_stocks=int((final.status=="AUDITED_RESEARCH_ONLY").sum()),
                    globally_qualified_stocks=int(final.global_audit_qualified.sum()),
                    warning="Only eligible, source-available stocks are modeled. Current-listed Yahoo history is survivorship-biased; historical lift is NOT live superiority.",
                    status_counts=counts)
        manifest_path.write_text(json.dumps(_json_safe(summary),indent=2,allow_nan=False))
        print(f"Processed {len(visited)}/{len(selected)} securities. Qualified (historical only): {summary['globally_qualified_stocks']}",flush=True)
    return 0


if __name__=="__main__":
    raise SystemExit(main())
