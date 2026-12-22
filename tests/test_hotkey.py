import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import hotkey

def test_parse():
    assert hotkey.parse("Ctrl+Alt+F12") == (0x3, 0x7B)
    assert hotkey.parse("ctrl + shift + a") == (0x6, 0x41)
    assert hotkey.parse("Win+Esc") == (0x8, 0x1B)
    assert hotkey.parse("Ctrl+5") == (0x2, 0x35)
    for bad in ("", "F12", "Ctrl+", "Ctrl+Ctrl+A", "Foo+A", "Ctrl+Alt+F25", "Ctrl+あ", "Ctrl+AB", None):
        assert hotkey.parse(bad) is None

def test_normalize():
    assert hotkey.normalize("ctrl+alt+f12") == "Ctrl+Alt+F12"
    assert hotkey.normalize("CTRL+shift+a") == "Ctrl+Shift+A"
    assert hotkey.normalize("nonsense") == ""

def test_listener_off_windows_is_safe():
    l = hotkey.Listener(lambda: None)
    assert l.start("Ctrl+Alt+F12") is False or os.name == "nt"
    l.stop()
