<h1 align="center">pfSense for Home Assistant</h1>

<p align="center">
  Monitor and control your pfSense firewall from Home Assistant:<br>
  traffic, gateways, firewall rules, port forwards, services and who is home.<br>
  No package needed on pfSense.
</p>

<p align="center">
  <a href="https://github.com/betterbitsbites/hass-pfsense/releases"><img alt="Release" src="https://img.shields.io/github/v/release/betterbitsbites/hass-pfsense?style=flat-square"></a>
  <a href="https://github.com/hacs/integration"><img alt="HACS custom repository" src="https://img.shields.io/badge/HACS-custom%20repository-orange?style=flat-square"></a>
  <img alt="Home Assistant 2024.12 or newer" src="https://img.shields.io/badge/Home%20Assistant-2024.12%2B-18bcf2?style=flat-square">
  <a href="LICENSE"><img alt="Apache 2.0" src="https://img.shields.io/github/license/betterbitsbites/hass-pfsense?style=flat-square"></a>
</p>

<p align="center">
  <a href="#why-this-fork">Why this fork?</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#full-guide">Full guide</a> ·
  <a href="MIGRATION.md">Switch from the original</a> ·
  <a href="CHANGELOG.md">Changelog</a>
</p>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/betterbitsbites/hass-pfsense/main/docs/images/dashboard-dark.png">
  <img alt="Example dashboard with system load, traffic, firewall rules and presence" src="https://raw.githubusercontent.com/betterbitsbites/hass-pfsense/main/docs/images/dashboard-light.png">
</picture>

<p align="center"><sub>Example dashboard with demo data. The YAML is in <a href="docs/dashboard.yaml">docs/dashboard.yaml</a>.</sub></p>

## Why this fork?

