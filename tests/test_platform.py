from __future__ import annotations

import sys

import pytest

from python_input_control.models import BrowserContext, ModifierKey, ScreenPoint
from python_input_control.platform import (
    SystemPlatformAdapter,
    adapt_point_for_pyautogui,
    css_pixels_per_scroll_tick,
    restore_point_from_pyautogui,
    translate_viewport_to_physical_screen,
)


@pytest.mark.parametrize(
    ("context", "viewport", "expected"),
    [
        (
            BrowserContext(
                screen_x=100.0,
                screen_y=50.0,
                outer_height=900.0,
                inner_height=820.0,
                outer_width=1280.0,
                inner_width=1280.0,
                device_pixel_ratio=1.0,
                scroll_x=0.0,
                scroll_y=0.0,
            ),
            (640.0, 480.0),
            ScreenPoint(740.0, 610.0),
        ),
        (
            BrowserContext(
                screen_x=100.0,
                screen_y=50.0,
                outer_height=900.0,
                inner_height=815.0,
                outer_width=1280.0,
                inner_width=1280.0,
                device_pixel_ratio=2.0,
                scroll_x=0.0,
                scroll_y=0.0,
            ),
            (10.0, 20.0),
            ScreenPoint(220.0, 310.0),
        ),
        (
            BrowserContext(
                screen_x=-1400.0,
                screen_y=20.0,
                outer_height=900.0,
                inner_height=820.0,
                outer_width=1280.0,
                inner_width=1200.0,
                device_pixel_ratio=1.0,
                scroll_x=0.0,
                scroll_y=0.0,
            ),
            (10.0, 15.0),
            ScreenPoint(-1350.0, 115.0),
        ),
        (
            BrowserContext(
                screen_x=30.0,
                screen_y=40.0,
                outer_height=800.0,
                inner_height=800.0,
                outer_width=1200.0,
                inner_width=1200.0,
                device_pixel_ratio=1.5,
                scroll_x=120.0,
                scroll_y=450.0,
            ),
            (100.0, 200.0),
            ScreenPoint(195.0, 360.0),
        ),
    ],
)
def test_translate_viewport_to_physical_screen_scales_browser_geometry_into_physical_pixels(
    context: BrowserContext,
    viewport: tuple[float, float],
    expected: ScreenPoint,
) -> None:
    assert translate_viewport_to_physical_screen(context, *viewport) == expected


def _maximized_chrome_with_left_strip(device_pixel_ratio: float, inner_width: float, inner_height: float, origin: tuple[float, float] | None) -> BrowserContext:
    # Measured on Linux/X11: maximized 1920x1080 window with a 56 DIP strip left of the viewport.
    return BrowserContext(
        screen_x=0.0,
        screen_y=0.0,
        outer_height=1080.0,
        inner_height=inner_height,
        outer_width=1920.0,
        inner_width=inner_width,
        device_pixel_ratio=device_pixel_ratio,
        scroll_x=0.0,
        scroll_y=0.0,
        viewport_screen_x=None if origin is None else origin[0],
        viewport_screen_y=None if origin is None else origin[1],
    )


def test_measured_viewport_origin_replaces_the_side_chrome_heuristic() -> None:
    measured = _maximized_chrome_with_left_strip(1.0, 1864.0, 943.0, (56.0, 137.0))
    heuristic = _maximized_chrome_with_left_strip(1.0, 1864.0, 943.0, None)

    assert translate_viewport_to_physical_screen(measured, 800.0, 500.0) == ScreenPoint(856.0, 637.0)
    assert translate_viewport_to_physical_screen(heuristic, 800.0, 500.0) == ScreenPoint(828.0, 637.0)


def test_measured_viewport_origin_is_exact_under_page_zoom() -> None:
    # 125% zoom: devicePixelRatio 1.25 and the origin is reported in zoomed CSS px (56 / 1.25, 137 / 1.25).
    context = _maximized_chrome_with_left_strip(1.25, 1491.0, 754.0, (44.8, 109.6))

    target = translate_viewport_to_physical_screen(context, 640.0, 400.0)

    assert target.x == pytest.approx(856.0)
    assert target.y == pytest.approx(637.0)


def test_translation_without_browser_context_uses_absolute_screen_pixels() -> None:
    assert translate_viewport_to_physical_screen(None, -1200.0, 35.5) == ScreenPoint(-1200.0, 35.5)


@pytest.mark.parametrize(("platform_name", "expected"), [("linux", 120.0), ("windows", 100.0), ("macos", 100.0)])
def test_css_pixels_per_scroll_tick(platform_name: str, expected: float) -> None:
    assert css_pixels_per_scroll_tick(platform_name) == expected


def test_scroll_offsets_do_not_affect_viewport_relative_translation() -> None:
    base_context = BrowserContext(
        screen_x=10.0,
        screen_y=20.0,
        outer_height=900.0,
        inner_height=820.0,
        outer_width=1280.0,
        inner_width=1240.0,
        device_pixel_ratio=1.0,
        scroll_x=0.0,
        scroll_y=0.0,
    )
    scrolled_context = BrowserContext(
        screen_x=10.0,
        screen_y=20.0,
        outer_height=900.0,
        inner_height=820.0,
        outer_width=1280.0,
        inner_width=1240.0,
        device_pixel_ratio=1.0,
        scroll_x=500.0,
        scroll_y=800.0,
    )

    assert translate_viewport_to_physical_screen(base_context, 100.0, 200.0) == translate_viewport_to_physical_screen(
        scrolled_context,
        100.0,
        200.0,
    )


def test_pyautogui_coordinate_adaptation_round_trips_for_macos_retina() -> None:
    context = BrowserContext(
        screen_x=0.0,
        screen_y=0.0,
        outer_height=900.0,
        inner_height=820.0,
        outer_width=1280.0,
        inner_width=1280.0,
        device_pixel_ratio=2.0,
        scroll_x=0.0,
        scroll_y=0.0,
    )
    point = ScreenPoint(220.0, 140.0)

    adapted = adapt_point_for_pyautogui(point, context, "macos")

    assert adapted == ScreenPoint(110.0, 70.0)
    assert restore_point_from_pyautogui(adapted, context, "macos") == point
    assert adapt_point_for_pyautogui(point, context, "linux") == point
    assert adapt_point_for_pyautogui(point, None, "macos") == point
    assert restore_point_from_pyautogui(point, None, "macos") == point


@pytest.mark.parametrize(
    ("platform_name", "expected_modifier"),
    [
        ("darwin", ModifierKey.COMMAND),
        ("linux", ModifierKey.CONTROL),
        ("win32", ModifierKey.CONTROL),
    ],
)
def test_system_platform_adapter_selects_expected_modifier(
    monkeypatch: pytest.MonkeyPatch,
    platform_name: str,
    expected_modifier: ModifierKey,
) -> None:
    adapter = SystemPlatformAdapter()

    monkeypatch.setattr(sys, "platform", platform_name)
    assert adapter.select_all_modifier() == expected_modifier
