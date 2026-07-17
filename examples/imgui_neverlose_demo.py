"""High-fidelity Neverlose-style UI demo using imgui-bundle.

This example recreates the visual language of Rw0ter/neverlose-last
(C++17 + DirectX 11 + Dear ImGui) in Python with OpenGL/GLFW.

Run:
    python examples/imgui_neverlose_demo.py
"""

from __future__ import annotations

import math
import time
from pathlib import Path
from typing import Any

import OpenGL.GL as gl
import glfw
from imgui_bundle import imgui
from imgui_bundle.python_backends.glfw_backend import GlfwRenderer

# ---------------------------------------------------------------------------
# Theme constants, extracted from neverlose-last/gui.hpp
# ---------------------------------------------------------------------------
class NLColors:
    accent = (0.30, 0.49, 1.00, 1.00)
    text = (1.00, 1.00, 1.00, 1.00)
    text_disabled = (0.51, 0.52, 0.56, 1.00)
    border = (1.00, 1.00, 1.00, 0.03)
    frame_inactive = (0.023, 0.039, 0.070, 1.00)
    frame_active = (0.043, 0.070, 0.137, 1.00)
    button = (0.031, 0.035, 0.058, 1.00)
    button_hovered = (0.050, 0.054, 0.078, 1.00)
    button_active = (0.070, 0.074, 0.098, 1.00)
    group_box_bg = (0.019, 0.035, 0.062, 1.00)
    window_bg = (0.011, 0.019, 0.035, 1.00)


def to_imcolor(rgba: tuple[float, float, float, float], alpha: float = 1.0) -> imgui.ImColor:
    return imgui.ImColor(rgba[0], rgba[1], rgba[2], rgba[3] * alpha)


def to_u32(rgba: tuple[float, float, float, float], alpha: float = 1.0) -> int:
    c = to_imcolor(rgba, alpha)
    return imgui.color_convert_float4_to_u32(c.value)


# ---------------------------------------------------------------------------
# Animation helper
# ---------------------------------------------------------------------------
_animator: dict[Any, float] = {}


def animate(key: Any, target: float, speed: float = 14.0) -> float:
    """Return a smoothly interpolated value for a given key."""
    dt = imgui.get_io().delta_time
    current = _animator.get(key, target)
    alpha = 1.0 - math.exp(-speed * max(dt, 0.0))
    value = current + (target - current) * alpha
    if abs(value - target) < 0.001:
        value = target
    _animator[key] = value
    return value


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------
class DemoState:
    def __init__(self) -> None:
        self.page = 0
        self.rage_subtab = 0
        self.legit_subtab = 0
        self.visuals_subtab = 0

        # Aimbot toggles
        self.enabled = False
        self.silent_aim = False
        self.auto_fire = False
        self.aim_through_walls = False
        self.remove_recoil = False
        self.remove_spread = False

        # Sliders
        self.fov = 100.0
        self.smooth = 5.0
        self.min_damage = 15.0
        self.hit_chance = 50.0
        self.body_offset = 0.0

        # Combos
        self.target_mode = 0
        self.hitbox = 0
        self.priority = 0

        # Visuals
        self.show_boxes = True
        self.show_fov = True
        self.show_names = True
        self.show_health = True
        self.chams = False

        # Gamepad
        self.gamepad_enabled = False
        self.gamepad_mode = 0
        self.gamepad_aim_button = 5  # RB
        self.gamepad_sensitivity = 1.0
        self.gamepad_deadzone = 0.1
        self.gamepad_trigger_threshold = 0.5

        # Config / profile
        self.config_name = "Default"
        self.show_config_menu = False
        self.show_profile_menu = False

        # Notifications
        self.notifications: list[dict[str, Any]] = []

        # Tab definitions
        self.tabs = [
            ("\uf05b", "Rage"),
            ("\uf245", "Legit"),
            ("\uf007", "Players"),
            ("\uf0ac", "World"),
            ("\uf0b1", "Inventory"),
            ("\uf013", "Misc"),
            ("\uf11b", "Gamepad"),
        ]

    def notify(self, title: str, content: str, duration: float = 3.0) -> None:
        self.notifications.append(
            {
                "title": title,
                "content": content,
                "created": time.time(),
                "duration": duration,
            }
        )


