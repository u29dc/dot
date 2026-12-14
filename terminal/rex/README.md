# Rex

`init.lua` keeps Rex's native pane, tab, and session shortcuts while carrying over Ghostty's Ctrl+arrow pane navigation and terminal text editing keys. Setup links the file to `~/.config/rex/init.lua`; edit the repository copy.

The existing Fish or Zsh configuration supplies Starship, Atuin, zoxide, direnv, aliases, and navigation helpers. Rex does not need another copy of that setup.

## Learn the native workflow

These are Rex for Mac's defaults, not extra bindings in this file.

| Key                       | Action                                        |
| ------------------------- | --------------------------------------------- |
| Cmd+D                     | Split right                                   |
| Shift+Cmd+D               | Split down                                    |
| Cmd+Enter                 | Split using best fit                          |
| Option+Cmd+arrow          | Focus a pane in that direction                |
| Cmd+] / Cmd+[             | Focus next / previous pane                    |
| Shift+Cmd+Enter           | Zoom the focused pane; press again to restore |
| Option+Shift+Cmd+arrow    | Move a pane in that direction                 |
| Option+Cmd+Enter          | Float a pane                                  |
| Cmd+T                     | New tab                                       |
| Ctrl+Tab / Ctrl+Shift+Tab | Next / previous tab                           |
| Cmd+K                     | Session picker                                |
| Shift+Cmd+N               | New session                                   |
| Shift+Cmd+P               | Command palette                               |
| Cmd+W                     | Close pane                                    |

Start with two panes: split with Cmd+D, switch with Option+Cmd+Left/Right, zoom with Shift+Cmd+Enter, then restore. Use Cmd+T for a separate task and Cmd+K to switch sessions. The palette exposes actions such as balancing splits without adding more shortcuts to remember.

## Terminal editing

The mappings preserve the control characters or Alt keys represented by the Ghostty bindings. The receiving shell or program determines their behavior.

| Key                        | Sent key        | Usual shell behavior                 |
| -------------------------- | --------------- | ------------------------------------ |
| Shift+Enter                | Ctrl+J          | LF, matching Ghostty's `text:\n`     |
| Option+Left / Option+Right | Alt+B / Alt+F   | Move backward / forward by word      |
| Cmd+Left / Cmd+Right       | Ctrl+A / Ctrl+E | Beginning / end of line              |
| Option+Backspace           | Ctrl+W          | Delete backward by word              |
| Cmd+Backspace              | Ctrl+U          | Delete backward to beginning of line |
| Option+Delete              | Alt+D           | Delete forward by word               |
| Cmd+Delete                 | Ctrl+K          | Delete forward to end of line        |

Shift+Enter sends LF, not a universal "insert newline without executing" action. Some shells interpret Ctrl+J as acceptance; test it in the program where it is needed. No system shortcuts or Rex pane management shortcuts are replaced.

## App settings checklist

These preferences are configured in Rex Settings, separately from `init.lua`. They are a checklist for matching the Ghostty setup; linking this file does not apply them.

| Settings location                                                 | Preference                                         |
| ----------------------------------------------------------------- | -------------------------------------------------- |
| Interface > Appearance                                            | Auto color scheme, following macOS                 |
| Themes > Light Mode                                               | GitHub Light Default                               |
| Themes > Dark Mode                                                | GitHub Dark Default                                |
| Terminal > Typography                                             | JetBrainsMono Nerd Font, 12 pt                     |
| Interface > Pane Padding, via Customize pane behavior under Panes | Padding X 8, Padding Y 8                           |
| Terminal > Cursor                                                 | Block cursor, blinking enabled                     |
| Terminal > Selection                                              | Copy on selection off                              |
| Terminal > Keyboard                                               | Option sends Alt                                   |
| Terminal > Colors                                                 | Display P3 color space enabled                     |
| Terminal > Titles                                                 | Keep working directory context visible             |
| Terminal > Shell                                                  | Empty startup command uses the default login shell |

If the GitHub themes are absent, Themes > Import Theme accepts Ghostty or iTerm theme files. It needs a palette file, not the main Ghostty configuration. Keep terminal appearance aligned with macOS: the existing shell selects the matching Starship light or dark configuration when it starts.

## Validate and reload

Run `rex config check`, then `rex config reload`, then `rex keymap --json`. Config check should have no warnings or errors; keymap diagnostics should be empty. Reload changes bindings without restarting or renaming sessions.

Reference: [configuration](https://www.superlogical.com/rex/docs/customize/config), [Mac actions](https://www.superlogical.com/rex/docs/reference/mac-actions), and [Mac settings](https://www.superlogical.com/rex/docs/reference/mac-settings).
