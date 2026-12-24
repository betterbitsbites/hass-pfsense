"""Entities of objects that disappear from pfSense become unavailable."""

from homeassistant.components.sensor import SensorEntityDescription
from homeassistant.components.switch import SwitchEntityDescription
from homeassistant.const import STATE_ON, STATE_UNAVAILABLE
import pytest

from custom_components.pfsense.sensor import (
    PfSenseCarpInterfaceSensor,
    PfSenseInterfaceSensor,
)
from custom_components.pfsense.switch import PfSenseFilterSwitch, PfSenseNatSwitch

ENTITY_ID = "test_domain.test_object"
NAT_RULE = {"created": {"time": "100"}, "descr": "web"}
FILTER_RULE = {"tracker": "100", "descr": "web"}


async def test_removed_interface(hass, add_entity):
    coordinator = await add_entity(
        PfSenseInterfaceSensor,
        {"telemetry": {"interfaces": {"opt5": {"status": "up"}}}},
        SensorEntityDescription(
            key="telemetry.interface.opt5.status", name="status", icon="mdi:check"
        ),
        True,
    )
    assert hass.states.get(ENTITY_ID).state == "up"

    coordinator.async_set_updated_data({"telemetry": {"interfaces": {}}})

    assert hass.states.get(ENTITY_ID).state == STATE_UNAVAILABLE


async def test_removed_carp_interface(hass, add_entity):
    vip = {
        "uniqid": "v1",
        "status": "MASTER",
        "interface": "lan",
        "vhid": "1",
        "advskew": "0",
        "advbase": "1",
        "type": "single",
        "subnet_bits": "24",
        "subnet": "10.0.0.5",
    }
    coordinator = await add_entity(
        PfSenseCarpInterfaceSensor,
        {"carp_interfaces": [vip]},
        SensorEntityDescription(key="carp.interface.v1", name="carp", icon="mdi:check"),
        True,
    )
    assert hass.states.get(ENTITY_ID).state == "MASTER"

    coordinator.async_set_updated_data({"carp_interfaces": []})

    assert hass.states.get(ENTITY_ID).state == STATE_UNAVAILABLE


@pytest.mark.parametrize(
    ("entity_class", "key", "before", "after"),
    [
        (
            PfSenseNatSwitch,
            "nat_port_forward.100",
            {"nat": {"rule": [NAT_RULE]}},
            {"nat": {"outbound": {"mode": "automatic"}}},
        ),
        (
            PfSenseNatSwitch,
            "nat_outbound.100",
            {"nat": {"outbound": {"rule": [NAT_RULE]}}},
            {"nat": {"outbound": {"mode": "automatic"}}},
        ),
        (
            PfSenseNatSwitch,
            "nat_port_forward.100",
            {"nat": {"rule": [NAT_RULE]}},
            # an empty xml tag is an empty string
            {"nat": {"rule": ""}},
        ),
        (
            PfSenseNatSwitch,
            "nat_port_forward.100",
            {"nat": {"rule": [NAT_RULE]}},
            {},
        ),
        (
            PfSenseFilterSwitch,
            "filter.100",
            {"filter": {"rule": [FILTER_RULE]}},
            {"filter": ""},
        ),
    ],
)
async def test_removed_last_rule(hass, add_entity, entity_class, key, before, after):
    coordinator = await add_entity(
        entity_class, {"config": before}, SwitchEntityDescription(key=key, name="rule")
    )
    assert hass.states.get(ENTITY_ID).state == STATE_ON

    coordinator.async_set_updated_data({"config": after})

    assert hass.states.get(ENTITY_ID).state == STATE_UNAVAILABLE
