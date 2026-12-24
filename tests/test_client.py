"""PHP scripts sent to pfSense and handling of the answers."""

import json

import pytest

from custom_components.pfsense.pypfsense import Client


class PfSense(Client):
    """Client with a canned answer that records the PHP scripts."""

    def __init__(self, answer=None):
        super().__init__("https://fw", "admin", "pw")
        self.answer = answer
        self.scripts = []

    def _exec_php(self, script):
        self.scripts.append(script)
        return json.loads(json.dumps({"data": self.answer}))


def test_reset_state_table_answers_before_the_states_are_gone():
    fw = PfSense()

    fw.reset_state_table()

    assert "mwexec_bg" in fw.scripts[0]


def test_wol_failure_is_reported():
    with pytest.raises(ValueError, match="opt9"):
        PfSense(False).send_wol("opt9", "00:11:22:33:44:55")


def test_wol_success():
    assert PfSense(True).send_wol("lan", "00:11:22:33:44:55") is True


def test_unknown_gateway_is_rejected():
    with pytest.raises(ValueError, match="GW_TYPO"):
        PfSense({"error": "unknown", "known": ["GW_WAN"]}).set_default_gateway(
            "GW_TYPO"
        )


def test_known_gateway():
    PfSense({"error": None}).set_default_gateway("GW_WAN")


def test_notices_are_plain_text():
    fw = PfSense({"123": {"notice": "can&#039;t reach &lt;wan&gt;"}})

    assert fw.get_notices() == [{"notice": "can't reach <wan>", "created_at": "123"}]
