from g703tray.ghub_client import MouseStatus
from g703tray.notify import APP_ID, LowBatteryAlert, toast_command, toast_xml


def S(percent, charging=False, full=False):
    return MouseStatus(name="G703", percent=percent, charging=charging, full=full,
                       hours_left=None, dpi=None)


def test_fires_once_when_low():
    a = LowBatteryAlert()
    assert a.update(S(30)) is False
    assert a.update(S(19)) is True
    assert a.update(S(18)) is False
    assert a.update(S(12)) is False


def test_fires_at_startup_if_already_low():
    assert LowBatteryAlert().update(S(10)) is True


def test_charging_low_does_not_fire():
    assert LowBatteryAlert().update(S(10, charging=True)) is False


def test_rearms_after_charging():
    a = LowBatteryAlert()
    assert a.update(S(15))
    a.update(S(16, charging=True))
    assert a.update(S(15)) is True


def test_rearms_only_above_hysteresis():
    a = LowBatteryAlert()
    assert a.update(S(19))
    assert a.update(S(21)) is False
    assert a.update(S(19)) is False      # oscilou 19/21: não repete
    a.update(S(25))
    assert a.update(S(19)) is True


def test_disconnected_keeps_state():
    a = LowBatteryAlert()
    assert a.update(S(15))
    assert a.update(None) is False
    assert a.update(S(15)) is False      # voltou a ler sem carregar: não repete


def test_toast_xml_escapes_text():
    xml = toast_xml("A & B", "<12%>")
    assert "A &amp; B" in xml and "&lt;12%&gt;" in xml
    assert xml.startswith("<toast")


def test_toast_command_uses_windows_powershell_and_app_id():
    from g703tray.notify import TOAST_ENV
    cmd, env = toast_command("Título", "Corpo")
    assert cmd[0].lower().endswith("powershell.exe")
    assert APP_ID in cmd[-1]
    assert "Título" in env[TOAST_ENV] and "Corpo" in env[TOAST_ENV]


def test_toast_command_has_no_antivirus_red_flags():
    # Texto do aviso fora da linha de comando; nada de base64 nem Bypass.
    cmd, _ = toast_command("Bateria do mouse baixa", "G703 está com 12%'; rm x")
    line = " ".join(cmd)
    assert "-EncodedCommand" not in line and "Bypass" not in line
    assert "12%" not in line and "rm x" not in line


def test_full_fires_once_after_charging():
    from g703tray.notify import FullChargeAlert
    a = FullChargeAlert()
    assert a.update(S(90, charging=True)) is False
    assert a.update(S(100, charging=True, full=True)) is True
    assert a.update(S(100, charging=True, full=True)) is False


def test_full_at_startup_does_not_fire():
    from g703tray.notify import FullChargeAlert
    assert FullChargeAlert().update(S(100, charging=True, full=True)) is False


def test_full_unplugged_before_end_does_not_fire():
    from g703tray.notify import FullChargeAlert
    a = FullChargeAlert()
    a.update(S(90, charging=True))
    a.update(S(92))
    assert a.update(S(100, full=True)) is False


def test_full_by_percent_while_charging_and_disconnect_keeps_state():
    from g703tray.notify import FullChargeAlert
    a = FullChargeAlert()
    a.update(S(97, charging=True))
    assert a.update(None) is False
    assert a.update(S(100, charging=True)) is True


def test_messages_name_the_device_kind():
    from g703tray.ghub_client import DeviceStatus
    from g703tray.notify import full_message, low_message
    head = DeviceStatus(name="PRO", percent=12, charging=False, full=False, hours_left=None,
                        dpi=None, kind="headset")
    assert low_message(head)[0] == "Bateria do headset baixa"
    assert full_message(head)[0] == "Headset carregado"
    assert "PRO" in full_message(head)[1]


def test_full_does_not_repeat_on_trickle_charge():
    from g703tray.notify import FullChargeAlert
    a = FullChargeAlert()
    a.update(S(90, charging=True))
    assert a.update(S(100, charging=True, full=True)) is True
    assert a.update(S(99, charging=True)) is False
    assert a.update(S(100, charging=True, full=True)) is False


def test_full_rearms_after_unplug_and_new_charge():
    from g703tray.notify import FullChargeAlert
    a = FullChargeAlert()
    a.update(S(90, charging=True))
    assert a.update(S(100, charging=True, full=True))
    a.update(S(97))                       # tirou o cabo
    a.update(S(96, charging=True))        # ligou de novo
    assert a.update(S(100, charging=True, full=True)) is True


def test_full_rearms_after_dropping_below_hysteresis_while_plugged():
    from g703tray.notify import FullChargeAlert
    a = FullChargeAlert()
    a.update(S(90, charging=True))
    assert a.update(S(100, charging=True, full=True))
    a.update(S(90, charging=True))
    assert a.update(S(100, charging=True, full=True)) is True
