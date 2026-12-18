#!/usr/bin/env python3
"""
Together AI GPU Clusters -- Capacity Check and Polling

Checks where a GPU cluster of a given size fits, across regions and GPU SKUs, and can keep
polling until it does. Read-only: it creates nothing and bills nothing.

The capacity-check endpoint returns one aggregate answer per call, so a per-region, per-SKU view
needs one call per pair from list_regions. This script fans those calls out over a small thread
pool, retries 429 and 5xx, and records a per-cell error instead of aborting.

The `together` SDK (3.7) and `tg` CLI have no capacity-check method, so this script calls the REST
API with the standard library only.

Usage:
    python check_capacity.py regions
    python check_capacity.py sweep --storage-gib 1024 --format table
    python check_capacity.py sweep --sku H100_SXM --num-gpus 64 --storage-gib 10240 \\
        --provision-at 2027-01-05T00:00:00Z --duration-days 14 --format json
    python check_capacity.py sweep --sku B200_SXM --num-gpus 32 --include-pools --include-preemptible
    python check_capacity.py sweep --cluster-id <CLUSTER_ID> --num-gpus 16 --region us-central-8 --sku H100_SXM
    python check_capacity.py watch --sku B300_SXM --num-gpus 64 --interval 300 --max-duration 7200

Requires:
    Python 3.10+, no third-party packages
    export TOGETHER_API_KEY=your_key   # a *project* API key
    export TOGETHER_PROJECT_ID=proj_... # optional; otherwise read from whoami

Subcommands
  regions   List regions and the GPU SKUs each supports.
  sweep     One-shot capacity matrix over regions x SKUs.
  watch     Re-run the sweep on an interval; print changes; exit 0 once the
            target is satisfied (or 2 on timeout).

Endpoints used
  GET {base}/v1/compute/regions
  GET {base}/v1/compute/clusters/capacity/check
  GET {base}/v3/whoami              (only if TOGETHER_PROJECT_ID / --project-id unset)

Exit codes: 0 ok / target met, 1 usage or auth error, 2 watch timed out,
3 every capacity check failed.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import csv
import io
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

DEFAULT_BASE = "https://api.together.ai"
CAPACITY_FIELDS = [
    "has_capacity",
    "gpu_capacity",
    "shared_storage_capacity",
    "has_capacity_pool_capacity",
    "capacity_pool_ids",
    "capacity_pool_gpu_capacity",
    "capacity_pool_shared_storage_capacity",
    "preemptible_eligible",
    "preemptible_gpu_capacity",
]


class ApiError(Exception):
    def __init__(self, status: int | None, message: str):
        super().__init__(f"HTTP {status}: {message}" if status else message)
        self.status = status


# --------------------------------------------------------------------------- HTTP
class Client:
    def __init__(self, api_key: str, base: str, timeout: float = 30.0, retries: int = 3):
        self.api_key = api_key
        # Paths below carry their own version prefix; a 2.x-style base URL ending in /v1 would double it.
        self.base = base.rstrip("/").removesuffix("/v1")
        self.timeout = timeout
        self.retries = retries

    def get(self, path: str, params: dict | None = None) -> dict:
        query = ""
        if params:
            clean = {k: v for k, v in params.items() if v is not None}
            query = "?" + urllib.parse.urlencode(clean, doseq=True)
        url = f"{self.base}{path}{query}"
        req = urllib.request.Request(
            url,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Accept": "application/json",
                "User-Agent": "together-ai-skill-check-capacity/1.0",
            },
        )
        delay = 1.0
        for attempt in range(self.retries + 1):
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    return json.loads(resp.read().decode() or "{}")
            except urllib.error.HTTPError as e:
                body = e.read().decode(errors="replace")[:500]
                # Retry only throttling and server errors; 4xx is a real answer.
                if e.code in (429, 500, 502, 503, 504) and attempt < self.retries:
                    retry_after = e.headers.get("Retry-After") if e.headers else None
                    time.sleep(float(retry_after) if retry_after and retry_after.isdigit() else delay)
                    delay *= 2
                    continue
                raise ApiError(e.code, body) from None
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                if attempt < self.retries:
                    time.sleep(delay)
                    delay *= 2
                    continue
                raise ApiError(None, f"network error reaching {self.base}: {e}") from None
        raise ApiError(None, "unreachable")  # pragma: no cover


# --------------------------------------------------------------------------- API
def resolve_project_id(client: Client, explicit: str | None) -> str:
    if explicit:
        return explicit
    env = os.environ.get("TOGETHER_PROJECT_ID")
    if env:
        return env
    ident = client.get("/v3/whoami")
    if ident.get("type") != "project_api_key":
        raise ApiError(None, "TOGETHER_API_KEY must be a project API key "
                       f"(whoami returned type={ident.get('type')!r}). "
                       "Create one under the project's API keys settings, or pass --project-id.")
    proj = ident.get("project") or {}
    pid = proj.get("id")
    if not pid:
        raise ApiError(None, "whoami response had no project.id; pass --project-id")
    return pid


def list_regions(client: Client) -> list[dict]:
    data = client.get("/v1/compute/regions")
    regions = data.get("regions", data if isinstance(data, list) else [])
    return [
        {"name": r["name"], "supported_instance_types": list(r.get("supported_instance_types") or [])}
        for r in regions
    ]


def check(client: Client, project_id: str, region: str | None, sku: str | None, spec: dict) -> dict:
    params = {"project_id": project_id, "region": region, "instance_type": sku, **spec}
    return client.get("/v1/compute/clusters/capacity/check", params)


# --------------------------------------------------------------------------- sweep
def build_pairs(regions: list[dict], want_regions: set[str], want_skus: set[str]) -> list[tuple[str, str]]:
    pairs = []
    for r in regions:
        if want_regions and r["name"] not in want_regions:
            continue
        for sku in r["supported_instance_types"]:
            if want_skus and sku not in want_skus:
                continue
            pairs.append((r["name"], sku))
    return pairs


def sweep(client: Client, project_id: str, pairs: list[tuple[str, str]], spec: dict, workers: int) -> list[dict]:
    rows: list[dict] = []

    def one(pair):
        region, sku = pair
        row = {"region": region, "instance_type": sku}
        try:
            res = check(client, project_id, region, sku, spec)
            for f in CAPACITY_FIELDS:
                row[f] = res.get(f)
            row["error"] = None
        except ApiError as e:
            for f in CAPACITY_FIELDS:
                row[f] = None
            row["error"] = str(e)
        return row

    with cf.ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        rows = list(ex.map(one, pairs))
    rows.sort(key=lambda r: (r["instance_type"], r["region"]))
    return rows


def meets_target(row: dict, spec: dict, include_pools: bool, include_preemptible: bool) -> bool:
    if row.get("error"):
        return False
    need = spec.get("num_gpus") or 1
    ok = bool(row.get("has_capacity")) and (row.get("gpu_capacity") or 0) >= need
    if not ok and include_pools:
        ok = bool(row.get("has_capacity_pool_capacity")) and (row.get("capacity_pool_gpu_capacity") or 0) >= need
    if not ok and include_preemptible:
        # Preemptible GPUs are *added to* a cluster's on-demand/pool GPUs, not a standalone cluster.
        base = max(row.get("gpu_capacity") or 0,
                   (row.get("capacity_pool_gpu_capacity") or 0) if include_pools else 0)
        ok = bool(row.get("preemptible_eligible")) and base + (row.get("preemptible_gpu_capacity") or 0) >= need
    return ok


# --------------------------------------------------------------------------- output
def fmt_table(rows: list[dict], spec: dict, include_pools: bool, include_preemptible: bool) -> str:
    headers = ["SKU", "Region", "Fits?", "On-demand GPUs", "Storage GiB", "Pool GPUs", "Preempt GPUs", "Note"]
    out = []
    for r in rows:
        if r.get("error"):
            out.append([r["instance_type"], r["region"], "ERR", "-", "-", "-", "-", r["error"][:60]])
            continue
        fits = "YES" if meets_target(r, spec, include_pools, include_preemptible) else "no"
        pools = r.get("capacity_pool_gpu_capacity") if r.get("has_capacity_pool_capacity") or r.get("capacity_pool_ids") else "-"
        pre = r.get("preemptible_gpu_capacity") if r.get("preemptible_eligible") else "-"
        # Every cluster needs a shared volume; without --storage-gib a row can fit on GPUs alone.
        note = ("no room for a new shared volume" if fits == "YES" and not spec.get("shared_volume_size_gib")
                and not r.get("shared_storage_capacity") else "")
        out.append([r["instance_type"], r["region"], fits, r.get("gpu_capacity"),
                    r.get("shared_storage_capacity"), pools, pre, note])
    widths = [max(len(str(x)) for x in col) for col in zip(headers, *out)] if out else [len(h) for h in headers]
    line = lambda cells: "  ".join(str(c).ljust(w) for c, w in zip(cells, widths)).rstrip()
    return "\n".join([line(headers), line(["-" * w for w in widths])] + [line(r) for r in out])


def fmt_csv(rows: list[dict]) -> str:
    buf = io.StringIO()
    cols = ["region", "instance_type"] + CAPACITY_FIELDS + ["error"]
    w = csv.DictWriter(buf, fieldnames=cols)
    w.writeheader()
    for r in rows:
        r2 = dict(r)
        if isinstance(r2.get("capacity_pool_ids"), list):
            r2["capacity_pool_ids"] = ";".join(r2["capacity_pool_ids"])
        w.writerow({c: r2.get(c) for c in cols})
    return buf.getvalue()


def emit(rows, args, spec, checked_at):
    payload = {
        "checked_at": checked_at,
        "spec": spec,
        "results": rows,
        "fits": [f"{r['instance_type']}@{r['region']}" for r in rows
                 if meets_target(r, spec, args.include_pools, args.include_preemptible)],
    }
    if args.format == "json":
        text = json.dumps(payload, indent=2)
    elif args.format == "csv":
        text = fmt_csv(rows)
    else:
        text = f"Checked {checked_at}  spec={json.dumps(spec)}\n" + fmt_table(
            rows, spec, args.include_pools, args.include_preemptible)
    if args.out:
        with open(args.out, "w") as fh:
            fh.write(text if args.format != "table" else json.dumps(payload, indent=2))
    return text, payload


def diff(prev: dict[tuple, dict], rows: list[dict], spec, args) -> list[str]:
    changes = []
    for r in rows:
        key = (r["region"], r["instance_type"])
        old = prev.get(key)
        if old is None:
            continue
        o_fit = meets_target(old, spec, args.include_pools, args.include_preemptible)
        n_fit = meets_target(r, spec, args.include_pools, args.include_preemptible)
        label = f"{r['instance_type']}@{r['region']}"
        if o_fit != n_fit:
            changes.append(f"{label}: {'now FITS' if n_fit else 'no longer fits'} "
                           f"(on-demand {old.get('gpu_capacity')} -> {r.get('gpu_capacity')})")
        elif old.get("gpu_capacity") != r.get("gpu_capacity") and not r.get("error"):
            changes.append(f"{label}: on-demand GPUs {old.get('gpu_capacity')} -> {r.get('gpu_capacity')}")
    return changes


# --------------------------------------------------------------------------- CLI
def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--base-url", default=os.environ.get("TOGETHER_BASE_URL", DEFAULT_BASE))
    p.add_argument("--project-id", help="Skip whoami; defaults to $TOGETHER_PROJECT_ID")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("regions", help="List regions and supported GPU SKUs").add_argument(
        "--format", choices=["table", "json"], default="table")

    def add_check_args(sp):
        sp.add_argument("--region", action="append", default=[], help="Repeatable / comma-separated. Default: all")
        sp.add_argument("--sku", "--instance-type", dest="sku", action="append", default=[],
                        help="GPU type, e.g. H100_SXM. Repeatable / comma-separated. Default: all")
        sp.add_argument("--num-gpus", type=int)
        sp.add_argument("--storage-gib", type=int, dest="shared_volume_size_gib")
        sp.add_argument("--capacity-pool-id")
        sp.add_argument("--provision-at", help="RFC 3339, e.g. 2027-01-05T00:00:00Z")
        g = sp.add_mutually_exclusive_group()
        g.add_argument("--decommission-at", help="RFC 3339")
        g.add_argument("--duration-days", type=int)
        sp.add_argument("--cluster-id", dest="instance_cluster_id", help="Existing cluster, for resize checks")
        sp.add_argument("--include-pools", action="store_true", help="Count reserved capacity pools as a fit")
        sp.add_argument("--include-preemptible", action="store_true", help="Count preemptible GPUs as a fit")
        sp.add_argument("--format", choices=["table", "json", "csv"], default="table")
        sp.add_argument("--out", help="Also write results (JSON for table/json, CSV for csv) to this path")
        sp.add_argument("--workers", type=int, default=4, help="Parallel requests (keep low; default 4)")

    add_check_args(sub.add_parser("sweep", help="One-shot capacity matrix"))
    w = sub.add_parser("watch", help="Poll until target capacity appears")
    add_check_args(w)
    w.add_argument("--interval", type=float, default=300, help="Seconds between sweeps (default 300, min 30)")
    w.add_argument("--max-duration", type=float, default=3600, help="Give up after N seconds (default 3600)")
    w.add_argument("--keep-going", action="store_true", help="Don't exit on first fit; run until max-duration")
    return p.parse_args(argv)


def split_multi(vals: list[str]) -> set[str]:
    return {x.strip() for v in vals for x in v.split(",") if x.strip()}


def main(argv=None) -> int:
    args = parse_args(argv)
    key = os.environ.get("TOGETHER_API_KEY")
    if not key:
        print("error: TOGETHER_API_KEY is not set (needs a project API key)", file=sys.stderr)
        return 1
    client = Client(key, args.base_url)

    try:
        regions = list_regions(client)
    except ApiError as e:
        print(f"error: listing regions failed: {e}", file=sys.stderr)
        return 1

    if args.cmd == "regions":
        if args.format == "json":
            print(json.dumps(regions, indent=2))
        else:
            for r in regions:
                print(f"{r['name']:<20} {', '.join(r['supported_instance_types']) or '(none)'}")
        return 0

    try:
        project_id = resolve_project_id(client, args.project_id)
    except ApiError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    want_r, want_s = split_multi(args.region), split_multi(args.sku)
    known_r = {r["name"] for r in regions}
    known_s = {s for r in regions for s in r["supported_instance_types"]}
    unknown = sorted((want_r - known_r)) + sorted((want_s - known_s))
    if unknown:
        print(f"warning: not in list_regions(): {', '.join(unknown)}. "
              f"Known regions: {', '.join(sorted(known_r))}; SKUs: {', '.join(sorted(known_s))}", file=sys.stderr)
    pairs = build_pairs(regions, want_r, want_s)
    if not pairs:
        print("error: no region/SKU combinations match the filters", file=sys.stderr)
        return 1

    spec = {k: v for k, v in {
        "num_gpus": args.num_gpus,
        "shared_volume_size_gib": args.shared_volume_size_gib,
        "capacity_pool_id": args.capacity_pool_id,
        "provision_at": args.provision_at,
        "decommission_at": args.decommission_at,
        "duration_days": args.duration_days,
        "instance_cluster_id": args.instance_cluster_id,
    }.items() if v is not None}
    if "shared_volume_size_gib" not in spec and "instance_cluster_id" not in spec:
        print("note: no --storage-gib given. Every cluster needs a shared volume, so a GPU-only fit can "
              "still fail to create; pass the planned volume size (e.g. 1024) unless attaching an "
              "existing volume.", file=sys.stderr)

    if args.cmd == "sweep":
        rows = sweep(client, project_id, pairs, spec, args.workers)
        text, _ = emit(rows, args, spec, now())
        print(text)
        return 3 if all(r.get("error") for r in rows) else 0

    # watch
    interval = max(30.0, args.interval)
    deadline = time.monotonic() + args.max_duration
    prev: dict[tuple, dict] = {}
    n = 0
    while True:
        n += 1
        rows = sweep(client, project_id, pairs, spec, args.workers)
        ts = now()
        fits = [r for r in rows if meets_target(r, spec, args.include_pools, args.include_preemptible)]
        if n == 1:
            text, _ = emit(rows, args, spec, ts)
            print(text, flush=True)
        else:
            emit(rows, args, spec, ts)  # refresh --out file
            changes = diff(prev, rows, spec, args)
            errs = sum(1 for r in rows if r.get("error"))
            summary = f"[{ts}] poll #{n}: {len(fits)}/{len(rows)} fit" + (f", {errs} errors" if errs else "")
            print(summary + ("" if not changes else "\n  " + "\n  ".join(changes)), flush=True)
        prev = {(r["region"], r["instance_type"]): r for r in rows}
        if fits and not args.keep_going:
            print("TARGET MET: " + ", ".join(f"{r['instance_type']}@{r['region']} "
                                             f"({r.get('gpu_capacity')} GPUs)" for r in fits), flush=True)
            return 0
        if time.monotonic() + interval > deadline:
            if args.keep_going and fits:
                return 0
            print(f"TIMEOUT: no fit after {n} polls", flush=True)
            return 2
        time.sleep(interval)


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


if __name__ == "__main__":
    sys.exit(main())