state = DemoState()


# ---------------------------------------------------------------------------
# Fonts
# ---------------------------------------------------------------------------
def load_fonts() -> None:
    io = imgui.get_io()
    font_dir = Path(__file__).parent.parent / "assets" / "fonts"

    inter_medium = font_dir / "Inter-Medium.ttf"
    inter_semibold = font_dir / "Inter-SemiBold.ttf"
    fa_solid = font_dir / "fa-solid-900.ttf"

    # Build a merged font: Inter for text, Font Awesome for icons.
    # If files are missing, fall back to the default ProggyClean font.
    if inter_medium.exists() and fa_solid.exists():
        cfg = imgui.ImFontConfig()
        cfg.merge_mode = False
        io.fonts.add_font_from_file_ttf(str(inter_medium), 15.0, cfg)

        cfg_icons = imgui.ImFontConfig()
        cfg_icons.merge_mode = True
        # Font Awesome glyphs range
        icons_ranges = [0xF000, 0xF2E0, 0]
        io.fonts.add_font_from_file_ttf(str(fa_solid), 13.0, cfg_icons, icons_ranges)
    else:
        io.fonts.add_font_default()


# ---------------------------------------------------------------------------
# Layout helpers
# ---------------------------------------------------------------------------
def setup_neverlose_style() -> None:
    style = imgui.get_style()
    style.window_rounding = 8.0
    style.child_rounding = 6.0
    style.frame_rounding = 5.0
    style.popup_rounding = 6.0
    style.scrollbar_rounding = 4.0
    style.grab_rounding = 4.0
    style.tab_rounding = 4.0
    style.window_title_align = imgui.ImVec2(0.5, 0.5)
    style.window_padding = imgui.ImVec2(0, 0)
    style.frame_padding = imgui.ImVec2(8, 5)
    style.item_spacing = imgui.ImVec2(8, 8)
    style.item_inner_spacing = imgui.ImVec2(6, 4)
    style.window_border_size = 0.0
    style.child_border_size = 0.0
    style.popup_border_size = 0.0
    style.frame_border_size = 0.0

    colors = style.colors
    colors[imgui.Col_.text] = to_imcolor(NLColors.text).value
    colors[imgui.Col_.text_disabled] = to_imcolor(NLColors.text_disabled).value
    colors[imgui.Col_.window_bg] = to_imcolor(NLColors.window_bg).value
    colors[imgui.Col_.child_bg] = to_imcolor(NLColors.frame_inactive).value
    colors[imgui.Col_.popup_bg] = to_imcolor(NLColors.window_bg).value
    colors[imgui.Col_.border] = to_imcolor(NLColors.border).value
    colors[imgui.Col_.frame_bg] = to_imcolor(NLColors.frame_inactive).value
    colors[imgui.Col_.frame_bg_hovered] = to_imcolor(NLColors.frame_active).value
    colors[imgui.Col_.frame_bg_active] = to_imcolor(NLColors.frame_active, 1.3).value
    colors[imgui.Col_.title_bg] = to_imcolor(NLColors.window_bg).value
    colors[imgui.Col_.title_bg_active] = to_imcolor(NLColors.window_bg).value
    colors[imgui.Col_.check_mark] = to_imcolor(NLColors.accent).value
    colors[imgui.Col_.slider_grab] = to_imcolor(NLColors.accent).value
    colors[imgui.Col_.slider_grab_active] = to_imcolor(NLColors.accent, 1.2).value
    colors[imgui.Col_.button] = to_imcolor(NLColors.button).value
    colors[imgui.Col_.button_hovered] = to_imcolor(NLColors.button_hovered).value
    colors[imgui.Col_.button_active] = to_imcolor(NLColors.button_active).value
    colors[imgui.Col_.header] = to_imcolor(NLColors.frame_active).value
    colors[imgui.Col_.header_hovered] = to_imcolor(NLColors.frame_active, 1.3).value
    colors[imgui.Col_.header_active] = to_imcolor(NLColors.accent).value
    colors[imgui.Col_.tab] = to_imcolor(NLColors.frame_inactive).value
    colors[imgui.Col_.tab_hovered] = to_imcolor(NLColors.frame_active).value
    colors[imgui.Col_.tab_active] = to_imcolor(NLColors.accent).value
    colors[imgui.Col_.separator] = to_imcolor(NLColors.border).value


