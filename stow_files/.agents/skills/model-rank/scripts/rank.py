#!/usr/bin/env python3
"""Rank language models for a task profile from an Artificial Analysis snapshot.

Consolidates published benchmark scores (no benchmarks are run here): each
Artificial Analysis index is percentile-normalised across the candidate pool,
then weighted per profile from profiles.toml.
"""

import argparse
import bisect
import datetime
import json
import os
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SNAPSHOT_PATH = os.path.join(HERE, "snapshot.json")
PROFILES_PATH = os.path.join(HERE, "profiles.toml")
API_URL = "https://artificialanalysis.ai/api/v2/language/models/free"
API_KEY_ENV = "AA_API_KEY"
PAGE_SIZE = 200
STALE_DAYS = 30

INDEX_ABBREV = {
    "intelligence_index": "Intel",
    "finance_and_accounting_index": "Fin",
    "economics_index": "Econ",
    "strategy_and_ops_index": "Strat",
    "engineering_index": "Eng",
    "legal_index": "Legal",
    "healthcare_and_medical_index": "Med",
}


def die(msg, code=1):
    print("model-rank: " + msg, file=sys.stderr)
    raise SystemExit(code)


# ---------------------------------------------------------------- snapshot io


def fetch_snapshot(api_key):
    """Download every page of the free model list and flatten it."""
    models = []
    page = 1
    while True:
        url = "%s?page=%d&page_size=%d" % (API_URL, page, PAGE_SIZE)
        req = urllib.request.Request(url, headers={"x-api-key": api_key})
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                payload = json.load(resp)
        except urllib.error.HTTPError as exc:
            die("HTTP %s from %s (401 = bad key, 403 = tier does not cover endpoint)"
                % (exc.code, API_URL))
        except urllib.error.URLError as exc:
            die("network error: %s" % exc.reason)

        for row in payload.get("data", []):
            models.append(flatten(row))

        pagination = payload.get("pagination") or {}
        if not pagination.get("has_more") or page >= pagination.get("total_pages", 1):
            break
        page += 1

    ranked = [m for m in models if any(v is not None for v in m["indices"].values())]
    if not ranked:
        die("API returned no scored models")

    return {
        "fetched_at": datetime.datetime.now(datetime.timezone.utc)
        .replace(microsecond=0)
        .isoformat(),
        "source": API_URL,
        "index_version": payload.get("intelligence_index_version"),
        "model_count": len(models),
        "models": ranked,
    }


def flatten(row):
    evals = row.get("evaluations") or {}
    pricing = row.get("pricing") or {}
    creator = row.get("model_creator") or {}
    return {
        "slug": row.get("slug"),
        "name": row.get("name"),
        "creator": creator.get("name"),
        "released": row.get("release_date"),
        "price_in": pricing.get("price_1m_input_tokens"),
        "price_out": pricing.get("price_1m_output_tokens"),
        "indices": {
            key: evals.get("artificial_analysis_" + key) for key in INDEX_ABBREV
        },
    }


def load_snapshot(path):
    if not os.path.exists(path):
        die("no snapshot at %s; run with --refresh and %s set" % (path, API_KEY_ENV))
    with open(path) as handle:
        return json.load(handle)


def snapshot_age_days(snapshot):
    stamp = snapshot.get("fetched_at")
    if not stamp:
        return None
    fetched = datetime.datetime.fromisoformat(stamp)
    now = datetime.datetime.now(datetime.timezone.utc)
    return (now - fetched).days


# ------------------------------------------------------------------ scoring


def percentile_map(values):
    """Map each value in a pool to a 0-100 midrank percentile."""
    unique = sorted(set(values))
    pool = sorted(values)
    n = len(pool)
    if n < 2:
        return {value: 100.0 for value in unique}
    out = {}
    for value in unique:
        lo = bisect.bisect_left(pool, value)
        hi = bisect.bisect_right(pool, value)
        out[value] = 100.0 * ((lo + hi - 1) / 2.0) / (n - 1)
    return out


def build_percentiles(models):
    """Percentile table per index, computed over the whole candidate pool."""
    table = {}
    for key in INDEX_ABBREV:
        values = [m["indices"][key] for m in models if m["indices"].get(key) is not None]
        if values:
            table[key] = percentile_map(values)
    return table


def classify(model, config):
    """Return 'open', 'closed', or 'unclassified' for one model."""
    slug = (model.get("slug") or "").lower()
    for pattern in config.get("closed_overrides", []):
        if pattern.lower() in slug:
            return "closed"
    for pattern in config.get("open_weight_slugs", []):
        if pattern.lower() in slug:
            return "open"
    return "unclassified"


def is_open_weights(model, config):
    """Allowlist lookup on the slug. Default closed: labs mix open and closed."""
    return classify(model, config) == "open"


