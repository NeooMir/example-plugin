#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import sys
import os
import json
import socket
from typing import Optional, Dict, Any, List

import gi
gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
from gi.repository import Gtk, Adw, GLib, Gio


class NeoMirIpcClient:
    """Unix-socket IPC client for communicating with the Pole / NeoMir IDE."""

    def __init__(self):
        self.plugin_id = os.environ.get("POLE_PLUGIN_ID", "example")
        self.sock_path = os.environ.get("NEOMIR_SOCKET") or os.environ.get("POLE_SOCKET")
        if not self.sock_path:
            xdg = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
            self.sock_path = os.path.join(xdg, "neomir.sock")

    def is_connected(self) -> bool:
        return bool(self.sock_path and os.path.exists(self.sock_path))

    def send_command(self, payload: Any) -> Optional[Dict[str, Any]]:
        if not self.is_connected():
            return None

        try:
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            s.settimeout(1.0)
            s.connect(self.sock_path)

            data = json.dumps({"cmd": payload} if isinstance(payload, str) else payload)
            s.sendall((data + "\n").encode("utf-8"))
            resp_bytes = s.recv(8192)
            s.close()

            if resp_bytes:
                line = resp_bytes.decode("utf-8").strip()
                try:
                    return json.loads(line)
                except json.JSONDecodeError:
                    return {"raw_response": line}
        except Exception as e:
            print(f"[ExamplePlugin] Socket communication error: {e}", file=sys.stderr)

        return None

    def move_up(self):
        return self.send_command("up")

    def move_down(self):
        return self.send_command("down")

    def move_left(self):
        return self.send_command("left")

    def move_right(self):
        return self.send_command("right")

    def paint(self):
        return self.send_command("paint")

    def reset(self):
        return self.send_command("reset")

    def step_back(self):
        return self.send_command("step_back")

    def get_state(self):
        return self.send_command("get_state")

    def print_to_console(self, text: str):
        return self.send_command({"cmd": "console_print", "text": text})

    def register_keybinding(
        self,
        binding_id: str,
        shortcut: str,
        title: str,
        snippet: Optional[str] = None,
        python_snippet: Optional[str] = None,
        ide_command: Optional[str] = None,
        emit_event: bool = True,
    ):
        payload: Dict[str, Any] = {
            "cmd": "register_keybinding",
            "plugin_id": self.plugin_id,
            "id": binding_id,
            "title": title,
            "shortcut": shortcut,
            "emit_event": emit_event,
        }
        if snippet is not None:
            payload["snippet"] = snippet
        if python_snippet is not None:
            payload["python_snippet"] = python_snippet
        if ide_command is not None:
            payload["ide_command"] = ide_command
        return self.send_command(payload)

    def poll_keybinding_events(self) -> List[Dict[str, Any]]:
        resp = self.send_command({
            "cmd": "poll_keybinding_events",
            "plugin_id": self.plugin_id,
        })
        if resp and isinstance(resp.get("events"), list):
            return resp["events"]
        return []