# ---------------------------------------------------------------------------
# Custom widgets inspired by neverlose-last/gui.cpp
# ---------------------------------------------------------------------------
def nl_tab(icon: str, label: str, selected: bool) -> bool:
    """Left sidebar tab with icon + label and animated selection background."""
    window = imgui.get_current_window()
    draw = window.draw_list
    pos = imgui.get_cursor_screen_pos()
    width = imgui.get_content_region_avail().x
    size = imgui.ImVec2(width, 34)
    bb = imgui.ImRect(pos, imgui.ImVec2(pos.x + size.x, pos.y + size.y))
    id_ = window.get_id(label)

    imgui.item_size(size, 0)
    if not imgui.item_add(bb, id_):
        return False

    hovered, held = imgui.button_behavior(bb, id_)
    pressed = hovered and imgui.is_mouse_released(0)

    anim = animate(f"tab_{label}", 1.0 if selected else 0.0)
    if anim > 0.001:
        draw.add_rect_filled(
            bb.min,
            bb.max,
            to_u32(NLColors.frame_active, 0.5 * anim),
            rounding=5,
        )

    icon_size = imgui.calc_text_size(icon)
    label_size = imgui.calc_text_size(label)
    center_y = bb.get_center().y

    icon_color = to_u32(NLColors.accent if selected else NLColors.text_disabled)
    text_color = to_u32(NLColors.text if selected else NLColors.text_disabled)

    draw.add_text(
        imgui.ImVec2(bb.min.x + 14, center_y - icon_size.y / 2),
        icon_color,
        icon,
    )
    draw.add_text(
        imgui.ImVec2(bb.min.x + 38, center_y - label_size.y / 2),
        text_color,
        label,
    )
    return pressed


def nl_subtab(label: str, selected: bool, index: int, total: int) -> bool:
    """Horizontal subtab with animated selection background."""
    window = imgui.get_current_window()
    draw = window.draw_list
    pos = imgui.get_cursor_screen_pos()
    avail = imgui.get_content_region_avail().x
    width = avail / max(total, 1)
    size = imgui.ImVec2(width, 36)
    bb = imgui.ImRect(pos, imgui.ImVec2(pos.x + size.x, pos.y + size.y))
    id_ = window.get_id(label)

    imgui.item_size(size, 0)
    if not imgui.item_add(bb, id_):
        return False

    hovered, held = imgui.button_behavior(bb, id_)
    pressed = hovered and imgui.is_mouse_released(0)

    anim = animate(f"subtab_{label}", 1.0 if selected else 0.0)
    if anim > 0.001:
        draw.add_rect_filled(
            bb.min,
            bb.max,
            to_u32(NLColors.frame_active, 0.8 * anim),
            rounding=4,
        )

    label_size = imgui.calc_text_size(label)
    center = bb.get_center()
    color = NLColors.text if selected else NLColors.text_disabled
    draw.add_text(
        imgui.ImVec2(center.x - label_size.x / 2, center.y - label_size.y / 2),
        to_u32(color),
        label,
    )
    return pressed


def begin_nl_group(name: str, size: imgui.ImVec2) -> bool:
    """Begin a group box with title and dark background."""
    window = imgui.get_current_window()
    pos = imgui.get_cursor_screen_pos()
    draw = window.draw_list

    # Reserve space for title
    title_height = 20
    imgui.dummy(imgui.ImVec2(0, title_height))

    # Draw group background and border
    bg_min = imgui.ImVec2(pos.x, pos.y + title_height - 4)
    bg_max = imgui.ImVec2(pos.x + size.x, pos.y + size.y)
    draw.add_rect_filled(bg_min, bg_max, to_u32(NLColors.group_box_bg), rounding=6)
    draw.add_rect(bg_min, bg_max, to_u32(NLColors.border), rounding=6)

    # Title
    draw.add_text(
        imgui.ImVec2(pos.x + 12, pos.y),
        to_u32(NLColors.text, 0.5),
        name,
    )

    # Inner child
    inner_pos = imgui.ImVec2(pos.x + 12, pos.y + title_height + 6)
    inner_size = imgui.ImVec2(size.x - 24, size.y - title_height - 12)
    imgui.set_cursor_screen_pos(inner_pos)
    return imgui.begin_child(f"{name}_inner", inner_size, border=False)


