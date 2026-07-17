"""Minimal Dear ImGui demo in the style of NeverLose UI.

Run:
    python examples/imgui_demo.py

Note: Requires a desktop environment. On headless servers it will fail to
open a window, but the code is fully runnable on Windows/Linux/macOS desktops.
"""

from __future__ import annotations

import time

import OpenGL.GL as gl
from imgui_bundle import imgui
from imgui_bundle.python_backends.glfw_backend import GlfwRenderer
import glfw


# ---------------------------------------------------------------------------
# Theme: dark "NeverLose" style
# ---------------------------------------------------------------------------
def setup_neverlose_theme() -> None:
    io = imgui.get_io()
    io.config_flags |= imgui.ConfigFlags_.nav_enable_keyboard

    style = imgui.get_style()
    style.window_rounding = 4.0
    style.child_rounding = 4.0
    style.frame_rounding = 4.0
    style.popup_rounding = 4.0
    style.scrollbar_rounding = 4.0
    style.grab_rounding = 4.0
    style.tab_rounding = 4.0
    style.window_title_align = imgui.ImVec2(0.5, 0.5)
    style.window_padding = imgui.ImVec2(12, 12)
    style.frame_padding = imgui.ImVec2(8, 4)
    style.item_spacing = imgui.ImVec2(8, 6)

    # Dark background with accent blue
    colors = style.colors
    dark = imgui.ImColor.hsv(0.0, 0.0, 0.08)
    panel = imgui.ImColor.hsv(0.0, 0.0, 0.12)
    accent = imgui.ImColor.hsv(0.58, 0.8, 0.9)
    white = imgui.ImColor.hsv(0.0, 0.0, 0.9)
    gray = imgui.ImColor.hsv(0.0, 0.0, 0.5)

    colors[imgui.Col_.text] = white.value
    colors[imgui.Col_.text_disabled] = gray.value
    colors[imgui.Col_.window_bg] = dark.value
    colors[imgui.Col_.child_bg] = panel.value
    colors[imgui.Col_.popup_bg] = dark.value
    colors[imgui.Col_.border] = imgui.ImColor.hsv(0.0, 0.0, 0.2).value
    colors[imgui.Col_.frame_bg] = panel.value
    colors[imgui.Col_.frame_bg_hovered] = imgui.ImColor.hsv(0.58, 0.4, 0.2).value
    colors[imgui.Col_.frame_bg_active] = accent.value
    colors[imgui.Col_.title_bg] = dark.value
    colors[imgui.Col_.title_bg_active] = dark.value
    colors[imgui.Col_.title_bg_collapsed] = dark.value
    colors[imgui.Col_.check_mark] = accent.value
    colors[imgui.Col_.slider_grab] = accent.value
    colors[imgui.Col_.slider_grab_active] = accent.value
    colors[imgui.Col_.button] = panel.value
    colors[imgui.Col_.button_hovered] = imgui.ImColor.hsv(0.58, 0.5, 0.3).value
    colors[imgui.Col_.button_active] = accent.value
    colors[imgui.Col_.header] = panel.value
    colors[imgui.Col_.header_hovered] = imgui.ImColor.hsv(0.58, 0.5, 0.3).value
    colors[imgui.Col_.header_active] = accent.value
    colors[imgui.Col_.tab] = panel.value
    colors[imgui.Col_.tab_hovered] = imgui.ImColor.hsv(0.58, 0.5, 0.3).value
    colors[imgui.Col_.tab_active] = accent.value


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------
class DemoState:
    def __init__(self) -> None:
        self.enabled = False
        self.silent_aim = False
        self.fov = 100.0
        self.smooth = 5.0
        self.hitbox = 0
        self.target_mode = 0
        self.show_boxes = True
        self.show_fov = True
        self.menu_key = "Insert"
        self.notifications: list[dict] = []
        self.last_notify = 0.0


state = DemoState()


def notify(title: str, content: str, duration: float = 3.0) -> None:
    now = time.time()
    state.notifications.append(
        {
            "title": title,
            "content": content,
            "created": now,
            "duration": duration,
        }
    )


# ---------------------------------------------------------------------------
# Widget helpers mimicking NeverLose API
# ---------------------------------------------------------------------------
def nl_section(name: str) -> None:
    imgui.text(name)
    imgui.separator()


def nl_toggle(label: str, value: bool) -> bool:
    changed, value = imgui.checkbox(label, value)
    return changed, value


def nl_slider(label: str, value: float, min_v: float, max_v: float) -> tuple[bool, float]:
    changed, value = imgui.slider_float(label, value, min_v, max_v, "%.1f")
    return changed, value


def nl_combo(label: str, current: int, items: list[str]) -> tuple[bool, int]:
    changed, current = imgui.combo(label, current, items)
    return changed, current


# ---------------------------------------------------------------------------
# UI panels
# ---------------------------------------------------------------------------
def draw_aimbot_tab() -> None:
    if imgui.begin_tab_item("AIMBOT")[0]:
        if imgui.begin_child("aimbot_left", imgui.ImVec2(0, 0), border=True):
            nl_section("MAIN")
            changed, state.enabled = nl_toggle("Enabled", state.enabled)
            if changed:
                notify("Aimbot", f"Enabled: {state.enabled}")
            _, state.silent_aim = nl_toggle("Silent Aim", state.silent_aim)
            _, state.fov = nl_slider("Field of View", state.fov, 0, 260)
            _, state.smooth = nl_slider("Smooth", state.smooth, 1, 20)

            nl_section("SELECTION")
            _, state.target_mode = nl_combo(
                "Target", state.target_mode, ["Highest Damage", "Automatic", "Lowest Damage"]
            )
            _, state.hitbox = nl_combo(
                "Hitbox", state.hitbox, ["Head", "Body", "Arms", "Legs"]
            )
            imgui.end_child()
        imgui.end_tab_item()