class ExamplePluginWindow(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Example Python Plugin")
        self.set_default_size(480, 620)
        self.ipc = NeoMirIpcClient()

        main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.set_content(main_box)

        header = Adw.HeaderBar()
        self.title_widget = Adw.WindowTitle(
            title="Example Plugin",
            subtitle="Connecting to Pole IPC..."
        )
        header.set_title_widget(self.title_widget)

        btn_refresh = Gtk.Button.new_from_icon_name("view-refresh-symbolic")
        btn_refresh.set_tooltip_text("Update Robot state")
        btn_refresh.connect("clicked", lambda _: self.update_state_from_neomir())
        header.pack_end(btn_refresh)
        main_box.append(header)

        pref_page = Adw.PreferencesPage()
        main_box.append(pref_page)

        # Group 1: Robot State
        group_status = Adw.PreferencesGroup()
        group_status.set_title("Robot Actor State")
        group_status.set_description("Telemetry retrieved from the Pole window via Unix IPC socket.")
        pref_page.add(group_status)

        self.row_coords = Adw.ActionRow()
        self.row_coords.set_title("Robot Position (X, Y)")
        self.row_coords.set_subtitle("Unknown")
        self.row_coords.add_prefix(Gtk.Image.new_from_icon_name("find-location-symbolic"))
        group_status.add(self.row_coords)

        self.row_cell = Adw.ActionRow()
        self.row_cell.set_title("Current Cell")
        self.row_cell.set_subtitle("Unknown")
        self.row_cell.add_prefix(Gtk.Image.new_from_icon_name("format-text-color-symbolic"))
        group_status.add(self.row_cell)

        # Group 2: Remote Robot Control
        group_ctrl = Adw.PreferencesGroup()
        group_ctrl.set_title("Remote Robot Control")
        group_ctrl.set_description("Send direct movement and painting commands to Pole.")
        pref_page.add(group_ctrl)

        row_dpad = Adw.ActionRow()
        row_dpad.set_title("Movement buttons")
        dpad_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        dpad_box.set_valign(Gtk.Align.Center)

        for icon, tip, direction in [
            ("go-up-symbolic", "Up", "up"),
            ("go-down-symbolic", "Down", "down"),
            ("go-previous-symbolic", "Left", "left"),
            ("go-next-symbolic", "Right", "right"),
        ]:
            btn = Gtk.Button.new_from_icon_name(icon)
            btn.set_tooltip_text(tip)
            btn.connect("clicked", lambda _, d=direction: self.action_move(d))
            dpad_box.append(btn)

        btn_paint = Gtk.Button.new_from_icon_name("color-select-symbolic")
        btn_paint.set_tooltip_text("Paint Cell")
        btn_paint.connect("clicked", lambda _: self.action_paint())
        dpad_box.append(btn_paint)

        row_dpad.add_suffix(dpad_box)
        group_ctrl.add(row_dpad)

        # Group 3: Plugin Keybindings
        group_kb = Adw.PreferencesGroup()
        group_kb.set_title("Plugin Keybindings (IPC)")
        group_kb.set_description("Register shortcuts dynamically in Pole and react to key presses.")
        pref_page.add(group_kb)

        self.row_kb_event = Adw.ActionRow()
        self.row_kb_event.set_title("Last Triggered Keybinding")
        self.row_kb_event.set_subtitle("Waiting for Ctrl+Shift+Z or dynamic shortcut...")
        btn_reg_kb = Gtk.Button.new_with_label("Register Ctrl+Shift+P")
        btn_reg_kb.set_valign(Gtk.Align.Center)
        btn_reg_kb.connect("clicked", lambda _: self.register_dynamic_shortcut())
        self.row_kb_event.add_suffix(btn_reg_kb)
        group_kb.add(self.row_kb_event)

        # Group 4: Console
        group_console = Adw.PreferencesGroup()
        group_console.set_title("Pole Console")
        group_console.set_description("Send messages directly to the Pole output console.")
        pref_page.add(group_console)

        row_msg = Adw.EntryRow()
        row_msg.set_title("Text to output in the console:")
        row_msg.set_text("Hello from the Python example plugin!")
        self.entry_msg = row_msg

        btn_send_msg = Gtk.Button.new_with_label("Print")
        btn_send_msg.add_css_class("suggested-action")
        btn_send_msg.set_valign(Gtk.Align.Center)
        btn_send_msg.connect("clicked", lambda _: self.send_console_message())
        row_msg.add_suffix(btn_send_msg)
        group_console.add(row_msg)

        GLib.timeout_add(300, self.on_timer_tick)
        self.update_state_from_neomir()

    def on_timer_tick(self) -> bool:
        self.update_state_from_neomir()
        self.poll_keybinding_events()
        return True

    def register_dynamic_shortcut(self):
        resp = self.ipc.register_keybinding(
            binding_id="example_paint_step",
            shortcut="Ctrl+Shift+P",
            title="Paint & Step Right (Plugin)",
            snippet="закрасить\nвправо\n$CURSOR",
            python_snippet="robot.paint()\nrobot.right()\n$CURSOR",
            emit_event=True,
        )
        if resp and resp.get("status") == "ok":
            self.row_kb_event.set_subtitle(f"Registered: {resp.get('shortcut', 'Ctrl + Shift + P')}")
        else:
            self.row_kb_event.set_subtitle("Failed to register shortcut (Pole not connected)")

    def poll_keybinding_events(self):
        for ev in self.ipc.poll_keybinding_events():
            bid = ev.get("id", "?")
            sc = ev.get("shortcut", "")
            self.row_kb_event.set_subtitle(f"Triggered '{bid}' ({sc})")
            self.ipc.print_to_console(f"[ExamplePlugin] Keybinding '{bid}' triggered ({sc})\n")

    def update_state_from_neomir(self):
        if not self.ipc.is_connected():
            self.title_widget.set_subtitle("Socket not found (start Pole)")
            self.row_coords.set_subtitle("Socket not connected")
            self.row_cell.set_subtitle("—")
            return

        resp = self.ipc.get_state()
        if not resp:
            self.title_widget.set_subtitle("No response from socket")
            return

        x = resp.get("x", "?")
        y = resp.get("y", "?")
        painted = resp.get("is_painted", False)
        crashed = resp.get("crashed", False)

        status_text = f"X: {x} | Y: {y}"
        if crashed:
            status_text += " (Robot crashed!)"

        self.title_widget.set_subtitle(f"Connected to Pole | {status_text}")
        self.row_coords.set_subtitle(f"Column {x}, Row {y}")
        self.row_cell.set_subtitle("Painted" if painted else "Clean")

    def action_move(self, direction: str):
        if direction == "up":
            self.ipc.move_up()
        elif direction == "down":
            self.ipc.move_down()
        elif direction == "left":
            self.ipc.move_left()
        elif direction == "right":
            self.ipc.move_right()
        self.update_state_from_neomir()

    def action_paint(self):
        self.ipc.paint()
        self.update_state_from_neomir()

    def send_console_message(self):
        text = self.entry_msg.get_text().strip()
        if text:
            self.ipc.print_to_console(f"[ExamplePlugin] {text}\n")


class ExamplePluginApp(Adw.Application):
    def __init__(self):
        super().__init__(
            application_id="io.github.neomir.plugin.example",
            flags=Gio.ApplicationFlags.NON_UNIQUE
        )

    def do_activate(self):
        win = self.props.active_window
        if not win:
            win = ExamplePluginWindow(self)
        win.present()


def main():
    app = ExamplePluginApp()
    return app.run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