def end_nl_group() -> None:
    imgui.end_child()


def nl_toggle(label: str, value: bool) -> tuple[bool, bool]:
    """Pill-shaped toggle switch."""
    window = imgui.get_current_window()
    draw = window.draw_list
    pos = imgui.get_cursor_screen_pos()
    height = 18
    width = 36
    size = imgui.ImVec2(width, height)
    bb = imgui.ImRect(pos, imgui.ImVec2(pos.x + size.x, pos.y + size.y))
    id_ = window.get_id(label)

    imgui.item_size(size, 0)
    if not imgui.item_add(bb, id_):
        return False, value

    hovered, held = imgui.button_behavior(bb, id_)
    if hovered and imgui.is_mouse_released(0):
        value = not value

    anim = animate(f"toggle_{label}", 1.0 if value else 0.0)

    # Background track
    bg_color = to_u32(NLColors.frame_active if value else NLColors.frame_inactive)
    draw.add_rect_filled(bb.min, bb.max, bg_color, rounding=height / 2)

    # Thumb
    thumb_radius = height / 2 - 3
    thumb_x = bb.min.x + thumb_radius + 3 + anim * (width - 2 * (thumb_radius + 3))
    thumb_y = bb.get_center().y
    thumb_color = to_u32(NLColors.accent if value else NLColors.text_disabled)
    draw.add_circle_filled(imgui.ImVec2(thumb_x, thumb_y), thumb_radius, thumb_color)

    # Label to the right
    label_size = imgui.calc_text_size(label)
    draw.add_text(
        imgui.ImVec2(bb.max.x + 10, bb.get_center().y - label_size.y / 2),
        to_u32(NLColors.text),
        label,
    )

    return value != (not value), value


def nl_slider(label: str, value: float, min_v: float, max_v: float) -> tuple[bool, float]:
    """Custom slider with rounded track and accent grab."""
    window = imgui.get_current_window()
    draw = window.draw_list
    pos = imgui.get_cursor_screen_pos()
    width = imgui.get_content_region_avail().x - 80
    height = 6
    size = imgui.ImVec2(width, height + 12)
    bb = imgui.ImRect(pos, imgui.ImVec2(pos.x + size.x, pos.y + size.y))
    track_bb = imgui.ImRect(
        imgui.ImVec2(pos.x, pos.y + size.y - height - 3),
        imgui.ImVec2(pos.x + width, pos.y + size.y - 3),
    )
    id_ = window.get_id(label)

    imgui.item_size(size, 0)
    if not imgui.item_add(bb, id_):
        return False, value

    hovered, held = imgui.button_behavior(bb, id_)
    if held:
        ratio = (imgui.get_io().mouse_pos.x - track_bb.min.x) / max(track_bb.get_width(), 1.0)
        value = min_v + max(0.0, min(1.0, ratio)) * (max_v - min_v)

    t = (value - min_v) / max(max_v - min_v, 1e-6)
    draw.add_rect_filled(track_bb.min, track_bb.max, to_u32(NLColors.frame_inactive), rounding=height / 2)
    fill_max = imgui.ImVec2(track_bb.min.x + t * track_bb.get_width(), track_bb.max.y)
    draw.add_rect_filled(track_bb.min, fill_max, to_u32(NLColors.accent), rounding=height / 2)

    grab_x = track_bb.min.x + t * track_bb.get_width()
    grab_y = track_bb.get_center().y
    draw.add_circle_filled(imgui.ImVec2(grab_x, grab_y), 7, to_u32(NLColors.accent, 1.2))

    # Label and value
    label_size = imgui.calc_text_size(label)
    draw.add_text(
        imgui.ImVec2(pos.x, pos.y),
        to_u32(NLColors.text),
        label,
    )
    value_text = f"{value:.1f}"
    value_size = imgui.calc_text_size(value_text)
    draw.add_text(
        imgui.ImVec2(bb.max.x + 10, bb.get_center().y - value_size.y / 2),
        to_u32(NLColors.text_disabled),
        value_text,
    )

    return held, value


