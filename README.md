# Pole / NeoMir Python Plugin Guide (`example-plugin`)

Official template and documentation for developing **Python** plugins (with optional GTK4 + Libadwaita UI and custom keybindings) for the **Pole** educational IDE.

Related repositories:
- **Pole IDE & Plugin Guide**: https://github.com/NeooMir/Pole
- **Official Python SDK (`neoomir-pypole`)**: https://github.com/NeooMir/PyPole
- **Official Rust Example Plugin**: https://github.com/NeooMir/rust-example-plugin

---

## 1. Directory Structure

Each plugin is placed in its own folder under `~/.local/share/neomir/plugins/<id>/` (or `/usr/share/neomir/plugins/<id>/`) or packaged as a `.plug` bundle:

```text
example-plugin/
├── meson.build               # Builds the .plug archive and installs assets
├── README.md                 # Plugin developer documentation
└── example/
    ├── plugin.json           # Plugin manifest & declarative keybindings
    └── example_plugin.py     # Executable GTK4/Libadwaita + IPC client script
```

---

## 2. Manifest (`plugin.json`) & Declarative Keybindings

```json
{
  "id": "example",
  "name": "Example Python Plugin",
  "version": "1.1.0",
  "author": "NeoMir Team",
  "description": "Boilerplate for creating Python plugins with GTK4/Libadwaita UI, IPC bridge, and custom keybindings.",
  "enabled": false,
  "entry": "example_plugin.py",
  "keybindings": [
    {
      "id": "example_zigzag",
      "title": "Insert Zigzag Pattern",
      "shortcut": "Ctrl+Shift+Z",
      "snippet": "нц 3 раз\n  вправо\n  вниз\n  закрасить\nкц\n$CURSOR",
      "python_snippet": "for _ in range(3):\n    right()\n    down()\n    paint()\n$CURSOR",
      "emit_event": true
    }
  ]
}
```

### Supported Keybinding Fields

- `id`: Unique binding ID within the plugin.
- `title`: Displayed in **Settings → Shortcuts** and the editor's **Insert** menu.
- `shortcut`: Shortcut string (e.g., `"Ctrl+Shift+Z"`, `"F9"`). Users can override it in **Settings → Shortcuts**.
- `snippet`: Text inserted in KuMir mode (`$CURSOR` sets cursor position; auto-indentation is preserved).
- `python_snippet`: Text inserted in Python / Jupyter mode.
- `console_exec`: Python code executed in the integrated Python console when triggered.
- `ide_command`: Built-in IPC command (e.g., `"move_right"`) executed immediately inside the IDE.
- `emit_event`: When `true`, queues an event readable via `poll_keybinding_events`.

---

## 3. Environment Variables & IPC Protocol

When Pole launches a plugin process, it sets:
- `NEOMIR_SOCKET` / `POLE_SOCKET` — Unix domain socket path (`$XDG_RUNTIME_DIR/neomir.sock` or `/tmp/neomir.sock`).
- `POLE_PLUGIN_ID` — the plugin `id` from `plugin.json`.

Requests and responses are newline-delimited JSON strings (`\n`):

| Command (`cmd`) | Description | Payload Example |
| :--- | :--- | :--- |
| `up` / `down` / `left` / `right` | Move Robot one cell | `{"cmd": "up"}` |
| `paint` | Paint current cell | `{"cmd": "paint"}` |
| `reset` / `step_back` | Reset field / undo last step | `{"cmd": "reset"}` |
| `get_state` | Query Robot coordinates & sensors | `{"cmd": "get_state"}` |
| `turtle_forward` / `turtle_backward` | Move Turtle by `dist` pixels | `{"cmd": "turtle_forward", "dist": 50}` |
| `turtle_left` / `turtle_right` | Rotate Turtle by `angle` degrees | `{"cmd": "turtle_left", "angle": 90}` |
| `console_print` | Print text to Pole console | `{"cmd": "console_print", "text": "Hello\n"}` |
| `exec_console` | Run Python code in integrated console | `{"cmd": "exec_console", "text": "right()"}` |
| `register_keybinding` | Register or update a shortcut dynamically | `{"cmd": "register_keybinding", "plugin_id": "example", "id": "act", "title": "Act", "shortcut": "Ctrl+Shift+P", "snippet": "вправо\n"}` |
| `poll_keybinding_events` | Drain queued trigger events for plugin | `{"cmd": "poll_keybinding_events", "plugin_id": "example"}` |
| `list_keybindings` | List registered plugin shortcuts | `{"cmd": "list_keybindings", "plugin_id": "example"}` |
| `unregister_keybinding` | Remove one dynamic shortcut | `{"cmd": "unregister_keybinding", "plugin_id": "example", "id": "act"}` |

### Using `neoomir-pypole` SDK

If you prefer using the `neoomir-pypole` package instead of writing raw socket code:

```python
from pypole import PoleClient, Robot

client = PoleClient.default()
robot = Robot(client=client)

client.register_keybinding(
    "patrol",
    "Ctrl+Shift+P",
    title="Patrol Step",
    python_snippet="robot.right()\nrobot.paint()\n",
)
```

---

## 4. Building `.plug` Package & Installing

```bash
meson setup _build
ninja -C _build
```

This creates `_build/example.plug`.

To install into the system plugin directory directly:
```bash
ninja -C _build install
```

Or install `.plug` inside Pole GUI:
**Settings → Extensions → Select .plug...** → choose `example.plug`.