def collapse_variants(rows):
    """Keep the best-scoring effort variant of each base model."""
    best = {}
    for row in rows:
        model = row["model"]
        base = (model["name"] or "").split(" (")[0].strip().lower()
        key = ((model["creator"] or "").lower(), base)
        if key not in best or row["score"] > best[key]["score"]:
            best[key] = row
    return list(best.values())


def score(models, weights, percentiles, config, open_only=False):
    """Score every model; weights renormalise over the indices a model has."""
    rows = []
    total_weight = sum(weights.values())
    for model in models:
        if open_only and not is_open_weights(model, config):
            continue
        available = 0.0
        weighted = 0.0
        for key, weight in weights.items():
            raw = model["indices"].get(key)
            if raw is None or key not in percentiles:
                continue
            available += weight
            weighted += weight * percentiles[key][raw]
        if available <= 0:
            continue
        intelligence = model["indices"].get("intelligence_index")
        rows.append(
            {
                "model": model,
                "score": weighted / available,
                "coverage": available / total_weight if total_weight else 0.0,
                "intelligence_index": intelligence,
            }
        )

    rows.sort(key=lambda r: (-r["score"], -(r["intelligence_index"] or -1), r["model"]["name"]))
    for position, row in enumerate(rows, start=1):
        row["rank"] = position
    return rows


# ------------------------------------------------------------------ rendering


def fmt(value, width=5, digits=1):
    if value is None:
        return "-".rjust(width)
    return ("%.*f" % (digits, value)).rjust(width)


def render_text(rows, profile, snapshot, weights, top, config):
    age = snapshot_age_days(snapshot)
    stamp = (snapshot.get("fetched_at") or "unknown")[:10]
    header = "profile: %s   snapshot: %s (%s d old)   index v%s   ranked: %d" % (
        profile,
        stamp,
        "-" if age is None else age,
        snapshot.get("index_version", "?"),
        len(rows),
    )
    print(header)
    print("weights: " + ", ".join("%s %.2f" % (k, v) for k, v in weights.items()))
    print()

    columns = [key for key in INDEX_ABBREV if key in weights]
    head = "  #  %-36s %-13s %6s" % ("model", "creator", "score")
    for key in columns:
        head += " %5s" % INDEX_ABBREV[key]
    head += " %-4s %s" % ("open", "$in/$out")
    print(head)
    print("-" * len(head))

    for row in rows[:top]:
        model = row["model"]
        name = model["name"] or model["slug"]
        marker = "" if row["coverage"] >= 0.999 else "*"
        line = "%3d  %-36s %-13s %6s%s" % (
            row["rank"],
            name[:36],
            (model["creator"] or "?")[:13],
            fmt(row["score"]),
            marker,
        )
        for key in columns:
            raw = model["indices"].get(key)
            line += " %5s" % ("-" if raw is None else "%.0f" % raw)
        open_flag = "yes" if is_open_weights(model, config) else "no"
        price = "%s/%s" % (
            "-" if model["price_in"] is None else ("%g" % model["price_in"]),
            "-" if model["price_out"] is None else ("%g" % model["price_out"]),
        )
        line += " %-4s %s" % (open_flag, price)
        print(line)

    if any(row["coverage"] < 0.999 for row in rows[:top]):
        print("\n* score covers less than the full profile weight (missing index); "
              "weights renormalised over what the model has")
    print("indices shown are raw 0-100 scores; score column is the weighted percentile")


def select_audit_rows(rows, config):
    """Rows with no open/closed decision, minus creators that never ship weights."""
    ignored = {c.lower() for c in config.get("audit_ignore_creators", [])}
    return [
        row for row in rows
        if classify(row["model"], config) == "unclassified"
        and (row["model"]["creator"] or "").lower() not in ignored
    ]


def render_audit(rows, profile, snapshot):
    """List models whose openness nobody has decided yet."""
    snapshot_date = (snapshot.get("fetched_at") or "unknown")[:10]
    print("unclassified: %d base models   profile: %s   snapshot: %s"
          % (len(rows), profile, snapshot_date))
    print("Add a slug substring to open_weight_slugs (or closed_overrides) in "
          "profiles.toml to classify.")
    print("Labs listed in audit_ignore_creators are hidden here; the allowlist "
          "still overrides them.")
    print()
    head = "  #  %-36s %-13s %6s  %s" % ("model", "creator", "score", "slug")
    print(head)
    print("-" * (len(head) + 12))
    for row in rows:
        model = row["model"]
        print("%3d  %-36s %-13s %6s  %s" % (
            row["rank"],
            (model["name"] or "")[:36],
            (model["creator"] or "?")[:13],
            fmt(row["score"]),
            model["slug"],
        ))