def nl_combo(label: str, current: int, items: list[str]) -> tuple[bool, int]:
    """Custom dropdown combo box."""
    window = imgui.get_current_window()
    draw = window.draw_list
    pos = imgui.get_cursor_screen_pos()
    width = imgui.get_content_region_avail().x
    height = 28
    size = imgui.ImVec2(width, height)
    bb = imgui.ImRect(pos, imgui.ImVec2(pos.x + size.x, pos.y + size.y))
    id_ = window.get_id(label)

    imgui.item_size(size, 0)
    if not imgui.item_add(bb, id_):
        return False, current

    hovered, held = imgui.button_behavior(bb, id_)
    if hovered and imgui.is_mouse_released(0):
        imgui.open_popup(label)

    bg_color = to_u32(NLColors.button_hovered if hovered else NLColors.button)
    draw.add_rect_filled(bb.min, bb.max, bg_color, rounding=5)
    draw.add_rect(bb.min, bb.max, to_u32(NLColors.border), rounding=5)

    # Label above
    label_size = imgui.calc_text_size(label)
    draw.add_text(
        imgui.ImVec2(pos.x, pos.y - label_size.y - 4),
        to_u32(NLColors.text, 0.7),
        label,
    )

    # Selected value
    text = items[current] if 0 <= current < len(items) else ""
    text_size = imgui.calc_text_size(text)
    draw.add_text(
        imgui.ImVec2(pos.x + 10, bb.get_center().y - text_size.y / 2),
        to_u32(NLColors.text),
        text,
    )

    # Dropdown arrow
    arrow = "\uf0d7"
    arrow_size = imgui.calc_text_size(arrow)
    draw.add_text(
        imgui.ImVec2(bb.max.x - arrow_size.x - 10, bb.get_center().y - arrow_size.y / 2),
        to_u32(NLColors.text_disabled),
        arrow,
    )

    # Popup
    changed = False
    imgui.set_next_window_pos(imgui.ImVec2(bb.min.x, bb.max.y + 4))
    imgui.set_next_window_size(imgui.ImVec2(bb.get_width(), 0))
    if imgui.begin_popup(label, imgui.WindowFlags_.no_title_bar | imgui.WindowFlags_.no_move):
        for i, item in enumerate(items):
            item_selected = i == current
            item_color = to_u32(NLColors.accent if item_selected else NLColors.text)
            if imgui.selectable(item, item_selected)[0]:
                current = i
                changed = True
            imgui.same_line()
        imgui.end_popup()

    return changed, current


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------
def draw_rage_page() -> None:
    subtabs = ["General", "Anti aim", "Subtab"]
    imgui.push_style_var(imgui.StyleVar_.item_spacing, imgui.ImVec2(0, 0))
    for i, name in enumerate(subtabs):
        if nl_subtab(name, state.rage_subtab == i, i, len(subtabs)):
            state.rage_subtab = i
        if i < len(subtabs) - 1:
            imgui.same_line()
    imgui.pop_style_var()

    imgui.dummy(imgui.ImVec2(0, 12))

    col_width = (imgui.get_content_region_avail().x - 16) / 2
    row_height = 260

    # Left column
    imgui.begin_group()
    if begin_nl_group("MAIN", imgui.ImVec2(col_width, row_height)):
        _, state.enabled = nl_toggle("Enabled", state.enabled)
        _, state.silent_aim = nl_toggle("Silent Aim", state.silent_aim)
        _, state.auto_fire = nl_toggle("Automatic Fire", state.auto_fire)
        _, state.aim_through_walls = nl_toggle("Aim Through Walls", state.aim_through_walls)
        end_nl_group()
    imgui.end_group()

    imgui.same_line()

    # Right column
    imgui.begin_group()
    if begin_nl_group("SELECTION", imgui.ImVec2(col_width, row_height)):
        changed, state.target_mode = nl_combo(
            "Target", state.target_mode, ["Highest Damage", "Automatic", "Lowest Damage"]
        )
        changed, state.hitbox = nl_combo(
            "Hitbox", state.hitbox, ["Head", "Body", "Arms", "Legs"]
        )
        _, state.min_damage = nl_slider("Min Damage", state.min_damage, 0, 100)
        _, state.hit_chance = nl_slider("Hit Chance", state.hit_chance, 0, 100)
        end_nl_group()
    imgui.end_group()

    imgui.dummy(imgui.ImVec2(0, 12))

    if begin_nl_group("OTHER", imgui.ImVec2(col_width * 2 + 16, 140)):
        _, state.remove_recoil = nl_toggle("Remove Recoil", state.remove_recoil)
        imgui.same_line()
        imgui.dummy(imgui.ImVec2(40, 0))
        imgui.same_line()
        _, state.remove_spread = nl_toggle("Remove Spread", state.remove_spread)
        end_nl_group()


