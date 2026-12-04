"""Tests for TuftGauge: the yarn math, the report, the JSON and the CLI contract.

The pure functions are exercised directly, and every promise the README makes
about streams and exit codes is exercised through a real subprocess run.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tuftgauge.py"
sys.path.insert(0, str(ROOT))

import tuftgauge as tg  # noqa: E402  (import after the sys.path insert)


def run(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        cwd=str(cwd) if cwd is not None else None,
    )


def make_request(**overrides: object) -> tg.EstimateRequest:
    fields: dict[str, object] = {
        "width_in": 24.0,
        "height_in": 36.0,
        "pile_height_in": 0.75,
        "gauge": 4.0,
        "units": tg.IMPERIAL,
        "colors": (tg.ColorShare("Main", 100.0),),
        "preset": tg.PRESET_BY_NAME["medium"],
        "preset_forced": False,
        "waste_override": None,
    }
    fields.update(overrides)
    return tg.EstimateRequest(**fields)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# the math
# ---------------------------------------------------------------------------


def test_worked_example_numbers() -> None:
    est = tg.worked_example()
    assert est.tuft_count == 13_824
    assert est.per_tuft_length_in == 1.75
    assert est.preset.name == "Medium"
    assert est.waste_percent == 12.0
    assert est.canonical.base == 672.0
    assert est.canonical.waste == 80.6
    assert est.canonical.total == 752.6


def test_tuft_count_is_area_times_gauge_squared() -> None:
    est = tg.estimate(make_request(width_in=10.0, height_in=10.0, gauge=5.0))
    assert est.area_in2 == 100.0
    assert est.tufts_per_in2 == 25.0
    assert est.tuft_count == 2500


def test_per_tuft_length_is_twice_the_pile_plus_backing() -> None:
    est = tg.estimate(make_request(pile_height_in=1.25))
    assert est.per_tuft_length_in == pytest.approx(2 * 1.25 + tg.BACKING_ALLOWANCE_IN)
    assert tg.BACKING_ALLOWANCE_IN == 0.25


@pytest.mark.parametrize(
    ("max_dimension_in", "expected"),
    [
        (8.0, "Small"),
        (24.0, "Small"),
        (24.5, "Medium"),
        (40.0, "Medium"),
        (40.5, "Large"),
        (60.0, "Large"),
        (60.5, "XL"),
        (120.0, "XL"),
    ],
)
def test_auto_preset_bands(max_dimension_in: float, expected: str) -> None:
    assert tg.auto_preset(max_dimension_in).name == expected


def test_auto_preset_uses_the_larger_frame_dimension() -> None:
    assert tg.auto_preset(max(24.0, 36.0)).name == "Medium"
    assert tg.auto_preset(max(36.0, 24.0)).name == "Medium"
    assert tg.auto_preset(max(20.0, 22.0)).name == "Small"


def test_waste_override_is_twenty_percent_above_base() -> None:
    est = tg.estimate(make_request(waste_override=20.0))
    assert est.waste_source == "override"
    assert est.waste_percent == 20.0
    assert est.canonical.total == pytest.approx(est.canonical.base * 1.2, abs=0.05)


def test_forced_preset_on_a_large_frame_applies_its_own_percentage() -> None:
    est = tg.estimate(
        make_request(
            width_in=60.0,
            height_in=60.0,
            pile_height_in=1.0,
            preset=tg.PRESET_BY_NAME["small"],
            preset_forced=True,
        )
    )
    assert est.preset.name == "Small"
    assert est.waste_percent == 15.0
    assert est.waste_source == "preset"
    assert est.canonical.total == pytest.approx(est.canonical.base * 1.15, abs=0.05)


def test_preset_source_is_auto_without_overrides() -> None:
    est = tg.estimate(make_request())
    assert est.waste_source == "auto"
    assert est.preset.name == "Medium"


# ---------------------------------------------------------------------------
# colors
# ---------------------------------------------------------------------------


def test_color_shares_add_up_to_the_printed_total() -> None:
    colors = (tg.ColorShare("wool", 60.0), tg.ColorShare("cream", 40.0))
    est = tg.estimate(make_request(colors=colors))
    assert len(est.shares) == 2
    assert sum(est.canonical.colors) == pytest.approx(est.canonical.total, abs=0.001)
    assert sum(est.display.colors) == pytest.approx(est.display.total, abs=0.001)
    assert est.canonical.colors[0] > est.canonical.colors[1]


def test_awkward_three_way_split_still_re_adds() -> None:
    colors = (
        tg.ColorShare("wool", 33.4),
        tg.ColorShare("oatmeal", 33.3),
        tg.ColorShare("rust", 33.3),
    )
    est = tg.estimate(make_request(colors=colors))
    assert sum(est.canonical.colors) == pytest.approx(est.canonical.total, abs=0.001)
    assert len(est.shares) == 3


def test_shares_below_a_hundred_are_normalized_with_the_original_total() -> None:
    shares, entered = tg.normalize_shares(
        (tg.ColorShare("wool", 50.0), tg.ColorShare("cream", 30.0))
    )
    assert entered == 80.0
    assert [round(share.percent, 6) for share in shares] == [62.5, 37.5]


def test_shares_at_a_hundred_are_not_touched() -> None:
    shares, entered = tg.normalize_shares((tg.ColorShare("wool", 100.0),))
    assert entered is None
    assert shares[0].percent == 100.0


def test_default_color_is_a_single_main_share() -> None:
    parser = tg.build_parser()
    inputs = tg.parse_inputs(parser.parse_args(["-w", "24", "-H", "36", "-p", "0.75", "-g", "4"]))
    assert [color.name for color in inputs.colors] == ["Main"]
    assert inputs.colors[0].percent == 100.0


# ---------------------------------------------------------------------------
# units
# ---------------------------------------------------------------------------


def test_metric_gauge_is_converted_to_tufts_per_inch() -> None:
    est = tg.estimate(
        make_request(
            units=tg.METRIC,
            gauge=1.6,
            width_in=60.0 / tg.CM_PER_INCH,
            height_in=90.0 / tg.CM_PER_INCH,
            pile_height_in=2.0 / tg.CM_PER_INCH,
        )
    )
    assert est.gauge_per_in == pytest.approx(4.064)
    assert est.display.unit == "m"
    assert est.display.total == pytest.approx(est.canonical.total * tg.METERS_PER_YARD, abs=0.05)


def test_rounded_totals_land_on_tenths() -> None:
    est = tg.estimate(make_request(waste_override=13.7))
    assert est.canonical.total * 10 == pytest.approx(round(est.canonical.total * 10))
    assert est.canonical.base + est.canonical.waste == pytest.approx(
        est.canonical.total, abs=0.001
    )


def test_estimate_is_deterministic() -> None:
    first = tg.render_report(tg.estimate(make_request(waste_override=9.5)))
    second = tg.render_report(tg.estimate(make_request(waste_override=9.5)))
    assert first == second


# ---------------------------------------------------------------------------
# report
# ---------------------------------------------------------------------------


def test_report_shows_every_labelled_line() -> None:
    report = run("--width", "24", "--height", "36", "--pile-height", "0.75", "--gauge", "4").stdout
    for label in (
        "Size",
        "Pile height",
        "Gauge",
        "Tufts",
        "Base yarn",
        "Waste preset",
        "Waste allowance",
        "Total yarn",
        "Main",
        "FORMULA USED",
    ):
        assert label in report
    assert "13,824" in report
    assert "672.0 yd" in report
    assert "80.6 yd" in report
    assert "752.6 yd" in report


def test_report_labels_imperial_units() -> None:
    report = run("-w", "24", "-H", "36", "-p", "0.75", "-g", "4").stdout
    assert "in" in report
    assert " yd" in report
    assert " cm" not in report
    assert "752.6 yd" in report


def test_report_names_the_preset_and_splits_waste_from_base() -> None:
    result = run("-w", "24", "-H", "36", "-p", "0.75", "-g", "4")
    assert result.returncode == 0
    assert "Medium" in result.stdout
    assert "12.0%" in result.stdout
    base_line = next(line for line in result.stdout.splitlines() if "Base yarn" in line)
    waste_line = next(line for line in result.stdout.splitlines() if "Waste allowance" in line)
    assert "672.0 yd" in base_line
    assert "80.6 yd" in waste_line


def test_report_shows_a_waste_override() -> None:
    result = run("-w", "24", "-H", "36", "-p", "0.75", "-g", "4", "--waste", "20")
    assert result.returncode == 0
    assert "20.0%" in result.stdout
    assert "806.4 yd" in result.stdout
    assert "replaced by --waste" in result.stdout


def test_report_shows_a_forced_preset_on_a_large_frame() -> None:
    result = run("-w", "60", "-H", "60", "-p", "1", "-g", "4", "--preset", "small")
    assert result.returncode == 0
    assert "Small" in result.stdout
    assert "forced by --preset" in result.stdout
    assert "15.0%" in result.stdout


def test_report_lists_each_color_with_a_share_of_the_total() -> None:
    result = run("-w", "24", "-H", "36", "-p", "0.75", "-g", "4", "-c", "wool=60", "-c", "cream=40")
    assert result.returncode == 0
    assert "wool" in result.stdout
    assert "cream" in result.stdout
    assert "60.0%" in result.stdout
    assert "40.0%" in result.stdout


def test_report_warns_when_shares_are_normalized() -> None:
    result = run("-w", "24", "-H", "36", "-p", "0.75", "-g", "4", "-c", "wool=50", "-c", "cream=30")
    assert result.returncode == 0
    assert "normalized to 100.0%" in result.stderr
    assert "wool" in result.stdout
    assert "62.5%" in result.stdout
    assert "752.6 yd" in result.stdout


def test_metric_report_uses_cm_and_m_only() -> None:
    result = run(
        "--units", "metric", "--width", "60", "--height", "90",
        "--pile-height", "2", "--gauge", "1.6",
    )
    assert result.returncode == 0
    assert "60.0 cm x 90.0 cm" in result.stdout
    assert "2.0 cm" in result.stdout
    assert "1.6 tufts per cm" in result.stdout
    assert " yd" not in result.stdout
    assert " m" in result.stdout


def test_metric_suffixed_and_unsuffixed_runs_match() -> None:
    unsuffixed = run("--units", "metric", "-w", "60", "-H", "90", "-p", "2", "-g", "1.6")
    suffixed = run("--units", "metric", "-w", "60cm", "-H", "90cm", "-p", "2cm", "-g", "1.6")
    assert unsuffixed.returncode == 0
    assert unsuffixed.stdout == suffixed.stdout


def test_explicit_inch_suffixes_match_the_unsuffixed_run() -> None:
    plain = run("-w", "24", "-H", "36", "-p", "0.75", "-g", "4")
    suffixed = run("-w", "24in", "-H", "36in", "-p", "0.75in", "-g", "4")
    assert plain.stdout == suffixed.stdout
    assert suffixed.stderr == ""


# ---------------------------------------------------------------------------
# JSON
# ---------------------------------------------------------------------------


def test_json_is_exactly_one_object_with_the_documented_keys() -> None:
    result = run("-w", "24", "-H", "36", "-p", "0.75", "-g", "4", "--json")
    assert result.returncode == 0
    payload = json.loads(result.stdout)  # the whole stdout must parse
    assert isinstance(payload, dict)
    assert payload["inputs"]["frame_width_in"] == 24.0
    assert payload["inputs"]["pile_height_in"] == 0.75
    assert payload["inputs"]["gauge"] == 4.0
    assert payload["waste"]["percent"] == 12.0
    assert payload["total_yards"] == 752.6
    assert len(payload["colors"]) == 1
    assert payload["colors"][0]["name"] == "Main"
    assert payload["colors"][0]["yards"] == 752.6
    assert "Total yarn" not in result.stdout


def test_json_carries_canonical_and_display_values_in_metric() -> None:
    result = run(
        "--json", "--units", "metric", "-w", "60", "-H", "90", "-p", "2", "-g", "1.6"
    )
    payload = json.loads(result.stdout)
    assert payload["units"] == "metric"
    assert payload["inputs"]["frame_width_display"] == 60.0
    assert payload["inputs"]["frame_width_in"] == pytest.approx(23.622, abs=0.001)
    assert payload["inputs"]["gauge_unit"] == "tuft/cm"
    assert payload["display"]["yarn_unit"] == "m"
    assert payload["total_yards"] == pytest.approx(payload["total_meters"] / 0.9144, abs=0.2)
    assert payload["colors"][0]["meters"] == payload["display"]["total"]


def test_json_prints_nothing_on_stdout_when_an_input_is_invalid() -> None:
    result = run("--json", "-w", "abc", "-H", "36", "-p", "0.75", "-g", "4")
    assert result.returncode == 2
    assert result.stdout == ""
    assert "--width" in result.stderr


def test_json_color_rows_sum_to_the_total() -> None:
    result = run(
        "--json", "-w", "24", "-H", "36", "-p", "0.75", "-g", "4", "-c", "a=55", "-c", "b=45"
    )
    payload = json.loads(result.stdout)
    assert sum(color["yards"] for color in payload["colors"]) == pytest.approx(
        payload["total_yards"], abs=0.001
    )


# ---------------------------------------------------------------------------
# help, version, presets
# ---------------------------------------------------------------------------


def test_help_lists_every_flag_with_its_default() -> None:
    result = run("--help")
    assert result.returncode == 0
    for flag in (
        "--width",
        "--height",
        "--pile-height",
        "--gauge",
        "--units",
        "--color",
        "--preset",
        "--waste",
        "--json",
        "--list-presets",
        "--version",
    ):
        assert flag in result.stdout
    assert result.stdout.count("(default:") >= 6


def test_help_carries_the_worked_example_and_the_assumptions() -> None:
    result = run("--help")
    assert "worked example" in result.stdout
    assert "24.0 in x 36.0 in frame" in result.stdout
    assert "752.6 yd" in result.stdout
    assert "assumptions" in result.stdout
    assert "2 x pile height + 0.25 in" in result.stdout
    assert "backing allowance" in result.stdout


def test_version_flag() -> None:
    result = run("--version")
    assert result.returncode == 0
    assert result.stdout.strip() == f"tuftgauge {tg.VERSION}"


def test_list_presets_prints_the_four_bands() -> None:
    result = run("--list-presets")
    assert result.returncode == 0
    for name, percent in (("Small", "15.0%"), ("Medium", "12.0%"), ("Large", "10.0%"), ("XL", "8.0%")):
        assert name in result.stdout
        assert percent in result.stdout
    assert "24.0 in" in result.stdout
    assert "40.0 in" in result.stdout
    assert "60.0 in" in result.stdout
    assert result.stderr == ""


# ---------------------------------------------------------------------------
# validation matrix and exit codes
# ---------------------------------------------------------------------------


def test_no_arguments_exits_two_with_a_hint() -> None:
    result = run()
    assert result.returncode == 2
    assert result.stdout == ""
    assert "missing required options" in result.stderr
    assert "--help" in result.stderr
    assert "--width" in result.stderr


@pytest.mark.parametrize(
    ("args", "flag"),
    [
        (("-w", "abc", "-H", "36", "-p", "0.75", "-g", "4"), "--width"),
        (("-w", "0", "-H", "36", "-p", "0.75", "-g", "4"), "--width"),
        (("-w", "24", "-H", "-6", "-p", "0.75", "-g", "4"), "--height"),
        (("-w", "24", "-H", "36", "-p", "-0.75", "-g", "4"), "--pile-height"),
        (("-w", "24", "-H", "36", "-p", "0", "-g", "4"), "--pile-height"),
        (("-w", "24", "-H", "36", "-p", "0.75", "-g", "0"), "--gauge"),
        (("-w", "24", "-H", "36", "-p", "0.75", "-g", "nope"), "--gauge"),
        (("-w", "24", "-H", "36", "-p", "0.75", "-g", "4", "--preset", "bogus"), "--preset"),
        (("-w", "24", "-H", "36", "-p", "0.75", "-g", "4", "-c", "red=-5"), "--color"),
        (("-w", "24", "-H", "36", "-p", "0.75", "-g", "4", "-c", "red"), "--color"),
        (("-w", "24", "-H", "36", "-p", "0.75", "-g", "4", "--waste", "150"), "--waste"),
        (("-w", "24", "-H", "36", "-p", "0.75", "-g", "-1"), "--gauge"),
    ],
)
def test_invalid_input_exits_two_naming_the_flag(args: tuple[str, ...], flag: str) -> None:
    result = run(*args)
    assert result.returncode == 2
    assert result.stdout == ""
    assert flag in result.stderr


def test_unknown_preset_lists_the_valid_names() -> None:
    result = run("-w", "24", "-H", "36", "-p", "0.75", "-g", "4", "--preset", "bogus")
    assert result.returncode == 2
    for name in ("small", "medium", "large", "xl"):
        assert name in result.stderr


def test_valid_estimate_writes_nothing_to_stderr() -> None:
    result = run(
        "-w", "24", "-H", "36", "-p", "0.75", "-g", "4",
        "-c", "wool=60", "-c", "cream=40",
    )
    assert result.returncode == 0
    assert result.stderr == ""


def test_empty_color_percentages_are_rejected() -> None:
    result = run("-w", "24", "-H", "36", "-p", "0.75", "-g", "4", "-c", "wool=0")
    assert result.returncode == 2
    assert "--color" in result.stderr


def test_a_repeated_color_name_is_rejected() -> None:
    result = run("-w", "24", "-H", "36", "-p", "0.75", "-g", "4", "-c", "wool=50", "-c", "wool=50")
    assert result.returncode == 2
    assert "wool" in result.stderr


# ---------------------------------------------------------------------------
# CLI hygiene: streams, determinism, statelessness
# ---------------------------------------------------------------------------


def test_report_goes_to_stdout_only() -> None:
    result = run("-w", "24", "-H", "36", "-p", "0.75", "-g", "4")
    assert result.stderr == ""
    assert result.stdout.startswith("+---")
    assert result.stdout.endswith("+\n")


def test_identical_flags_produce_byte_identical_output() -> None:
    first = run("-w", "40", "-H", "60", "-p", "0.9", "-g", "4.5", "-c", "a=70", "-c", "b=30")
    second = run("-w", "40", "-H", "60", "-p", "0.9", "-g", "4.5", "-c", "a=70", "-c", "b=30")
    assert first.stdout == second.stdout


def test_short_and_long_flags_are_equivalent() -> None:
    short = run("-w", "24", "-H", "36", "-p", "0.75", "-g", "4")
    long = run(
        "--width", "24", "--height", "36", "--pile-height", "0.75", "--gauge", "4"
    )
    assert short.stdout == long.stdout


def test_the_tool_writes_no_files(tmp_path: Path) -> None:
    result = run("-w", "24", "-H", "36", "-p", "0.75", "-g", "4", "--json", cwd=tmp_path)
    assert result.returncode == 0
    assert list(tmp_path.iterdir()) == []


def test_readme_quickstart_matches_the_help_worked_example() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "752.6" in readme
    assert "752.6 yd" in run("--help").stdout