def render_json(rows, profile, snapshot, weights, top, config):
    payload = {
        "profile": profile,
        "weights": weights,
        "snapshot_fetched_at": snapshot.get("fetched_at"),
        "index_version": snapshot.get("index_version"),
        "ranked": len(rows),
        "results": [
            {
                "rank": row["rank"],
                "model": row["model"]["name"],
                "slug": row["model"]["slug"],
                "creator": row["model"]["creator"],
                "score": round(row["score"], 2),
                "coverage": round(row["coverage"], 3),
                "open_weights": is_open_weights(row["model"], config),
                "price_per_mtok_input": row["model"]["price_in"],
                "price_per_mtok_output": row["model"]["price_out"],
                "indices": row["model"]["indices"],
            }
            for row in rows[:top]
        ],
    }
    print(json.dumps(payload, indent=2))


# ----------------------------------------------------------------------- main


def load_profiles(path):
    if sys.version_info < (3, 11):
        die("needs Python 3.11+ for tomllib (running %d.%d)"
            % sys.version_info[:2])
    import tomllib

    if not os.path.exists(path):
        die("no profiles file at %s" % path)
    try:
        with open(path, "rb") as handle:
            return tomllib.load(handle)
    except tomllib.TOMLDecodeError as exc:
        die("cannot parse %s: %s" % (path, exc))


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Rank LLMs for a task profile from published benchmark scores."
    )
    parser.add_argument("--profile", default="general",
                        help="profile name from profiles.toml (default: general)")
    parser.add_argument("--top", type=int, default=20, help="rows to print (default: 20)")
    parser.add_argument("--open-audit", action="store_true",
                        help="list models with no open/closed classification yet")
    parser.add_argument("--all-variants", action="store_true",
                        help="keep every effort variant instead of best-per-base-model")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument("--open-only", action="store_true",
                        help="restrict to open-weight models")
    parser.add_argument("--refresh", action="store_true",
                        help="re-download the snapshot before ranking")
    parser.add_argument("--api-key", default=None,
                        help="Artificial Analysis key (default: $%s)" % API_KEY_ENV)
    parser.add_argument("--snapshot", default=SNAPSHOT_PATH, help="snapshot file path")
    parser.add_argument("--profiles", default=PROFILES_PATH, help="profiles file path (TOML)")
    parser.add_argument("--list-profiles", action="store_true",
                        help="print available profiles and their weights")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    config = load_profiles(args.profiles)

    profiles = config.get("profiles") or {}
    if not profiles:
        die("no profiles defined in %s" % args.profiles)

    if args.list_profiles:
        for name, spec in profiles.items():
            print("%s" % name)
            if spec.get("description"):
                print("    " + " ".join(spec["description"].split()))
            for key, weight in (spec.get("weights") or {}).items():
                print("    %-30s %.2f" % (key, weight))
            print()
        return 0

    if args.profile not in profiles:
        die("unknown profile %r; choose from: %s"
            % (args.profile, ", ".join(sorted(profiles))))

    weights = profiles[args.profile].get("weights") or {}
    unknown = [key for key in weights if key not in INDEX_ABBREV]
    if unknown:
        die("profile %r references unknown index: %s" % (args.profile, ", ".join(unknown)))

    if args.refresh:
        api_key = args.api_key or os.environ.get(API_KEY_ENV)
        if not api_key:
            die("--refresh needs an API key: pass --api-key or set %s" % API_KEY_ENV)
        snapshot = fetch_snapshot(api_key)
        with open(args.snapshot, "w") as handle:
            json.dump(snapshot, handle, indent=1)
            handle.write("\n")
        print("wrote %s (%d scored models)" % (args.snapshot, len(snapshot["models"])),
              file=sys.stderr)
    else:
        snapshot = load_snapshot(args.snapshot)
        age = snapshot_age_days(snapshot)
        if age is not None and age > STALE_DAYS:
            print("warning: snapshot is %d days old; consider --refresh" % age,
                  file=sys.stderr)

    models = snapshot["models"]
    percentiles = build_percentiles(models)
    rows = score(models, weights, percentiles, config, open_only=args.open_only)
    if not rows:
        die("no models matched; check the profile weights")
    if not args.all_variants:
        rows = collapse_variants(rows)
        rows.sort(
            key=lambda r: (-r["score"], -(r["intelligence_index"] or -1), r["model"]["name"])
        )
        for position, row in enumerate(rows, start=1):
            row["rank"] = position

    if args.open_audit:
        unclassified = select_audit_rows(rows, config)
        if not args.all_variants:
            unclassified = collapse_variants(unclassified)
        unclassified.sort(
            key=lambda r: (-r["score"], -(r["intelligence_index"] or -1), r["model"]["name"])
        )
        for position, row in enumerate(unclassified, start=1):
            row["rank"] = position
        render_audit(unclassified[:args.top], args.profile, snapshot)
        return 0

    if args.json:
        render_json(rows, args.profile, snapshot, weights, args.top, config)
    else:
        render_text(rows, args.profile, snapshot, weights, args.top, config)
    return 0


if __name__ == "__main__":
    sys.exit(main())
