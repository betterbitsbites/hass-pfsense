"""Shared fixtures."""

from datetime import timedelta
import logging

from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    MockEntityPlatform,
)

from custom_components.pfsense.const import DOMAIN, PFSENSE_CLIENT

# needed by every entity for its device info
FIRMWARE = {
    "host_firmware_version": {
        "platform": "pfSense",
        "firmware": {"version": "2.9.2"},
    }
}


class RecordingClient:
    """Stands in for the pfSense client, remembers deleted arp entries."""

    def __init__(self):
        self.deleted_arp_entries = []

    def delete_arp_entry(self, ip):
        self.deleted_arp_entries.append(ip)


@pytest.fixture
def client():
    return RecordingClient()


@pytest.fixture
async def add_entity(hass, client):
    """Add an entity to Home Assistant, returns its coordinator."""

    coordinators = []

    async def _add(entity_class, data, *args, **kwargs):
        entry = MockConfigEntry(
            domain=DOMAIN, title="fw", data={"device_unique_id": "abc"}
        )
        entry.add_to_hass(hass)
        hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {PFSENSE_CLIENT: client}
        coordinator = DataUpdateCoordinator(
            hass,
            logging.getLogger(__name__),
            config_entry=entry,
            name="test",
            update_interval=timedelta(days=1),
        )
        coordinator.async_set_updated_data(FIRMWARE | data)
        entity = entity_class(entry, coordinator, *args, **kwargs)
        entity.entity_id = "test_domain.test_object"
        await MockEntityPlatform(hass, platform_name=DOMAIN).async_add_entities(
            [entity]
        )
        await hass.async_block_till_done()
        coordinators.append(coordinator)
        return coordinator

    yield _add
    for coordinator in coordinators:
        await coordinator.async_shutdown()