def draw_legit_page() -> None:
    imgui.text("Legitbot settings")
    imgui.separator()
    if begin_nl_group("AIM ASSIST", imgui.ImVec2(300, 200)):
        _, state.enabled = nl_toggle("Enabled", state.enabled)
        _, state.smooth = nl_slider("Smooth", state.smooth, 1, 20)
        _, state.fov = nl_slider("FOV", state.fov, 0, 260)
        end_nl_group()


def draw_visuals_page() -> None:
    if begin_nl_group("ESP", imgui.ImVec2(300, 220)):
        _, state.show_boxes = nl_toggle("Boxes", state.show_boxes)
        _, state.show_fov = nl_toggle("FOV Circle", state.show_fov)
        _, state.show_names = nl_toggle("Names", state.show_names)
        _, state.show_health = nl_toggle("Health", state.show_health)
        _, state.chams = nl_toggle("Chams", state.chams)
        end_nl_group()


def draw_misc_page() -> None:
    col_width = (imgui.get_content_region_avail().x - 16) / 2
    if begin_nl_group("CONFIG", imgui.ImVec2(col_width, 180)):
        if imgui.button("Save Config", imgui.ImVec2(120, 28)):
            state.notify("Config", "Configuration saved")
        imgui.same_line()
        if imgui.button("Load Config", imgui.ImVec2(120, 28)):
            state.notify("Config", "Configuration loaded")
        if imgui.button("Open Config Menu", imgui.ImVec2(160, 28)):
            state.show_config_menu = True
        end_nl_group()

    imgui.same_line()

    if begin_nl_group("PROFILE", imgui.ImVec2(col_width, 180)):
        imgui.text("User: Player")
        imgui.text("Expires: Lifetime")
        if imgui.button("Open Profile", imgui.ImVec2(120, 28)):
            state.show_profile_menu = True
        end_nl_group()


def draw_gamepad_page() -> None:
    col_width = (imgui.get_content_region_avail().x - 16) / 2

    if begin_nl_group("GAMEPAD INPUT", imgui.ImVec2(col_width, 240)):
        _, state.gamepad_enabled = nl_toggle("Enable Gamepad Aim", state.gamepad_enabled)

        changed, state.gamepad_mode = nl_combo(
            "Output Mode",
            state.gamepad_mode,
            ["ViGEmBus (Windows)", "uinput (Linux)"],
        )
        if changed:
            state.notify(
                "Gamepad",
                "Mode changed: restart required to apply",
            )

        changed, state.gamepad_aim_button = nl_combo(
            "Aim Button",
            state.gamepad_aim_button,
            [
                "A",
                "B",
                "X",
                "Y",
                "LB",
                "RB",
                "LT",
                "RT",
                "LS",
                "RS",
                "Back",
                "Start",
            ],
        )
        if changed:
            state.notify("Gamepad", f"Aim button set to {['A', 'B', 'X', 'Y', 'LB', 'RB', 'LT', 'RT', 'LS', 'RS', 'Back', 'Start'][state.gamepad_aim_button]}")

        imgui.text_colored(
            to_imcolor(NLColors.text_disabled).value,
            "Hold the selected button to activate aim-assist.",
        )
        end_nl_group()

    imgui.same_line()

    if begin_nl_group("STICK SETTINGS", imgui.ImVec2(col_width, 240)):
        _, state.gamepad_sensitivity = nl_slider(
            "Right Stick Sensitivity", state.gamepad_sensitivity, 0.1, 5.0
        )
        _, state.gamepad_deadzone = nl_slider(
            "Right Stick Deadzone", state.gamepad_deadzone, 0.0, 0.5
        )
        _, state.gamepad_trigger_threshold = nl_slider(
            "Trigger Threshold", state.gamepad_trigger_threshold, 0.0, 1.0
        )
        end_nl_group()

    imgui.dummy(imgui.ImVec2(0, 12))

    if begin_nl_group("DEVICE STATUS", imgui.ImVec2(col_width * 2 + 16, 120)):
        imgui.text("Detected gamepads:")
        imgui.text_colored(to_imcolor(NLColors.accent).value, "0 connected")
        imgui.text_colored(
            to_imcolor(NLColors.text_disabled).value,
            "Plug in a controller and restart to use physical button input.",
        )
        end_nl_group()


