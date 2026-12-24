# v0.7.0

Released 2026-12-24

New

- sign in again: when pfSense rejects the stored password, Home Assistant asks
  for the new one. Polling stops after the first failed login instead of
  running into the lockout of pfSense
- reconfigure: change URL, user, password and SSL verification of an existing
  setup, keeping all devices and entities
- new action `pfsense.kill_rule_states` (by rmk36, merged from upstream)
- automated tests (`pytest`), see `tests`

Fixed

- device tracker: static arp entries of tracked devices were deleted from
  pfSense. A device with a static entry is now always reported as home, as its
  entry never expires
- device tracker: the arp entry was deleted several times per poll and even
  after failed polls. It is now deleted once per successful poll
- device tracker: turning the tracker off, or saving the options while the arp
  table was not available, lost the selected devices
- entities kept their last state forever when the object was gone: disabled or
  removed interfaces, removed carp interfaces and switches of rules after the
  last rule was deleted are now unavailable
- port forwards stayed dead after enabling them in Home Assistant: the linked
  filter rule is now toggled together with the port forward (in both
  directions), like the pfSense GUI does it
- memory buffer sensors were always 0 on pfSense 2.9
- `reset_state_table` worked but reported an error (timeout)
- installing a pfSense upgrade reported an error because of the reboot at the
  end, and could be started twice
