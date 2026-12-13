import os
import sys

import pytest

SCRIPT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, SCRIPT_DIR)

import rank  # noqa: E402


def make_model(name, creator, slug, **indices):
    full = {key: None for key in rank.INDEX_ABBREV}
    full.update(indices)
    return {
        "slug": slug,
        "name": name,
        "creator": creator,
        "released": "2026-01-01",
        "price_in": 1.0,
        "price_out": 2.0,
        "indices": full,
    }


CONFIG = {
    "open_weight_slugs": ["kimi-k3"],
    "closed_overrides": [],
}

WEIGHTS = {
    "intelligence_index": 0.5,
    "finance_and_accounting_index": 0.5,
}


def test_percentile_map_uses_midrank_for_ties():
    assert rank.percentile_map([10, 20, 20, 30]) == {10: 0.0, 20: 50.0, 30: 100.0}


def test_percentile_map_single_value():
    assert rank.percentile_map([7]) == {7: 100.0}


def test_missing_index_renormalises_and_lowers_coverage():
    models = [
        make_model("Full", "Anthropic", "full",
                   intelligence_index=60, finance_and_accounting_index=60),
        make_model("Half", "Anthropic", "half", intelligence_index=60),
    ]
    percentiles = rank.build_percentiles(models)
    # Two tied intelligence scores land at midrank 50; the lone finance score at 100.
    assert percentiles["intelligence_index"][60] == pytest.approx(50.0)
    assert percentiles["finance_and_accounting_index"][60] == pytest.approx(100.0)

    rows = rank.score(models, WEIGHTS, percentiles, CONFIG)
    by_name = {row["model"]["name"]: row for row in rows}

    assert by_name["Full"]["coverage"] == pytest.approx(1.0)
    assert by_name["Full"]["score"] == pytest.approx(75.0)

    # Half drops the finance weight and keeps its intelligence percentile.
    assert by_name["Half"]["coverage"] == pytest.approx(0.5)
    assert by_name["Half"]["score"] == pytest.approx(50.0)


def test_model_with_no_scored_index_is_dropped():
    models = [make_model("Blank", "Anthropic", "blank")]
    percentiles = rank.build_percentiles(models)
    assert rank.score(models, WEIGHTS, percentiles, CONFIG) == []


def test_ranking_order_and_name_tiebreak():
    models = [
        make_model("B-model", "Anthropic", "b",
                   intelligence_index=70, finance_and_accounting_index=70),
        make_model("A-model", "Anthropic", "a",
                   intelligence_index=70, finance_and_accounting_index=70),
        make_model("Worst", "Anthropic", "w",
                   intelligence_index=10, finance_and_accounting_index=10),
    ]
    percentiles = rank.build_percentiles(models)
    rows = rank.score(models, WEIGHTS, percentiles, CONFIG)
    assert [row["model"]["name"] for row in rows] == ["A-model", "B-model", "Worst"]
    assert [row["rank"] for row in rows] == [1, 2, 3]


def test_collapse_variants_keeps_best_effort_level():
    models = [
        make_model("Thing (High)", "Anthropic", "thing-high",
                   intelligence_index=50, finance_and_accounting_index=50),
        make_model("Thing (Max)", "Anthropic", "thing-max",
                   intelligence_index=70, finance_and_accounting_index=70),
        make_model("Other (Max)", "Anthropic", "other-max",
                   intelligence_index=60, finance_and_accounting_index=60),
    ]
    percentiles = rank.build_percentiles(models)
    rows = rank.score(models, WEIGHTS, percentiles, CONFIG)
    collapsed = rank.collapse_variants(rows)
    assert sorted(row["model"]["name"] for row in collapsed) == ["Other (Max)", "Thing (Max)"]


def test_open_weights_is_slug_allowlist_only():
    config = dict(CONFIG, closed_overrides=["kimi-closed"])
    assert rank.is_open_weights(make_model("x", "Kimi", "kimi-k3-1-pro"), config)
    assert not rank.is_open_weights(make_model("x", "Kimi", "kimi-closed-1"), config)
    # Creator is irrelevant: Meta ships both open and closed Muse models.
    assert not rank.is_open_weights(make_model("x", "Meta", "muse-wonder"), config)
    assert not rank.is_open_weights(make_model("x", "OpenAI", "gpt-9"), config)
    assert not rank.is_open_weights(make_model("x", "Nobody", "unlisted"), config)