def draw_visuals_tab() -> None:
    if imgui.begin_tab_item("VISUALS")[0]:
        nl_section("ESP")
        _, state.show_boxes = nl_toggle("Boxes", state.show_boxes)
        _, state.show_fov = nl_toggle("FOV Circle", state.show_fov)
        imgui.end_tab_item()


def draw_config_tab() -> None:
    if imgui.begin_tab_item("CONFIG")[0]:
        nl_section("MENU")
        imgui.text(f"Menu key: {state.menu_key}")
        if imgui.button("Save Config", imgui.ImVec2(120, 28)):
            notify("Config", "Configuration saved")
        imgui.same_line()
        if imgui.button("Load Config", imgui.ImVec2(120, 28)):
            notify("Config", "Configuration loaded")
        imgui.end_tab_item()


def draw_watermark() -> None:
    viewport = imgui.get_main_viewport()
    pos = imgui.ImVec2(viewport.work_pos.x + viewport.work_size.x - 220, viewport.work_pos.y + 10)
    imgui.set_next_window_pos(pos, imgui.Cond_.always)
    imgui.set_next_window_bg_alpha(0.35)
    flags = (
        imgui.WindowFlags_.no_title_bar
        | imgui.WindowFlags_.no_resize
        | imgui.WindowFlags_.no_move
        | imgui.WindowFlags_.no_scrollbar
        | imgui.WindowFlags_.no_saved_settings
    )
    imgui.begin("Watermark", None, flags)
    imgui.text("AI Vision Controller")
    imgui.text_colored(imgui.ImColor.hsv(0.58, 0.8, 0.9).value, "FPS: 144")
    imgui.end()


def draw_notifications() -> None:
    now = time.time()
    state.notifications = [n for n in state.notifications if now - n["created"] < n["duration"]]

    viewport = imgui.get_main_viewport()
    y_offset = 80
    for note in reversed(state.notifications):
        pos = imgui.ImVec2(
            viewport.work_pos.x + viewport.work_size.x - 260,
            viewport.work_pos.y + y_offset,
        )
        imgui.set_next_window_pos(pos, imgui.Cond_.always)
        imgui.set_next_window_bg_alpha(0.85)
        flags = (
            imgui.WindowFlags_.no_title_bar
            | imgui.WindowFlags_.no_resize
            | imgui.WindowFlags_.no_move
            | imgui.WindowFlags_.no_scrollbar
            | imgui.WindowFlags_.no_saved_settings
            | imgui.WindowFlags_.always_auto_resize
        )
        if imgui.begin(f"##notif_{id(note)}", None, flags):
            imgui.text_colored(
                imgui.ImColor.hsv(0.58, 0.8, 0.9).value, note["title"]
            )
            imgui.text(note["content"])
            imgui.end()
        y_offset += 70


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------
def main() -> None:
    if not glfw.init():
        raise RuntimeError("Failed to initialize GLFW")

    glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR, 3)
    glfw.window_hint(glfw.CONTEXT_VERSION_MINOR, 3)
    glfw.window_hint(glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE)
    glfw.window_hint(glfw.OPENGL_FORWARD_COMPAT, gl.TRUE)

    window = glfw.create_window(900, 650, "AI Vision Controller - ImGui Demo", None, None)
    if not window:
        glfw.terminate()
        raise RuntimeError("Failed to create GLFW window")

    glfw.make_context_current(window)
    glfw.swap_interval(1)

    imgui.create_context()
    setup_neverlose_theme()

    renderer = GlfwRenderer(window)

    while not glfw.window_should_close(window):
        glfw.poll_events()
        renderer.process_inputs()

        imgui.new_frame()

        # Main menu window
        imgui.set_next_window_size(imgui.ImVec2(900, 650), imgui.Cond_.first_use_ever)
        imgui.set_next_window_pos(imgui.ImVec2(0, 0), imgui.Cond_.first_use_ever)
        if imgui.begin(
            "AI Vision Controller",
            None,
            imgui.WindowFlags_.menu_bar | imgui.WindowFlags_.no_collapse,
        ):
            if imgui.begin_menu_bar():
                if imgui.begin_menu("File"):
                    if imgui.menu_item("Exit")[0]:
                        glfw.set_window_should_close(window, True)
                    imgui.end_menu()
                imgui.end_menu_bar()

            if imgui.begin_tab_bar("MainTabs"):
                draw_aimbot_tab()
                draw_visuals_tab()
                draw_config_tab()
                imgui.end_tab_bar()

            imgui.end()

        draw_watermark()
        draw_notifications()

        gl.glClearColor(0.0, 0.0, 0.0, 1.0)
        gl.glClear(gl.GL_COLOR_BUFFER_BIT)

        imgui.render()
        renderer.render(imgui.get_draw_data())
        glfw.swap_buffers(window)

    renderer.shutdown()
    glfw.terminate()


if __name__ == "__main__":
    main()
