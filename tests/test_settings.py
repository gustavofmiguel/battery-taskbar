import winreg

from g703tray.settings import Settings, load, save

KEY = r"Software\G703BatteryTest"


def _cleanup():
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, KEY)
    except FileNotFoundError:
        pass


def test_defaults_when_missing():
    _cleanup()
    assert load(KEY) == Settings(show_pct=True, alert=True, offset_x=0, offset_y=0)


def test_roundtrip():
    try:
        save(Settings(show_pct=False, alert=True, offset_x=-3, offset_y=12), KEY)
        assert load(KEY) == Settings(show_pct=False, alert=True, offset_x=-3, offset_y=12)
    finally:
        _cleanup()


def test_lights_restore_is_clamped():
    import winreg
    from g703tray.settings import load
    key = r"Software\G703BatteryClampTest"
    try:
        for raw, want in ((5000, 1000), (0, 1), (0xFFFFFFFF, 1)):
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as k:
                winreg.SetValueEx(k, "LightsRestore", 0, winreg.REG_DWORD, raw)
            assert load(key).lights_restore == want
    finally:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)
