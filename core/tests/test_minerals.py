# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Tests for the mineral shapes : unique, rounded and stable (core/minerals.py)."""

import re
from urllib.parse import unquote

from django.template import Context, Template

from core import minerals


def _radii(value):
    return [float(number) for number in re.findall(r"([\d.]+)(?:%|px)", value)]


class TestPebble:
    def test_the_same_key_draws_the_same_pebble(self):
        assert minerals.pebble("RISK-1") == minerals.pebble("RISK-1")

    def test_no_two_pebbles_are_alike(self):
        shapes = {minerals.pebble(f"badge-{index}") for index in range(200)}
        assert len(shapes) == 200

    def test_every_side_stays_curved(self):
        for index in range(100):
            radii = _radii(minerals.pebble(index))
            assert len(radii) == 8
            assert all(36 <= radius <= 64 for radius in radii)


class TestPill:
    def test_no_two_pills_are_alike(self):
        shapes = {minerals.pill(f"badge-{index}") for index in range(200)}
        assert len(shapes) == 200

    def test_the_ends_are_rounded_whatever_the_length(self):
        """Across in pixels (a long pill never turns into a lens), down in percent of the height."""
        for index in range(100):
            across, down = minerals.pill(index).split(" / ")
            assert all(8 <= float(value[:-2]) <= 15 for value in across.split())
            assert all(40 <= float(value[:-1]) <= 60 for value in down.split())


class TestPageRank:
    def test_keyless_elements_of_one_page_never_share_an_outline(self):
        """Every template of the page counts on, an inclusion tag included."""
        token = minerals.begin_page("/risks/")
        try:
            html = Template(
                "{% load ui %}{% for i in items %}{% badge variant='success' label='Done' %}{% endfor %}"
            ).render(Context({"items": range(20)}))
        finally:
            minerals.end_page(token)
        shapes = re.findall(r'style="border-radius:([^;]+);"', html)
        assert len(shapes) == 20
        assert len(set(shapes)) == 20

    def test_a_page_renders_the_same_shapes_on_every_load(self):
        def render():
            token = minerals.begin_page("/risks/")
            try:
                return Template("{% load ui %}{% pill %}{% pill %}{% pebble %}").render(Context())
            finally:
                minerals.end_page(token)

        assert render() == render()


class TestRock:
    def test_no_two_cells_are_alike(self):
        shapes = {minerals.rock(f"cell-{row}-{column}") for row in range(5) for column in range(5)}
        assert len(shapes) == 25

    def test_every_corner_is_rounded(self):
        for index in range(100):
            radii = _radii(minerals.rock(index))
            assert len(radii) == 8
            assert all(6 <= radius <= 17 for radius in radii)


class TestGaugeMask:
    def test_the_outline_is_drawn_with_curves_only(self):
        path = minerals.strata_path("framework-1")
        assert path.startswith("M") and path.endswith("Z")
        # Quadratic curves along both edges (each L only finishes the chain, in
        # the direction of the last curve), and two cubic round caps.
        assert set(re.findall(r"[A-Za-z]", path)) <= {"M", "Q", "L", "C", "Z"}
        assert path.count("C") == 2

    def test_the_mask_is_an_inline_image(self):
        """An inline SVG : the Content Security Policy allows data: images, nothing leaves."""
        mask = minerals.gauge_mask("framework-1")
        assert mask.startswith('url("data:image/svg+xml,')
        assert "preserveAspectRatio='none'" in unquote(mask)

    def test_two_gauges_have_two_outlines(self):
        assert minerals.gauge_mask("a") != minerals.gauge_mask("b")
        assert minerals.gauge_mask("a") == minerals.gauge_mask("a")


class TestGaugeTag:
    def test_the_gauge_names_its_value(self):
        html = Template('{% load ui %}{% gauge 62 key="fw-1" label="ISO 27001 : 62 %" %}').render(Context({}))
        assert 'role="img"' in html
        assert 'aria-label="ISO 27001 : 62 %"' in html
        assert "width:62.0%" in html
        assert "--gauge-mask:" in html

    def test_a_value_out_of_bounds_is_held_within_the_gauge(self):
        html = Template('{% load ui %}{% gauge 140 key="x" %}{% gauge -5 key="y" %}').render(Context({}))
        assert "width:100.0%" in html
        assert "width:0.0%" in html

    def test_a_stacked_gauge_without_a_label_names_its_parts(self):
        html = Template('{% load ui %}{% stacked_gauge compliant=12 non_compliant=3 key="s" %}').render(Context({}))
        assert 'aria-label="Compliant : 12, Non-compliant : 3, Not assessed : 0"' in html
        assert html.count('class="gauge__part"') == 2