# ---------------------------------------------------------------------------
# Overlay windows
# ---------------------------------------------------------------------------
def draw_watermark() -> None:
    viewport = imgui.get_main_viewport()
    pos = imgui.ImVec2(viewport.work_pos.x + viewport.work_size.x - 230, viewport.work_pos.y + 14)
    imgui.set_next_window_pos(pos, imgui.Cond_.always)
    imgui.set_next_window_bg_alpha(0.25)
    flags = (
        imgui.WindowFlags_.no_title_bar
        | imgui.WindowFlags_.no_resize
        | imgui.WindowFlags_.no_move
        | imgui.WindowFlags_.no_scrollbar
        | imgui.WindowFlags_.no_saved_settings
        | imgui.WindowFlags_.always_auto_resize
    )
    if imgui.begin("Watermark", None, flags):
        imgui.text_colored(to_imcolor(NLColors.accent).value, "AI Vision Controller")
        imgui.same_line()
        imgui.text("| FPS: 144 | Ping: 32ms")
        imgui.end()


def draw_notifications() -> None:
    now = time.time()
    state.notifications = [n for n in state.notifications if now - n["created"] < n["duration"]]

    viewport = imgui.get_main_viewport()
    y_offset = 70
    for note in reversed(state.notifications):
        pos = imgui.ImVec2(
            viewport.work_pos.x + viewport.work_size.x - 280,
            viewport.work_pos.y + y_offset,
        )
        imgui.set_next_window_pos(pos, imgui.Cond_.always)
        imgui.set_next_window_bg_alpha(0.9)
        flags = (
            imgui.WindowFlags_.no_title_bar
            | imgui.WindowFlags_.no_resize
            | imgui.WindowFlags_.no_move
            | imgui.WindowFlags_.no_scrollbar
            | imgui.WindowFlags_.no_saved_settings
            | imgui.WindowFlags_.always_auto_resize
        )
        if imgui.begin(f"##notif_{id(note)}", None, flags):
            imgui.text_colored(to_imcolor(NLColors.accent).value, note["title"])
            imgui.text(note["content"])
            imgui.end()
        y_offset += 75


def draw_config_popup() -> None:
    if not state.show_config_menu:
        return
    viewport = imgui.get_main_viewport()
    center = imgui.ImVec2(
        viewport.work_pos.x + viewport.work_size.x / 2,
        viewport.work_pos.y + viewport.work_size.y / 2,
    )
    imgui.set_next_window_pos(center, imgui.Cond_.appearing, pivot=imgui.ImVec2(0.5, 0.5))
    imgui.set_next_window_size(imgui.ImVec2(400, 300))
    if imgui.begin_popup_modal(
        "Config Manager",
        None,
        imgui.WindowFlags_.always_auto_resize | imgui.WindowFlags_.no_resize,
    ):
        imgui.text("Saved Configurations")
        imgui.separator()
        configs = ["Default", "Rage", "Legit", "Stream"]
        for cfg_name in configs:
            if imgui.selectable(cfg_name, cfg_name == state.config_name)[0]:
                state.config_name = cfg_name
        imgui.separator()
        if imgui.button("Close", imgui.ImVec2(80, 26)):
            imgui.close_current_popup()
            state.show_config_menu = False
        imgui.end_popup()
    else:
        state.show_config_menu = False