- checking for a new pfSense version: once per hour, and every 15 minutes if it
  fails. A failing check was repeated with every poll, which asked the Netgate
  servers each time (travisghansen/hass-pfsense#236)
- setups made with very old versions could not be migrated
- options changes reloaded the integration several times after failed starts
- adding a firewall twice, an unknown host or a closed port showed "Unexpected
  error"
- an outage is logged once instead of with every poll
- `send_wol` and `set_default_gateway` report wrong names instead of ignoring
  them (`send_wol`) or saving them (`set_default_gateway`)
- notices contained HTML entities
- replaced functions that Home Assistant removes in 2027

Changed

- the unit of the CPU frequency sensors is MHz (the values always were) and the
  memory buffer sensors are a count instead of bytes. Home Assistant can ask
  once what to do with their old statistics
- requires Home Assistant 2024.12 or newer

# v0.6.12

Released 2026-12-23

- fix the pfSense password being written to the Home Assistant log when pfSense
  answers with an HTTP error (e.g. 503 during a reboot): the credentials are now
  sent as a header instead of being part of the URL. Check old logs you have
  shared and change the password if it was in there
- fix devices of other integrations being deleted: deselecting a MAC address in
  the device tracker options removed the whole device including the entities of
  other integrations with the same MAC address. Now only the pfSense part is
  removed

# v0.6.11

Released 2026-12-22

- no changes: tagged before the fixes listed under v0.6.12 were merged

# v0.6.10

Released 2026-11-12

- fix v0.6.9 switching to the Netgate Device ID from the initial setup when
  pfSense reports a different one. Installations whose ID had already changed
  got their oldest set of entities back, and the entities in use (e.g. on
  dashboards) became unavailable. Now the ID reported on the first start of
  this version is stored in the config entry and kept from then on
- remove entities and devices of other device ids (left behind by earlier
  Netgate Device ID changes); rule switches that v0.6.9 removed for that
  reason are re-created

# v0.6.9

Released 2026-11-12

- fix entities piling up for firewall and NAT rules that no longer exist:
  rule switches are keyed by the rule tracker, and rules that were deleted or
  re-created with a new tracker (e.g. by packages that regenerate their
  rules) left their switches behind forever. They are now removed from the
  entity registry; existing leftovers are cleaned up on the first update
- fix a new device and a complete new set of entities after a reboot when the
  Netgate Device ID changes (travisghansen/hass-pfsense#227); the ID from the
  initial setup is kept and a warning is logged
- device tracker options: searchable device list (type to filter by hostname,
  IP or MAC), sorted by IP address with already tracked devices first;
  tracked devices that are currently offline stay in the list
- add MIGRATION.md: switching from travisghansen/hass-pfsense to this fork
  with the Home Assistant Marketplace, keeping all devices and entities
- code owner and links updated to the renamed GitHub account betterbitsbites

# v0.6.8

Released 2026-11-11

- continued as a fork of travisghansen/hass-pfsense (upstream appears abandoned)
- fix integration version always shown as 0.1.0 in Home Assistant: the
  manifest version now matches the release, and the release workflow stamps
  the tag version into `manifest.json` and publishes `pfsense.zip` for HACS
- update codeowners, documentation and issue tracker links to the fork
- fix PHP payloads breaking on `'` and `\` (e.g. notices or commands containing
  an apostrophe); data is now passed base64 encoded
- fix socket timeout being set process-wide via `socket.setdefaulttimeout()`,
  which raced across threads and could change the timeout of all of Home
  Assistant; the timeout now applies per XML-RPC connection
- fix interface rates not being calculated for remaining interfaces when a
  new interface appears
- fix bogus traffic rates after counter resets (pfSense reboot, interface
  reset, OpenVPN client disconnect); the last rate is kept instead
- escape shell arguments for `kill_states` and ARP entry deletion
- fix `reset_state_table` service schema to accept an entity target
- fix crash when an ARP entry has no hostname (device tracker, options flow)
- replace deprecated `async_timeout` with `asyncio.timeout`
- fix Python `SyntaxWarning: invalid escape sequence` on import

# v0.6.7

Released 2025-12-17

- support for hass 2025.12+

# v0.6.6

Released 2025-05-26

- fix services (see #209 and #210)

# v0.6.5

Released 2024-02-17

- fix services (see #188)

# v0.6.4

Released 2024-02-16

- additional attrs to gateway entites
- more defensive handling of rules

# v0.6.3

Released 2024-02-16

- remove deprectated constants
- code formatting

# v0.6.2

Released 2024-02-16

- minor fixes

# v0.6.1

Released 2023-04-30

- minor fixes
- support for hass 2023.5

# v0.6.0

Released 2023-02-05

- more robust handling of pfsense services
  - proper `openvpn` service handling (entity per configuration)
  - better service switch logic
- minor improvements throughout

# v0.5.16

Released 2023-01-30

- update deprecated syntax

# v0.5.15

Released 2023-01-29

- better unavailable logic

# v0.5.14

Released 2023-01-29

- ensure proper data type

# v0.5.13

Released 2023-01-29

- ensure proper data type

# v0.5.12

Released 2023-01-29

- update deprecated syntax

# v0.5.11

Released 2023-01-23

- log api errors in hass friendly way

# v0.5.10

Released 2023-01-22

- added resiliancy around php code

# v0.5.9

Released 2023-01-20

- more robust rule checking for nat enable/disable

# v0.5.8

Released 2022-08-16

- properly name the load average entities and remove unit of measure (see #96)
- explicitly turn host reverse hostname lookups while collecting dhcpd stats (see #98)

# v0.5.7

Released 2022-08-07

- new services `pfsense.reset_state_table` and `pfsense.kill_states`

# v0.5.6

Released 2022-07-11

- ensure `state` data is reset each interval

# v0.5.5

Released 2022-07-09

- fixes to help concurrency with the xmlrpc api
- more robust handling of devcie tracker entities
- more robust handling of update entities

# v0.5.4

Released 2022-07-07

- fixes to help concurrency with the xmlrpc api

# v0.5.3

Released 2022-07-06

- attempt to work with hass < `2022.07`

# v0.5.2

Released 2022-07-06

- fix the background refresh process
- attempt to work with hass < `2022.07`

# v0.5.1

Released 2022-07-06

- background the firmware refresh process

# v0.5.0

Released 2022-07-05

- support hass `2022.07+` (require `2022.4+`)
- proper `update` entity with support for triggering a firmware update
- new `set_default_gateway`, `exec_php` and `exec_command` services

# v0.4.0

Released 2021-12-25

- OpenVPN server sensors (connected client count, bytes sent/received)
- firmware upgrades available binary_sensor
- better logic for unavailable devices (vs value of unknown)