def test_classify_is_three_state():
    config = dict(CONFIG, closed_overrides=["muse-wonder"])
    assert rank.classify(make_model("x", "Kimi", "kimi-k3-1-pro"), config) == "open"
    assert rank.classify(make_model("x", "Meta", "muse-wonder-full"), config) == "closed"
    assert rank.classify(make_model("x", "Nobody", "mystery-1"), config) == "unclassified"


def test_audit_hides_ignored_creators_and_classified_models():
    models = [
        make_model("Known open", "Kimi", "kimi-k3-pro",
                   intelligence_index=80, finance_and_accounting_index=80),
        make_model("Known closed", "Meta", "muse-wonder",
                   intelligence_index=70, finance_and_accounting_index=70),
        make_model("Frontier", "OpenAI", "gpt-9",
                   intelligence_index=60, finance_and_accounting_index=60),
        make_model("Candidate", "StepFun", "step-5",
                   intelligence_index=50, finance_and_accounting_index=50),
    ]
    config = dict(CONFIG, closed_overrides=["muse-wonder"],
                  audit_ignore_creators=["OpenAI"])
    percentiles = rank.build_percentiles(models)
    rows = rank.score(models, WEIGHTS, percentiles, config)
    audited = rank.select_audit_rows(rows, config)
    assert [row["model"]["name"] for row in audited] == ["Candidate"]


def test_audit_ignore_does_not_override_allowlist():
    models = [make_model("Open GPT", "OpenAI", "gpt-oss-120b",
                         intelligence_index=40, finance_and_accounting_index=40)]
    config = dict(CONFIG, open_weight_slugs=["gpt-oss"], audit_ignore_creators=["OpenAI"])
    percentiles = rank.build_percentiles(models)
    rows = rank.score(models, WEIGHTS, percentiles, config)
    assert rank.is_open_weights(rows[0]["model"], config)
    assert rank.select_audit_rows(rows, config) == []


def test_open_only_filter_excludes_closed_models():
    models = [
        make_model("Open", "Kimi", "kimi-k3-open",
                   intelligence_index=40, finance_and_accounting_index=40),
        make_model("Closed", "OpenAI", "closed",
                   intelligence_index=90, finance_and_accounting_index=90),
    ]
    percentiles = rank.build_percentiles(models)
    rows = rank.score(models, WEIGHTS, percentiles, CONFIG, open_only=True)
    assert [row["model"]["name"] for row in rows] == ["Open"]


def test_unknown_profile_exits(tmp_path):
    profiles = tmp_path / "profiles.toml"
    profiles.write_text(
        "[profiles.general.weights]\nintelligence_index = 1.0\n"
    )
    with pytest.raises(SystemExit):
        rank.main(["--profiles", str(profiles), "--profile", "nope"])


def test_profile_referencing_unknown_index_exits(tmp_path):
    profiles = tmp_path / "profiles.toml"
    profiles.write_text(
        "[profiles.bad.weights]\nmade_up_index = 1.0\n"
    )
    with pytest.raises(SystemExit):
        rank.main(["--profiles", str(profiles), "--profile", "bad"])


def test_malformed_profiles_file_exits(tmp_path):
    profiles = tmp_path / "profiles.toml"
    profiles.write_text("[profiles.bad\nthis is not toml")
    with pytest.raises(SystemExit):
        rank.main(["--profiles", str(profiles)])


def test_missing_profiles_file_exits(tmp_path):
    with pytest.raises(SystemExit):
        rank.main(["--profiles", str(tmp_path / "absent.toml")])


def test_shipped_profiles_only_use_known_indices():
    config = rank.load_profiles(rank.PROFILES_PATH)
    for name, spec in config["profiles"].items():
        for key in spec["weights"]:
            assert key in rank.INDEX_ABBREV, "%s uses unknown index %s" % (name, key)


def test_shipped_snapshot_is_loadable():
    snapshot = rank.load_snapshot(rank.SNAPSHOT_PATH)
    assert snapshot["models"]
    assert {"fetched_at", "index_version", "models"} <= set(snapshot)
    for model in snapshot["models"][:5]:
        assert set(model["indices"]) == set(rank.INDEX_ABBREV)
