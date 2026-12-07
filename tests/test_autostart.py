from g703tray.autostart import is_enabled, set_enabled

NAME = "G703BatteryTest"


def test_enable_disable_roundtrip():
    try:
        set_enabled(True, r'"C:\x\G703Battery.exe"', name=NAME)
        assert is_enabled(name=NAME)
        set_enabled(False, "", name=NAME)
        assert not is_enabled(name=NAME)
        set_enabled(False, "", name=NAME)  # desligar de novo não é erro
    finally:
        set_enabled(False, "", name=NAME)


def test_is_enabled_permission_error_is_false(monkeypatch):
    from g703tray import autostart
    def denied(*a, **k):
        raise PermissionError("negado")
    monkeypatch.setattr(autostart.winreg, "OpenKey", denied)
    assert autostart.is_enabled() is False


def test_sync_command_rewrites_stale_path():
    import winreg
    from g703tray import autostart
    name = "G703BatterySyncTest"
    try:
        autostart.set_enabled(True, r'"C:\velho\G703Battery.exe"', name)
        assert autostart.sync_command(r'"C:\novo\G703Battery.exe"', name) is True
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, autostart.RUN_KEY) as k:
            assert winreg.QueryValueEx(k, name)[0] == r'"C:\novo\G703Battery.exe"'
        assert autostart.sync_command(r'"C:\novo\G703Battery.exe"', name) is False
    finally:
        autostart.set_enabled(False, "", name)


def test_sync_command_does_not_enable():
    from g703tray import autostart
    name = "G703BatterySyncTest2"
    assert autostart.sync_command(r'"C:\x.exe"', name) is False
    assert autostart.is_enabled(name) is False
