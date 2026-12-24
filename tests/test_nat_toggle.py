"""Port forwards are toggled together with their linked filter rule."""

import copy
from types import SimpleNamespace

import pytest

from custom_components.pfsense.pypfsense import Client


class PfSense(Client):
    """Client talking to an in-memory pfSense configuration."""

    def __init__(self, config):
        super().__init__("https://fw", "admin", "pw")
        self.config = config
        self.writes = 0

    def get_config(self):
        return copy.deepcopy(self.config)

    def _get_proxy(self, *args, **kwargs):
        return SimpleNamespace(
            pfsense=SimpleNamespace(restore_config_section=self._restore)
        )

    def _restore(self, sections, timeout):
        self.config.update(copy.deepcopy(sections))
        self.writes += 1
        return True

    def disabled(self):
        """Names of all disabled rules."""
        rules = self.config["nat"]["rule"] + self.config.get("filter", {}).get(
            "rule", []
        )
        return {rule["descr"] for rule in rules if "disabled" in rule}


def _pfsense(nat=None, linked=None):
    return PfSense(
        {
            "nat": {
                "rule": [
                    {
                        "descr": "forward",
                        "created": {"time": "100"},
                        "associated-rule-id": "nat_1",
                    }
                    | (nat or {}),
                    {
                        "descr": "other forward",
                        "created": {"time": "200"},
                        "associated-rule-id": "nat_2",
                    },
                ]
            },
            "filter": {
                "rule": [
                    {"descr": "unrelated", "tracker": "1"},
                    {"descr": "linked", "associated-rule-id": "nat_1"} | (linked or {}),
                    {"descr": "other linked", "associated-rule-id": "nat_2"},
                ]
            },
        }
    )


def test_enable_also_enables_linked_rule():
    fw = _pfsense(nat={"disabled": True}, linked={"disabled": True})

    fw.enable_nat_port_forward_rule_by_created_time("100")

    assert fw.disabled() == set()
    assert fw.writes == 1


def test_enable_repairs_linked_rule_left_disabled():
    fw = _pfsense(linked={"disabled": True})

    fw.enable_nat_port_forward_rule_by_created_time("100")

    assert fw.disabled() == set()


def test_disable_also_disables_linked_rule():
    fw = _pfsense()

    fw.disable_nat_port_forward_rule_by_created_time("100")

    assert fw.disabled() == {"forward", "linked"}
    assert fw.writes == 1


@pytest.mark.parametrize("rule_id", ["", "pass", None])
def test_rule_without_link_leaves_filter_rules_alone(rule_id):
    fw = _pfsense(nat={"associated-rule-id": rule_id})
    fw.config["filter"]["rule"][0]["associated-rule-id"] = ""

    fw.disable_nat_port_forward_rule_by_created_time("100")

    assert fw.disabled() == {"forward"}


def test_works_without_filter_rules():
    fw = _pfsense()
    del fw.config["filter"]

    fw.disable_nat_port_forward_rule_by_created_time("100")

    assert fw.disabled() == {"forward"}


def test_nothing_is_written_without_a_change():
    fw = _pfsense()

    fw.enable_nat_port_forward_rule_by_created_time("100")

    assert fw.writes == 0
