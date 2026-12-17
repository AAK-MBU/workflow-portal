"""YAML validation of overview options (T1.1 + processes/dimension_filters)."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from app.options import OptionsError, load_options

BASE = """
processes: [{name: Godkendelsesflow}]
metadata_columns:
  - label: Elev
    data: meta.cpr
"""


def test_seed_overviews_are_valid():
    spec = yaml.safe_load((Path(__file__).parent.parent / "seed" / "seed.yaml").read_text())
    for group in spec["groups"]:
        for ov in group["overviews"]:
            load_options(ov["options"])


def test_minimal_is_valid():
    opts = load_options(BASE)
    assert opts.data.page_size == 10 and opts.search is None and opts.filter is None


@pytest.mark.parametrize(
    "extra,needle",
    [
        ("data: {page_size: '7'}", "page_size"),
        ("data: {default_query: [a]}", "default_query"),
        ("data: {default_query: {process_id: 3}}", "unknown query key"),
        ("data: {default_sort: {order_by: x, sort_direction: up}}", "sort_direction"),
        ("search: {minimum_search_query_length: 3}", "search.title"),
        ("quick_filters: [{label: X, tone: red, query: {}}]", "tone"),
        ("quick_filters: [{label: X, query: {run_status: failed}, extra: 1}]", "extra"),
        ("presets: [{role: admin}]", "role"),
        ("sort: {step_fields: [duration]}", "step_fields"),
        ("filter: {sections: [{type: colour}]}", "sections"),
        ("filter: {failed_at: 'yes'}", "failed_at"),
        ("dimension_filters: [{type: meta, label: Enhed}]", "meta.<field>"),
        ("dimension_filters: [{type: process, label: W}, {type: process, label: V}]", "at most one"),
        ("unknown_key: 1", "unknown_key"),
        ("quick_filters: [{label: X, query: {overdue: 'yes'}}]", "true or false"),
        ("quick_filters: [{label: X, query: {my_tasks: 1}}]", "true or false"),
    ],
)
def test_invalid(extra, needle):
    with pytest.raises(OptionsError) as exc:
        load_options(BASE + extra)
    assert needle in str(exc.value)


def test_column_unknown_key_and_strict_bool():
    with pytest.raises(OptionsError):
        load_options("processes: [1]\nmetadata_columns: [{label: A, data: meta.a, is_copyable: 'true'}]")
    with pytest.raises(OptionsError):
        load_options("processes: [1]\nmetadata_columns: [{label: A, data: meta.a, colour: red}]")


def test_processes_required_and_refs():
    with pytest.raises(OptionsError):
        load_options("metadata_columns: []")
    with pytest.raises(OptionsError):
        load_options("processes: [{label: x}]\nmetadata_columns: []")
    opts = load_options("processes: [21, {id: 22, label: Sprog}]\nmetadata_columns: []")
    assert [(p.id, p.label) for p in opts.process_refs] == [(21, None), (22, "Sprog")]


def test_not_yaml_map():
    with pytest.raises(OptionsError):
        load_options("- a\n- b")
    with pytest.raises(OptionsError):
        load_options("a: [")


def test_deadline_and_my_tasks_quick_filters():
    opts = load_options(
        BASE
        + "\nquick_filters:\n"
        + "  - {label: I gang, tone: ongoing, query: {run_status: running, overdue: false}}\n"
        + "  - {label: Mine opgaver, tone: mine, query: {my_tasks: true}}\n"
    )
    assert [q.query for q in opts.quick_filters] == [
        {"run_status": "running", "overdue": False},
        {"my_tasks": True},
    ]


def test_app_seed_is_valid():
    import yaml
    from pathlib import Path

    seed = yaml.safe_load((Path(__file__).resolve().parents[1] / "seed" / "seed.yaml").read_text("utf-8"))
    overviews = [o for g in seed["groups"] for o in g["overviews"]]
    assert overviews and all(load_options(o["options"]).quick_filters for o in overviews)