# ---------------------------------------------------------------------------
# Main window
# ---------------------------------------------------------------------------
def draw_main_window() -> None:
    viewport = imgui.get_main_viewport()
    imgui.set_next_window_pos(viewport.work_pos, imgui.Cond_.first_use_ever)
    imgui.set_next_window_size(imgui.ImVec2(900, 650), imgui.Cond_.first_use_ever)

    flags = (
        imgui.WindowFlags_.no_title_bar
        | imgui.WindowFlags_.no_resize
        | imgui.WindowFlags_.no_move
        | imgui.WindowFlags_.no_collapse
        | imgui.WindowFlags_.no_scrollbar
        | imgui.WindowFlags_.no_saved_settings
    )

    if imgui.begin("AI Vision Controller", None, flags):
        window_pos = imgui.get_window_pos()
        window_size = imgui.get_window_size()
        draw = imgui.get_window_draw_list()

        # Sidebar
        sidebar_width = 170
        sidebar_min = window_pos
        sidebar_max = imgui.ImVec2(window_pos.x + sidebar_width, window_pos.y + window_size.y)
        draw.add_rect_filled(sidebar_min, sidebar_max, to_u32(NLColors.frame_inactive))
        draw.add_rect(
            imgui.ImVec2(sidebar_max.x - 1, sidebar_min.y),
            sidebar_max,
            to_u32(NLColors.border),
        )

        # Logo
        imgui.set_cursor_screen_pos(imgui.ImVec2(window_pos.x + 18, window_pos.y + 18))
        imgui.push_font(None)  # Use default/bold if loaded
        imgui.text_colored(to_imcolor(NLColors.accent).value, "AI Vision")
        imgui.same_line()
        imgui.text("Controller")
        imgui.pop_font()

        # Tabs
        imgui.set_cursor_screen_pos(imgui.ImVec2(window_pos.x + 8, window_pos.y + 60))
        imgui.begin_group()
        for i, (icon, label) in enumerate(state.tabs):
            if nl_tab(icon, label, state.page == i):
                state.page = i
            if i < len(state.tabs) - 1:
                imgui.dummy(imgui.ImVec2(0, 2))
        imgui.end_group()

        # Content area
        content_x = window_pos.x + sidebar_width + 4
        content_y = window_pos.y + 8
        imgui.set_cursor_screen_pos(imgui.ImVec2(content_x, content_y))
        content_width = window_size.x - sidebar_width - 16
        content_height = window_size.y - 16
        if imgui.begin_child(
            "content",
            imgui.ImVec2(content_width, content_height),
            border=False,
            flags=imgui.WindowFlags_.no_scrollbar,
        ):
            if state.page == 0:
                draw_rage_page()
            elif state.page == 1:
                draw_legit_page()
            elif state.page == 4:
                draw_visuals_page()
            elif state.page == 5:
                draw_misc_page()
            elif state.page == 6:
                draw_gamepad_page()
            else:
                imgui.text("Page under construction")
            imgui.end_child()

        imgui.end()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def main() -> None:
    if not glfw.init():
        raise RuntimeError("Failed to initialize GLFW")

    glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR, 3)
    glfw.window_hint(glfw.CONTEXT_VERSION_MINOR, 3)
    glfw.window_hint(glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE)
    glfw.window_hint(glfw.OPENGL_FORWARD_COMPAT, gl.TRUE)

    window = glfw.create_window(960, 680, "AI Vision Controller - Neverlose Style", None, None)
    if not window:
        glfw.terminate()
        raise RuntimeError("Failed to create GLFW window")

    glfw.make_context_current(window)
    glfw.swap_interval(1)

    imgui.create_context()
    load_fonts()
    setup_neverlose_style()

    renderer = GlfwRenderer(window)

    while not glfw.window_should_close(window):
        glfw.poll_events()
        renderer.process_inputs()

        imgui.new_frame()

        draw_main_window()
        draw_watermark()
        draw_notifications()
        draw_config_popup()

        gl.glClearColor(0.0, 0.0, 0.0, 1.0)
        gl.glClear(gl.GL_COLOR_BUFFER_BIT)

        imgui.render()
        renderer.render(imgui.get_draw_data())
        glfw.swap_buffers(window)

    renderer.shutdown()
    glfw.terminate()


if __name__ == "__main__":
    main()
