-- Keep Rex's native pane, tab, and session shortcuts, including cmd+k.
-- Extra pane navigation retained from Ghostty.
rex.bind("ctrl+left", "pane.focus", { direction = "left" })
rex.bind("ctrl+right", "pane.focus", { direction = "right" })
rex.bind("ctrl+up", "pane.focus", { direction = "up" })
rex.bind("ctrl+down", "pane.focus", { direction = "down" })

-- Send the keys represented by the old Ghostty text bindings.
-- ctrl+j sends LF; the receiving shell or program decides how to handle it.
rex.bind("shift+enter", "pane.send_key", { key = "ctrl+j" })
rex.bind("alt+left", "pane.send_key", { key = "alt+b" })
rex.bind("alt+right", "pane.send_key", { key = "alt+f" })
rex.bind("cmd+left", "pane.send_key", { key = "ctrl+a" })
rex.bind("cmd+right", "pane.send_key", { key = "ctrl+e" })
rex.bind("alt+backspace", "pane.send_key", { key = "ctrl+w" })
rex.bind("cmd+backspace", "pane.send_key", { key = "ctrl+u" })
rex.bind("alt+delete", "pane.send_key", { key = "alt+d" })
rex.bind("cmd+delete", "pane.send_key", { key = "ctrl+k" })
