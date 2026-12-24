"""Firmware update entity."""

from unittest.mock import MagicMock, patch

from homeassistant.components.update import UpdateEntityDescription
from homeassistant.exceptions import HomeAssistantError
import pytest

from custom_components.pfsense.update import PfSenseFirmwareUpdatesAvailableUpdate


@pytest.fixture
def client():
    client = MagicMock()
    client.pid_is_running.return_value = False
    return client


@pytest.fixture
async def update(hass, add_entity, client):
    created = []

    def create(*args):
        created.append(
            PfSenseFirmwareUpdatesAvailableUpdate(
                *args,
                UpdateEntityDescription(key="firmware.update_available", name="fw"),
                True,
            )
        )
        return created[0]

    await add_entity(create, {"firmware_update_info": None})
    with patch("custom_components.pfsense.update.time.sleep"):
        yield created[0]


def test_reboot_at_the_end_is_not_an_error(update, client):
    client.upgrade_is_running.side_effect = [True, OSError("down"), OSError(), False]

    update.install()

    assert client.upgrade_is_running.call_count == 4
    assert update.in_progress is False


def test_firewall_that_does_not_come_back_is_an_error(update, client):
    client.upgrade_is_running.side_effect = OSError("down")

    with pytest.raises(HomeAssistantError, match="not come back"):
        update.install()

    assert update.in_progress is False


def test_second_install_is_rejected(update, client):
    def running(pid):
        assert update.in_progress is True
        with pytest.raises(HomeAssistantError, match="already"):
            update.install()
        return False

    client.upgrade_is_running.side_effect = running

    update.install()

    assert client.upgrade_is_running.called
    assert client.upgrade_firmware.call_count == 1