This is a fork of [travisghansen/hass-pfsense](https://github.com/travisghansen/hass-pfsense),
the original pfSense integration by Travis Glenn Hansen. It does the same job
and keeps your devices, entities and history when you switch. It fixes problems
that are still in the original's latest release (v0.6.7, December 2025):

| | Original v0.6.7 | This fork |
|---|---|---|
| **pfSense password changed** | Remove the integration and set it up again | Home Assistant asks for the new password |
| **pfSense gets a new address** | Remove the integration and set it up again | **Reconfigure**, everything is kept |
| **Duplicate devices and entities** when the Netgate Device ID changes after a reboot | New set each time | One set, old leftovers are removed |
| **Password in the log** when pfSense answers with an HTTP error | Yes | No |
| **Port forward** turned off in pfSense, on in Home Assistant | Shows "on", but the linked firewall rule stays off | Both are switched |
| **Deleted** interfaces, CARP addresses and rules | Keep their last state or stay behind | Become unavailable or are removed |
| **Device tracker** and static ARP entries | Deletes them from pfSense | Leaves them alone |
| **Choosing devices to track** | Long list of checkboxes | Searchable by name, IP or MAC |
| **Memory buffer sensors** on pfSense 2.9 | Always 0 | Correct |
| **Failed update check** on pfSense | Repeated with every poll | Repeated after 15 minutes |
| **Installing a pfSense upgrade** | Reports an error when pfSense reboots | Waits for the reboot |

The [changelog](CHANGELOG.md) has the complete list. Changes from the original
are merged here, and all fixes are free to be taken back.

## Quick start

1. **HACS** (called **Marketplace** in Home Assistant 2026.11 and newer): open
   the three-dot menu, **Custom repositories**, add
   `https://github.com/betterbitsbites/hass-pfsense` with type **Integration**.
2. Install **pfSense integration for Home Assistant** and restart Home
   Assistant.
3. Add the integration and enter the address and login of your firewall:

   [![Add the pfSense integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=pfsense)

4. Open the new device and enable the entities you want. Firewall rules and
   most traffic sensors are disabled at first, because there can be hundreds.

> [!IMPORTANT]
> You use the original integration already? Don't uninstall it, that deletes
> your devices and entities. Follow the [migration guide](MIGRATION.md).

## Full guide

- [Prepare pfSense](#prepare-pfsense)
- [Connect](#connect)
- [What you get](#what-you-get)
- [Switch firewall rules](#switch-firewall-rules)
- [Track who is home](#track-who-is-home)
- [Automation examples](#automation-examples)
- [Actions](#actions)
- [Password or address changed](#password-or-address-changed)
- [Troubleshooting](#troubleshooting)

### Prepare pfSense

You can use the `admin` user. A separate user is better, because you can lock
it without locking yourself out:

1. **System > User Manager > Add**: create a user, e.g. `homeassistant`.
2. Edit the user, **Effective Privileges > Add**, choose
   **System - HA node sync**.
3. **System > Advanced > Admin Access**: set **Max Processes** to 5 or more.

> [!WARNING]
> *HA node sync* gives full control over the firewall. That is how pfSense's
> XML-RPC interface works and can't be limited. Use a strong password and don't
> open the web interface to the internet.

### Connect

<img align="right" width="380" alt="Setup dialog" src="https://raw.githubusercontent.com/betterbitsbites/hass-pfsense/main/docs/images/setup.png">

- **URL**: the address of the pfSense web interface, with `https://` and the
  port if it is not the default one
- **Verify SSL certificate**: turn it off if pfSense uses its self-signed
  certificate
- **Firewall name**: used in the entity names. Empty means the host name

Under **Configure** you can change how often pfSense is polled (default: 30
seconds) and turn on the device tracker.

<br clear="right">

### What you get

| Type | Entities |
|---|---|
| Sensors | CPU, memory, disk, temperature, load, uptime, state table |
| | Status, traffic, packets and errors of each interface |
| | Status, delay and packet loss of each gateway |
| | DHCP leases, CARP status, OpenVPN servers with clients and traffic |
| Switches | Firewall rules, port forwards, outbound NAT rules, services |
| Update | New pfSense versions, with installation |
| Binary sensors | Pending notices, CARP |
| Device tracker | Presence of the devices you choose |

Something missing? Look at the disabled entities of the device first.

### Switch firewall rules

Each rule has a switch. **On** means the rule is active, so turning on a *block*
rule blocks. The change is saved in pfSense and works after about a second.
Existing connections stay open until you close them, see
[Block the kids' internet at night](#automation-examples).

- A port forward is switched together with its linked firewall rule.
- Rules that belong to a port forward have no switch of their own.
- Outbound NAT rules only have an effect in the *hybrid* and *manual* modes.

### Track who is home

<img align="right" width="380" alt="Choosing the devices to track" src="https://raw.githubusercontent.com/betterbitsbites/hass-pfsense/main/docs/images/tracker.png">

Turn on **Enable Device Tracker** under **Configure** and choose the devices.

A device is *home* while it is in the ARP table of pfSense. After each poll the
integration removes the entry of the device, and it comes back as soon as the
device communicates with pfSense again.

- Phones sleep. Set **Consider Home** to a few minutes, so they don't switch
  between home and away.
- Turn off the private Wi-Fi address (random MAC) of the phone for your
  network.
- Devices with a static ARP entry are always home.

<br clear="right">

### Automation examples

Replace the entity IDs with your own.

<details open>
<summary><b>Block the kids' internet at night</b></summary>

Create a *block* rule for the devices in pfSense and enable its switch in Home
Assistant. The second action closes connections that are already open.

```yaml
alias: Bedtime
triggers:
  - trigger: time
    at: "21:00:00"
actions:
  - action: switch.turn_on
    target:
      entity_id: switch.firewall_filter_rule_1700100000_bedtime
  - action: pfsense.kill_states
    target:
      entity_id: binary_sensor.firewall_pending_notices_present
    data:
      source: 192.168.40.0/24
```

</details>

<details>
<summary><b>Message when the internet connection is down</b></summary>

```yaml
alias: Internet down
triggers:
  - trigger: state
    entity_id: sensor.firewall_gateway_wan_dhcp_status
    from: online
    for: "00:01:00"
actions:
  - action: persistent_notification.create
    data:
      title: Internet
      message: "The gateway is {{ states('sensor.firewall_gateway_wan_dhcp_status') }}."
```

</details>

<details>
<summary><b>Open a port only while you are away</b></summary>

```yaml
alias: VPN port only when away
triggers:
  - trigger: state
    entity_id: person.anna
actions:
  - action: "switch.turn_{{ 'off' if is_state('person.anna', 'home') else 'on' }}"
    target:
      entity_id: switch.firewall_nat_port_forward_rule_1700100020_vpn
```

</details>

### Actions

Call them under **Developer tools > Actions**, or in automations and scripts.
The target is any entity of the firewall, e.g. its *Pending Notices Present*
sensor.

| Action | Data | What it does |
|---|---|---|
| `pfsense.start_service`<br>`pfsense.stop_service`<br>`pfsense.restart_service` | `service_name` | Controls a service, e.g. `unbound`. Restart also takes `only_if_running` |
| `pfsense.kill_states` | `source`, optional `destination` | Closes the connections of an address or network |
| `pfsense.kill_rule_states` | `tracker` | Closes the connections of a firewall rule |
| `pfsense.reset_state_table` | | Closes all connections |
| `pfsense.set_default_gateway` | `gateway`, `ip_version` (`4` or `6`) | Changes the default gateway or gateway group |
| `pfsense.send_wol` | `interface` (`lan`, `opt1`, ...), `mac` | Wakes up a device |
| `pfsense.file_notice` | `id`, `notice` | Creates a notice in pfSense |
| `pfsense.close_notice` | optional `id` | Closes one notice or all |
| `pfsense.system_reboot`<br>`pfsense.system_halt` | | Restarts or shuts down pfSense |
| `pfsense.exec_command` | `command`, optional `background` | Runs a shell command |
| `pfsense.exec_php` | `script` | Runs PHP code, see [examples](EXEC_EXAMPLES.md) |

`exec_command` and `exec_php` run as root and can break your firewall. Have a
backup before you try them.

### Password or address changed

<img align="right" width="380" alt="Dialog asking for the new password" src="https://raw.githubusercontent.com/betterbitsbites/hass-pfsense/main/docs/images/reauth.png">

**Password:** Home Assistant shows the pfSense integration as needing attention
and asks for the new password. It stops polling until then, so pfSense doesn't
lock it out.

**Address, user or certificate:** open the integration, three-dot menu of the
entry, **Reconfigure**.

All devices, entities and their history are kept in both cases.

<br clear="right">

### Troubleshooting

| Problem | Solution |
|---|---|
| **SSL Failure** during setup | Turn off **Verify SSL certificate**, or install a certificate that Home Assistant trusts |
| **User has insufficient privileges** | Add the privilege *System - HA node sync* to the user |
| Timeouts after several wrong passwords | pfSense locks the address out for some minutes. Add Home Assistant to the pass list under **System > Advanced > Admin Access > Login Protection** |
| Entities often unavailable | Increase the scan interval, and check **Max Processes** in pfSense |
| A device is never *home* | It must reach pfSense directly. Devices behind another router don't appear in the ARP table |
| Something else | Turn on debug logging for the integration and [open an issue](https://github.com/betterbitsbites/hass-pfsense/issues) with the log, the pfSense version and the Home Assistant version |

**Tested with** pfSense CE 2.9.2 and Home Assistant 2026.12. The automated tests
also run with Home Assistant 2024.12. pfSense Plus has not been tested with this
fork yet, reports are welcome.

## Credits

The integration was created by [Travis Glenn Hansen](https://github.com/travisghansen)
and the contributors of [travisghansen/hass-pfsense](https://github.com/travisghansen/hass-pfsense).
Thank you! It is licensed under the [Apache License 2.0](LICENSE).

This project is not affiliated with Netgate. pfSense is a registered trademark
of Electric Sheep Fencing LLC.
