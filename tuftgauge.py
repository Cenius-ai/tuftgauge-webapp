#!/usr/bin/env python3
"""TuftGauge - rug tufting wool yarn estimator.

One file, standard library only, stateless: every run recomputes from its
flags, writes no files, reads no config and touches no network.

Model (every constant is printed in ``--help`` and in the report's formula
block, so the number can be checked by hand):

    tuft count    = frame area x gauge^2
    yarn per tuft = 2 x pile height + 0.25 in backing allowance
    base yarn     = tufts x yarn per tuft
    total yarn    = base yarn x (1 + waste percent)

Waste percent comes from a fixed four-band frame-size preset table, selected
from the larger frame dimension, and can be forced with ``--preset`` or
replaced with ``--waste``.

Committed design direction for this build ("calm-precise" terminal surface):
    surface    terminal, dark, no chrome
    type       system monospace, one compact ramp, plain ASCII, no ANSI
    signature  aligned columns inside ASCII box-drawing rules
    accent     #b65d47 (oklch(0.58 0.12 35)), the single primary tone, spent
               only on the headline total when a colour-capable surface renders
               the text; plain stdout never carries colour, so no value is ever
               encoded by colour alone - every figure keeps its label and unit
    tokens     COLUMN_GAP, MIN_CONTENT_WIDTH, YARN_DECIMALS below drive layout
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from dataclasses import dataclass
from typing import Sequence

VERSION = "1.0.0"
PROG = "tuftgauge"
TOOL = "TuftGauge"

IMPERIAL = "imperial"
METRIC = "metric"
DIMENSION_UNIT = {IMPERIAL: "in", METRIC: "cm"}
YARN_UNIT = {IMPERIAL: "yd", METRIC: "m"}

CM_PER_INCH = 2.54
CM_PER_YARD = 36.0 * 2.54
INCHES_PER_YARD = 36.0
METERS_PER_YARD = 0.9144
BACKING_ALLOWANCE_IN = 0.25

YARN_DECIMALS = 1
COLUMN_GAP = 2
MIN_CONTENT_WIDTH = 66
SHARE_TOLERANCE = 1e-9

HINT = f"hint: run '{PROG} --help' for every flag and a worked example"


class UsageError(Exception):
    """A user-facing input problem: printed to stderr, exit code 2."""


@dataclass(frozen=True)
class WastePreset:
    name: str
    max_dimension_in: float
    percent: float


PRESETS: tuple[WastePreset, ...] = (
    WastePreset("Small", 24.0, 15.0),
    WastePreset("Medium", 40.0, 12.0),
    WastePreset("Large", 60.0, 10.0),
    WastePreset("XL", math.inf, 8.0),
)
PRESET_BY_NAME = {preset.name.lower(): preset for preset in PRESETS}


@dataclass(frozen=True)
class Dimension:
    """A length as typed, with its explicit unit if the user named one."""

    value: float
    unit: str | None

    def inches(self, display_units: str) -> float:
        unit = self.unit or DIMENSION_UNIT[display_units]
        return self.value / CM_PER_INCH if unit == "cm" else self.value


@dataclass(frozen=True)
class ColorShare:
    name: str
    percent: float


@dataclass(frozen=True)
class EstimateRequest:
    width_in: float
    height_in: float
    pile_height_in: float
    gauge: float
    units: str
    colors: tuple[ColorShare, ...]
    preset: WastePreset
    preset_forced: bool
    waste_override: float | None
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class YarnTotals:
    """Yarn figures rounded to 0.1 of ``unit`` and split so they re-add up."""

    unit: str
    base: float
    waste: float
    total: float
    colors: tuple[float, ...]


@dataclass(frozen=True)
class Estimate:
    request: EstimateRequest
    preset: WastePreset
    waste_percent: float
    waste_source: str
    shares: tuple[ColorShare, ...]
    normalized_from: float | None
    gauge_per_in: float
    area_in2: float
    tufts_per_in2: float
    tuft_count: int
    per_tuft_length_in: float
    canonical: YarnTotals
    meters: YarnTotals
    display: YarnTotals


# ---------------------------------------------------------------------------
# parsing helpers
# ---------------------------------------------------------------------------


def fmt_number(value: float, min_decimals: int = 1, max_decimals: int = 2) -> str:
    """Short fixed-point text: 24 -> '24.0', 23.6220472 -> '23.62'."""
    whole, _, fraction = f"{value:.{max_decimals}f}".partition(".")
    fraction = fraction.rstrip("0").ljust(min_decimals, "0")
    return f"{whole}.{fraction}" if fraction else whole


def fmt_yarn(value: float) -> str:
    return f"{value:.{YARN_DECIMALS}f}"


def _split_unit(text: str) -> tuple[str, str | None]:
    raw = text.strip()
    lowered = raw.lower()
    for suffix, unit in (("cm", "cm"), ("in", "in"), ('"', "in")):
        if len(lowered) > len(suffix) and lowered.endswith(suffix):
            return raw[: -len(suffix)].strip(), unit
    return raw, None


def _to_float(flag: str, text: str, example: str, note: str) -> float:
    try:
        value = float(text)
    except (TypeError, ValueError):
        raise UsageError(
            f'{flag} must be a number such as {example} (got "{text}"); {note}'
        ) from None
    if not math.isfinite(value):
        raise UsageError(f'{flag} must be a finite number (got "{text}"); {note}')
    return value


def _unit_word(unit: str) -> str:
    return "inches" if unit == "in" else "centimetres"


def parse_dimension(
    flag: str, text: str, display_units: str, example: str = "24"
) -> Dimension:
    number_text, unit = _split_unit(text)
    hint = unit or DIMENSION_UNIT[display_units]
    value = _to_float(
        flag,
        number_text,
        example=f"{example} or {example}{hint}",
        note=f"it is a length in {_unit_word(hint)}",
    )
    if value <= 0:
        raise UsageError(
            f"{flag} must be greater than 0 (got {fmt_number(value, 1, 4)} {hint}); "
            f"pass a positive length such as {example}"
        )
    return Dimension(value=value, unit=unit)


def parse_gauge(flag: str, text: str, display_units: str) -> float:
    unit = DIMENSION_UNIT[display_units]
    value = _to_float(
        flag,
        text,
        example="1.6" if unit == "cm" else "4",
        note=f"it is your gauge in tufts per {unit}",
    )
    if value <= 0:
        raise UsageError(
            f"{flag} must be greater than 0 (got {fmt_number(value, 1, 4)}); "
            f"it is your gauge in tufts per {unit}, not tufts per square {unit}"
        )
    return value


def parse_percent(flag: str, text: str) -> float:
    value = _to_float(flag, text, example="12", note="it is a percentage, 0 to 100")
    if value < 0 or value > 100:
        raise UsageError(f"{flag} must be between 0 and 100 (got {fmt_number(value, 1, 4)})")
    return value


def parse_color(text: str) -> ColorShare:
    name, separator, percent_text = text.partition("=")
    name = name.strip()
    if not separator:
        raise UsageError(f'--color must be NAME=PERCENT, such as wool=60 (got "{text}")')
    if not name:
        raise UsageError(f'--color needs a name before "=" (got "{text}")')
    try:
        percent = float(percent_text.strip())
    except ValueError:
        raise UsageError(
            f"--color {name}= must use a number for the percent "
            f'(got "{percent_text.strip()}")'
        ) from None
    if not math.isfinite(percent) or percent < 0:
        raise UsageError(
            f"--color {name}={percent_text.strip()} must be zero or greater; "
            "percentages cannot be negative"
        )
    return ColorShare(name=name, percent=percent)


def find_preset(name: str) -> WastePreset:
    preset = PRESET_BY_NAME.get(name.strip().lower())
    if preset is None:
        valid = ", ".join(item.name.lower() for item in PRESETS)
        raise UsageError(f'--preset must be one of {valid} (got "{name}")')
    return preset


def auto_preset(max_dimension_in: float) -> WastePreset:
    for preset in PRESETS:
        if max_dimension_in <= preset.max_dimension_in:
            return preset
    return PRESETS[-1]


def preset_band_text(preset: WastePreset, display_units: str = IMPERIAL) -> str:
    """'frames up to 40.0 in' / 'frames up to 101.6 cm'."""
    unit = DIMENSION_UNIT[display_units]
    if math.isinf(preset.max_dimension_in):
        limit = to_display(PRESETS[-2].max_dimension_in, display_units)
        return f"frames larger than {fmt_number(limit)} {unit}"
    limit = to_display(preset.max_dimension_in, display_units)
    return f"frames up to {fmt_number(limit)} {unit}"


# ---------------------------------------------------------------------------
# unit conversion - canonical units are inches and yards
# ---------------------------------------------------------------------------


def to_display(inches: float, display_units: str) -> float:
    return inches if display_units == IMPERIAL else inches * CM_PER_INCH


def area_to_display(area_in2: float, display_units: str) -> float:
    return area_in2 if display_units == IMPERIAL else area_in2 * CM_PER_INCH * CM_PER_INCH


def density_to_display(per_in2: float, display_units: str) -> float:
    return per_in2 if display_units == IMPERIAL else per_in2 / (CM_PER_INCH * CM_PER_INCH)
# ---------------------------------------------------------------------------
# the estimate
# ---------------------------------------------------------------------------


def _tenths(value: float) -> int:
    return int(round(value * 10))


def _from_tenths(tenths: int) -> float:
    return tenths / 10


def _split_tenths(total_tenths: int, weights: Sequence[float]) -> list[int]:
    """Split rounded tenths by weight so the parts add back up to the total."""
    if total_tenths <= 0 or not weights:
        return [0] * len(weights)
    weight_sum = sum(weights)
    if weight_sum <= 0:
        return [0] * len(weights)
    exact = [total_tenths * weight / weight_sum for weight in weights]
    parts = [math.floor(value) for value in exact]
    leftover = total_tenths - sum(parts)
    order = sorted(range(len(exact)), key=lambda i: (-(exact[i] - parts[i]), i))
    for index in order[:leftover]:
        parts[index] += 1
    return parts


def _yarn_totals(
    base_yards: float,
    waste_yards: float,
    total_yards: float,
    shares: Sequence[ColorShare],
    factor: float,
    unit: str,
) -> YarnTotals:
    total_t = _tenths(total_yards * factor)
    base_t = _tenths(base_yards * factor)
    color_t = _split_tenths(total_t, [share.percent for share in shares])
    return YarnTotals(
        unit=unit,
        base=_from_tenths(base_t),
        waste=_from_tenths(total_t - base_t),
        total=_from_tenths(total_t),
        colors=tuple(_from_tenths(value) for value in color_t),
    )


def normalize_shares(colors: Sequence[ColorShare]) -> tuple[tuple[ColorShare, ...], float | None]:
    """Scale shares to 100 percent; report the original total when it changed."""
    entered = sum(color.percent for color in colors)
    if entered <= 0:
        return tuple(ColorShare(color.name, 0.0) for color in colors), None
    if abs(entered - 100.0) <= SHARE_TOLERANCE:
        return tuple(colors), None
    scaled = tuple(ColorShare(color.name, color.percent * 100.0 / entered) for color in colors)
    return scaled, entered


def estimate(request: EstimateRequest) -> Estimate:
    units = request.units
    gauge_per_in = request.gauge if units == IMPERIAL else request.gauge * CM_PER_INCH
    area_in2 = request.width_in * request.height_in
    tufts_per_in2 = gauge_per_in * gauge_per_in
    tuft_count = int(round(area_in2 * tufts_per_in2))
    per_tuft_length_in = 2.0 * request.pile_height_in + BACKING_ALLOWANCE_IN

    base_yards = tuft_count * per_tuft_length_in / INCHES_PER_YARD
    if request.waste_override is not None:
        waste_percent = request.waste_override
        waste_source = "override"
    else:
        waste_percent = request.preset.percent
        waste_source = "preset" if request.preset_forced else "auto"
    waste_yards = base_yards * waste_percent / 100.0
    total_yards = base_yards + waste_yards

    shares, normalized_from = normalize_shares(request.colors)
    canonical = _yarn_totals(
        base_yards, waste_yards, total_yards, shares, 1.0, YARN_UNIT[IMPERIAL]
    )
    meters = _yarn_totals(
        base_yards, waste_yards, total_yards, shares, METERS_PER_YARD, YARN_UNIT[METRIC]
    )
    display = meters if units == METRIC else canonical

    return Estimate(
        request=request,
        preset=request.preset,
        waste_percent=waste_percent,
        waste_source=waste_source,
        shares=shares,
        normalized_from=normalized_from,
        gauge_per_in=gauge_per_in,
        area_in2=area_in2,
        tufts_per_in2=tufts_per_in2,
        tuft_count=tuft_count,
        per_tuft_length_in=per_tuft_length_in,
        canonical=canonical,
        meters=meters,
        display=display,
    )


def build_request(
    *,
    width: Dimension | None,
    height: Dimension | None,
    pile_height: Dimension | None,
    gauge: float | None,
    units: str,
    colors: tuple[ColorShare, ...],
    preset: WastePreset | None,
    preset_forced: bool,
    waste_override: float | None,
) -> EstimateRequest:
    missing = [
        flag
        for flag, value in (
            ("--width", width),
            ("--height", height),
            ("--pile-height", pile_height),
            ("--gauge", gauge),
        )
        if value is None
    ]
    if missing:
        raise UsageError("missing required options: " + ", ".join(missing))

    width_in = width.inches(units)
    height_in = height.inches(units)
    pile_in = pile_height.inches(units)
    resolved_preset = preset if preset is not None else auto_preset(max(width_in, height_in))

    notes: list[str] = []
    for flag, dimension in (
        ("--width", width),
        ("--height", height),
        ("--pile-height", pile_height),
    ):
        if dimension.unit is not None and dimension.unit != DIMENSION_UNIT[units]:
            notes.append(
                f"{flag} came in as an explicit {dimension.unit} value, read as "
                f"{fmt_number(to_display(dimension.inches(units), units))} {DIMENSION_UNIT[units]}"
            )

    return EstimateRequest(
        width_in=width_in,
        height_in=height_in,
        pile_height_in=pile_in,
        gauge=gauge,
        units=units,
        colors=colors,
        preset=resolved_preset,
        preset_forced=preset_forced,
        waste_override=waste_override,
        notes=tuple(notes),
    )


def worked_example() -> Estimate:
    """The 24 x 36 in example that --help and the README both quote."""
    request = EstimateRequest(
        width_in=24.0,
        height_in=36.0,
        pile_height_in=0.75,
        gauge=4.0,
        units=IMPERIAL,
        colors=(ColorShare("Main", 100.0),),
        preset=PRESET_BY_NAME["medium"],
        preset_forced=False,
        waste_override=None,
    )
    return estimate(request)


# ---------------------------------------------------------------------------
# rendering
# ---------------------------------------------------------------------------


def _box(sections: Sequence[Sequence[str]]) -> list[str]:
    """Wrap pre-aligned content lines in one ASCII box with rule separators."""
    content_width = max(
        MIN_CONTENT_WIDTH, max(len(line) for section in sections for line in section)
    )
    rule = "+" + "-" * (content_width + 2 * COLUMN_GAP) + "+"
    lines = [rule]
    for index, section in enumerate(sections):
        if index:
            lines.append(rule)
        for line in section:
            lines.append("|" + f" {line} ".ljust(content_width + 2 * COLUMN_GAP) + "|")
    lines.append(rule)
    return lines


def render_table(
    headers: Sequence[str], rows: Sequence[Sequence[str]], aligns: Sequence[str]
) -> str:
    widths = [
        max([len(headers[column])] + [len(row[column]) for row in rows])
        for column in range(len(headers))
    ]

    def line(cells: Sequence[str]) -> str:
        padded = [
            cell.rjust(widths[column]) if aligns[column] == "right" else cell.ljust(widths[column])
            for column, cell in enumerate(cells)
        ]
        return "| " + " | ".join(padded) + " |"

    rule = "+" + "+".join("-" * (width + 2) for width in widths) + "+"
    out = [rule, line(headers), rule]
    out.extend(line(row) for row in rows)
    out.append(rule)
    return "\n".join(out)


def preset_band_cell(preset: WastePreset) -> str:
    if math.isinf(preset.max_dimension_in):
        inches = PRESETS[-2].max_dimension_in
        return f"larger than {fmt_number(inches)} in ({fmt_number(to_display(inches, METRIC))} cm)"
    return (
        f"up to {fmt_number(preset.max_dimension_in)} in "
        f"({fmt_number(to_display(preset.max_dimension_in, METRIC))} cm)"
    )


def render_presets() -> str:
    rows = [
        (preset.name, preset_band_cell(preset), f"{fmt_number(preset.percent)}%")
        for preset in PRESETS
    ]
    return "\n".join(
        [
            f"{TOOL} {VERSION}  waste allowance presets",
            "",
            render_table(
                ("Preset", "Frame size band", "Waste"), rows, ("left", "left", "right")
            ),
            "",
            "The band is chosen from the larger frame dimension (width or height).",
            "--preset NAME forces a band; --waste PERCENT replaces the percentage.",
            "Bands are capped widths, so a 24.0 in frame falls in Small and a",
            "24.1 in frame falls in Medium.",
        ]
    )


def _frame_rows(est: Estimate) -> list[tuple[str, str]]:
    request = est.request
    units = request.units
    dim = DIMENSION_UNIT[units]
    width_disp = to_display(request.width_in, units)
    height_disp = to_display(request.height_in, units)
    pile_disp = to_display(request.pile_height_in, units)
    area_disp = area_to_display(est.area_in2, units)
    density_disp = density_to_display(est.tufts_per_in2, units)
    per_tuft_disp = to_display(est.per_tuft_length_in, units)
    backing_disp = to_display(BACKING_ALLOWANCE_IN, units)
    if units == IMPERIAL:
        span = (
            f"({fmt_number(request.width_in / 12.0)} ft x "
            f"{fmt_number(request.height_in / 12.0)} ft)"
        )
    else:
        span = f"({fmt_number(width_disp / 100.0)} m x {fmt_number(height_disp / 100.0)} m)"

    rows = [
        ("Size", f"{fmt_number(width_disp)} {dim} x {fmt_number(height_disp)} {dim}  {span}"),
        ("Pile height", f"{fmt_number(pile_disp)} {dim}"),
        ("Gauge", f"{fmt_number(request.gauge)} tufts per {dim}"),
        (
            "Tufts",
            f"{est.tuft_count:,}  ({fmt_number(density_disp)} per sq {dim} x "
            f"{fmt_number(area_disp)} sq {dim})",
        ),
        (
            "Yarn per tuft",
            f"{fmt_number(per_tuft_disp)} {dim}  (2 x {fmt_number(pile_disp)} {dim} + "
            f"{fmt_number(backing_disp, 1, 3)} {dim} backing)",
        ),
    ]
    rows.extend(("Unit note", note) for note in request.notes)
    return rows


def _yarn_rows(est: Estimate) -> list[tuple[str, str]]:
    request = est.request
    yarn = est.display.unit
    source = {
        "auto": "auto",
        "preset": "forced by --preset",
        "override": "replaced by --waste",
    }[est.waste_source]
    preset_text = (
        f"{est.preset.name} ({source}) - {fmt_number(est.preset.percent)}% for "
        f"{preset_band_text(est.preset, request.units)}"
    )
    return [
        ("Base yarn", f"{fmt_yarn(est.display.base)} {yarn}"),
        ("Waste preset", preset_text),
        (
            "Waste allowance",
            f"{fmt_yarn(est.display.waste)} {yarn}  ({fmt_number(est.waste_percent)}%)",
        ),
        ("Total yarn", f"{fmt_yarn(est.display.total)} {yarn}"),
    ]


def _color_rows(est: Estimate) -> list[tuple[str, str]]:
    yarn = est.display.unit
    rows: list[tuple[str, str]] = [("Color", f"{'Share':>8}  {'Yarn':>10}")]
    if est.normalized_from is not None:
        rows.append(
            (
                "Shares",
                f"entered total {fmt_number(est.normalized_from)}%, normalized to 100.0%",
            )
        )
    rows.extend(
        (
            share.name,
            f"{fmt_number(share.percent)}%".rjust(8)
            + "  "
            + f"{fmt_yarn(est.display.colors[index])} {yarn}".rjust(10),
        )
        for index, share in enumerate(est.shares)
    )
    return rows


def _formula_rows(est: Estimate) -> list[tuple[str, str]]:
    request = est.request
    units = request.units
    dim = DIMENSION_UNIT[units]
    yarn = est.display.unit
    pile_disp = to_display(request.pile_height_in, units)
    area_disp = area_to_display(est.area_in2, units)
    density_disp = density_to_display(est.tufts_per_in2, units)
    per_tuft_disp = to_display(est.per_tuft_length_in, units)
    backing_disp = to_display(BACKING_ALLOWANCE_IN, units)
    divisor_value = INCHES_PER_YARD if units == IMPERIAL else CM_PER_YARD
    divisor_unit = "in" if units == IMPERIAL else "cm"
    divisor_text = f"{divisor_value:g}"
    return [
        (
            "tufts",
            f"area {fmt_number(area_disp)} sq {dim} x gauge^2 {fmt_number(density_disp)}"
            f" = {est.tuft_count:,}",
        ),
        (
            "yarn per tuft",
            f"2 x {fmt_number(pile_disp)} {dim} + {fmt_number(backing_disp, 1, 3)} {dim}"
            f" = {fmt_number(per_tuft_disp)} {dim}",
        ),
        (
            "base yarn",
            f"{est.tuft_count:,} x {fmt_number(per_tuft_disp)} {divisor_unit} / "
            f"{divisor_text} = {fmt_yarn(est.display.base)} {yarn}",
        ),
        (
            "total yarn",
            f"{fmt_yarn(est.display.base)} {yarn} + {fmt_number(est.waste_percent)}%"
            f" waste = {fmt_yarn(est.display.total)} {yarn}",
        ),
    ]


def render_report(est: Estimate) -> str:
    request = est.request
    dim = DIMENSION_UNIT[request.units]
    yarn = est.display.unit
    width_disp = to_display(request.width_in, request.units)
    height_disp = to_display(request.height_in, request.units)

    sections = [
        [
            f"{TOOL} {VERSION}  wool yarn estimate",
            f"{fmt_number(width_disp)} {dim} x {fmt_number(height_disp)} {dim} frame -> "
            f"{fmt_yarn(est.display.total)} {yarn} total",
        ]
    ]
    labelled = [
        ("FRAME", _frame_rows(est)),
        ("YARN", _yarn_rows(est)),
        ("COLORS", _color_rows(est)),
        ("FORMULA USED", _formula_rows(est)),
    ]
    label_width = max(len(label) for _, rows in labelled for label, _ in rows) + COLUMN_GAP
    for heading, rows in labelled:
        sections.append(
            [heading] + [f"  {label.ljust(label_width)}{value}" for label, value in rows]
        )

    return "\n".join(_box(sections))


def _round(value: float, decimals: int = 4) -> float:
    return round(value, decimals)


def render_json(est: Estimate) -> str:
    request = est.request
    units = request.units
    dim = DIMENSION_UNIT[units]
    payload = {
        "tool": PROG,
        "version": VERSION,
        "units": units,
        "inputs": {
            "frame_width_in": _round(request.width_in),
            "frame_height_in": _round(request.height_in),
            "pile_height_in": _round(request.pile_height_in),
            "gauge": _round(request.gauge),
            "gauge_unit": f"tuft/{dim}",
            "gauge_per_inch": _round(est.gauge_per_in),
            "display_unit": dim,
            "frame_width_display": _round(to_display(request.width_in, units)),
            "frame_height_display": _round(to_display(request.height_in, units)),
            "pile_height_display": _round(to_display(request.pile_height_in, units)),
        },
        "derived": {
            "area_in2": _round(est.area_in2),
            "tufts_per_in2": _round(est.tufts_per_in2),
            "tuft_count": est.tuft_count,
            "per_tuft_length_in": _round(est.per_tuft_length_in),
            "backing_allowance_in": BACKING_ALLOWANCE_IN,
        },
        "waste": {
            "preset": est.preset.name,
            "percent": _round(est.waste_percent),
            "source": est.waste_source,
        },
        "base_yards": est.canonical.base,
        "waste_yards": est.canonical.waste,
        "total_yards": est.canonical.total,
        "base_meters": est.meters.base,
        "waste_meters": est.meters.waste,
        "total_meters": est.meters.total,
        "display": {
            "yarn_unit": est.display.unit,
            "dimension_unit": dim,
            "base": est.display.base,
            "waste": est.display.waste,
            "total": est.display.total,
        },
        "colors": [
            {
                "name": share.name,
                "percent": _round(share.percent),
                "yards": est.canonical.colors[index],
                "meters": est.meters.colors[index],
                "display": est.display.colors[index],
            }
            for index, share in enumerate(est.shares)
        ],
        "formula": {
            "tuft_count": "frame_area_x_gauge_squared",
            "per_tuft_length_in": "2_x_pile_height_plus_0_25_in",
            "total_yards": "tuft_count_x_per_tuft_length_plus_waste",
        },
    }
    if est.normalized_from is not None:
        payload["waste"]["normalized_from_percent"] = _round(est.normalized_from)
    return json.dumps(payload, indent=2)


def _epilog() -> str:
    est = worked_example()
    return "\n".join(
        [
            "worked example",
            f"  $ {PROG} --width 24 --height 36 --pile-height 0.75 --gauge 4",
            "  24.0 in x 36.0 in frame, 0.75 in pile, 4.0 tufts per in",
            f"  {est.tuft_count:,} tufts x {fmt_number(est.per_tuft_length_in)} in = "
            f"{fmt_yarn(est.display.base)} yd base yarn",
            f"  {est.preset.name} preset {fmt_number(est.preset.percent)}% waste = "
            f"{fmt_yarn(est.display.waste)} yd",
            f"  total yarn = {fmt_yarn(est.display.total)} yd",
            "",
            "assumptions",
            "  tuft count    = frame area x gauge^2, using the gauge you pass in",
            "  yarn per tuft = 2 x pile height + 0.25 in (0.635 cm) backing allowance,",
            "                  because a tuft passes down and back up through the cloth",
            "  total yarn    = tufts x yarn per tuft, plus the waste allowance",
            "  waste         = a fixed percent per frame-size band, chosen from the",
            "                  larger frame dimension; --preset forces a band and",
            "                  --waste replaces the percentage for this run",
            "  conversions   = 1 yd = 36 in, 1 in = 2.54 cm, 1 yd = 0.9144 m",
            "  not modelled  = loop-vs-cut calibration, yarn weight (oz/yd) and",
            "                  backing deductions; no honest constant exists for them",
            "",
            "exit codes",
            "  0  estimate or listing printed",
            "  2  usage or validation error (message on stderr, nothing on stdout)",
        ]
    )


class _Parser(argparse.ArgumentParser):
    """argparse that always points at --help and always exits 2."""

    def error(self, message: str) -> None:  # type: ignore[override]
        self.print_usage(sys.stderr)
        print(f"{self.prog}: error: {message}", file=sys.stderr)
        print(HINT, file=sys.stderr)
        raise SystemExit(2)
def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog=PROG,
        description=(
            "Estimate the wool yarn a rug needs from its frame size, pile height and\n"
            "your own gauge in tufts per inch (or per cm with --units metric).\n"
            "Stateless: every run recomputes from its flags, writes no files and\n"
            "sends nothing over the network."
        ),
        epilog=_epilog(),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "-w", "--width", metavar="IN", help="frame width, e.g. 24 or 24in (required)"
    )
    parser.add_argument(
        "-H", "--height", metavar="IN", help="frame height, e.g. 36 or 36in (required)"
    )
    parser.add_argument(
        "-p", "--pile-height", metavar="IN",
        help="finished pile height, e.g. 0.75 or 0.75in (required)",
    )
    parser.add_argument(
        "-g", "--gauge", metavar="TUFTS",
        help="your gauge in tufts per inch, or per cm with --units metric (required)",
    )
    parser.add_argument(
        "-u", "--units", choices=(IMPERIAL, METRIC), default=IMPERIAL,
        help="measurement system for input and display (default: imperial)",
    )
    parser.add_argument(
        "-c", "--color", action="append", metavar="NAME=PERCENT",
        help="repeatable wool color share, e.g. -c wool=60 -c cream=40 "
             "(default: a single Main color at 100%%)",
    )
    parser.add_argument(
        "-P", "--preset", metavar="NAME",
        help="force a waste band instead of auto-selecting: small, medium, large, xl "
             "(default: auto, from the larger frame dimension)",
    )
    parser.add_argument(
        "--waste", metavar="PERCENT",
        help="replace the preset waste percentage for this run, 0-100 "
             "(default: the resolved preset's percentage)",
    )
    parser.add_argument(
        "-j", "--json", action="store_true",
        help="print exactly one JSON object instead of the report (default: off)",
    )
    parser.add_argument(
        "--list-presets", action="store_true",
        help="print the waste preset table and exit (default: off)",
    )
    parser.add_argument(
        "--version", action="version", version=f"{PROG} {VERSION}",
        help="print the version and exit (default: off)",
    )
    return parser


@dataclass(frozen=True)
class ParsedInputs:
    width: Dimension | None
    height: Dimension | None
    pile_height: Dimension | None
    gauge: float | None
    units: str
    colors: tuple[ColorShare, ...]
    preset: WastePreset | None
    preset_forced: bool
    waste_override: float | None


def parse_inputs(args: argparse.Namespace) -> ParsedInputs:
    units = args.units
    width = parse_dimension("--width", args.width, units) if args.width is not None else None
    height = parse_dimension("--height", args.height, units) if args.height is not None else None
    pile_height = (
        parse_dimension("--pile-height", args.pile_height, units, example="0.75")
        if args.pile_height is not None
        else None
    )
    gauge = parse_gauge("--gauge", args.gauge, units) if args.gauge is not None else None

    colors = tuple(parse_color(text) for text in (args.color or ()))
    seen: set[str] = set()
    for color in colors:
        key = color.name.casefold()
        if key in seen:
            raise UsageError(
                f"--color {color.name} was given more than once; "
                "combine it into a single NAME=PERCENT"
            )
        seen.add(key)
    if colors and sum(color.percent for color in colors) <= 0:
        raise UsageError("--color percentages must add up to more than 0")

    preset = find_preset(args.preset) if args.preset is not None else None
    waste_override = parse_percent("--waste", args.waste) if args.waste is not None else None

    return ParsedInputs(
        width=width,
        height=height,
        pile_height=pile_height,
        gauge=gauge,
        units=units,
        colors=colors or (ColorShare("Main", 100.0),),
        preset=preset,
        preset_forced=preset is not None,
        waste_override=waste_override,
    )


def _emit(text: str) -> None:
    try:
        sys.stdout.write(text + "\n")
        sys.stdout.flush()
    except BrokenPipeError:
        # A downstream reader (for example `| head`) closed the pipe: stop quietly.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())


def _fail(message: str, show_quickstart: bool = False) -> int:
    print(f"{PROG}: error: {message}", file=sys.stderr)
    print(HINT, file=sys.stderr)
    if show_quickstart:
        example = worked_example()
        print("", file=sys.stderr)
        print("quick start", file=sys.stderr)
        print(f"  {PROG} --width 24 --height 36 --pile-height 0.75 --gauge 4", file=sys.stderr)
        print(
            f"  -> {fmt_yarn(example.display.total)} {example.display.unit} total from "
            f"{example.tuft_count:,} tufts ({example.preset.name} "
            f"{fmt_number(example.waste_percent)}% waste)",
            file=sys.stderr,
        )
    return 2


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        inputs = parse_inputs(args)
        if args.list_presets:
            _emit(render_presets())
            return 0
        request = build_request(
            width=inputs.width,
            height=inputs.height,
            pile_height=inputs.pile_height,
            gauge=inputs.gauge,
            units=inputs.units,
            colors=inputs.colors,
            preset=inputs.preset,
            preset_forced=inputs.preset_forced,
            waste_override=inputs.waste_override,
        )
        result = estimate(request)
    except UsageError as exc:
        message = str(exc)
        return _fail(message, show_quickstart=message.startswith("missing required options"))

    if result.normalized_from is not None:
        print(
            f"{PROG}: warning: --color shares add up to "
            f"{fmt_number(result.normalized_from)}%, normalized to 100.0%",
            file=sys.stderr,
        )

    _emit(render_json(result) if args.json else render_report(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
