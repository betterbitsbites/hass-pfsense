"""Config flow for pfSense integration."""

import ipaddress
import logging
from urllib.parse import quote_plus, urlparse
import xmlrpc

from homeassistant import config_entries
from homeassistant.const import (
    CONF_NAME,
    CONF_PASSWORD,
    CONF_SCAN_INTERVAL,
    CONF_URL,
    CONF_USERNAME,
    CONF_VERIFY_SSL,
)
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
from homeassistant.util import slugify
import voluptuous as vol

from .const import (
    CONF_DEVICE_TRACKER_CONSIDER_HOME,
    CONF_DEVICE_TRACKER_ENABLED,
    CONF_DEVICE_TRACKER_SCAN_INTERVAL,
    CONF_DEVICES,
    DEFAULT_DEVICE_TRACKER_CONSIDER_HOME,
    DEFAULT_DEVICE_TRACKER_ENABLED,
    DEFAULT_DEVICE_TRACKER_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_USERNAME,
    DEFAULT_VERIFY_SSL,
    DOMAIN,
)
from .pypfsense import Client

_LOGGER = logging.getLogger(__name__)

PASSWORD_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


def cleanse_sensitive_data(message, secrets=[]):
    for secret in secrets:
        if secret is not None:
            message = message.replace(secret, "[redacted]")
            message = message.replace(quote_plus(secret), "[redacted]")
    return message


def _clean_url(url):
    """Reduce the url to scheme and host, removes any path etc details."""
    url_parts = urlparse(url.strip())
    if not url_parts.scheme or not url_parts.netloc:
        raise InvalidURL()
    return f"{url_parts.scheme}://{url_parts.netloc}"


class ConfigFlowHandler(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for pfSense."""

    # bumping this is what triggers async_migrate_entry for the component
    VERSION = 2

    async def _async_connect(self, data):
        """Log in to pfSense, returns the system info or an error."""
        username = data[CONF_USERNAME]
        password = data[CONF_PASSWORD]
        try:
            data[CONF_URL] = _clean_url(data[CONF_URL])
            client = Client(
                data[CONF_URL],
                username,
                password,
                {"verify_ssl": data[CONF_VERIFY_SSL]},
            )
            return await self.hass.async_add_executor_job(client.get_system_info), None
        # can be when using http instead of https
        # 2022-08-16 09:43:17.803 ERROR (MainThread) [custom_components.opnsense.config_flow] Unexpected err=RemoteDisconnected('Remote end closed connection without response'), type(err)=<class 'http.client.RemoteDisconnected'>
        # when proper permissions are not setup
        # 2022-08-16 09:43:26.680 ERROR (MainThread) [custom_components.opnsense.config_flow] Unexpected err=TypeError('string indices must be integers'), type(err)=<class 'TypeError'>
        except InvalidURL:
            return None, "invalid_url_format"
        except xmlrpc.client.Fault as err:
            if "Invalid username or password" in str(err):
                return None, "invalid_auth"
            elif "Authentication failed: not enough privileges" in str(err):
                return None, "privilege_missing"
            else:
                message = cleanse_sensitive_data(
                    f"Unexpected {err=}, {type(err)=}", [username, password]
                )
                _LOGGER.error(message)
                return None, "cannot_connect"
        except xmlrpc.client.ProtocolError as err:
            if "307 Temporary Redirect" in str(err):
                return None, "url_redirect"
            elif "301 Moved Permanently" in str(err):
                return None, "url_redirect"
            else:
                message = cleanse_sensitive_data(
                    f"Unexpected {err=}, {type(err)=}", [username, password]
                )
                _LOGGER.error(message)
                return None, "cannot_connect"
        except OSError as err:
            # bad response from pfSense when creds are valid but authorization is
            # not sufficient non-admin users must have 'System - HA node sync'
            # privilege
            if "unsupported XML-RPC protocol" in str(err):
                return None, "privilege_missing"
            elif "timed out" in str(err):
                return None, "connect_timeout"
            elif "SSL:" in str(err):
                """OSError: [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: unable to get local issuer certificate (_ssl.c:1129)"""
                return None, "cannot_connect_ssl"
            else:
                message = cleanse_sensitive_data(
                    f"Unexpected {err=}, {type(err)=}", [username, password]
                )
                _LOGGER.error(message)
                return None, "cannot_connect"
        except Exception as err:
            message = cleanse_sensitive_data(
                f"Unexpected {err=}, {type(err)=}", [username, password]
            )
            _LOGGER.error(message)
            return None, "unknown"

    # gets invoked without user input initially
    # when user submits has user_input
    async def async_step_user(self, user_input=None):
        """Handle the initial step."""
        errors = {}
        if user_input is not None:
            data = {
                CONF_URL: user_input[CONF_URL],
                CONF_PASSWORD: user_input[CONF_PASSWORD],
                CONF_USERNAME: user_input.get(CONF_USERNAME, DEFAULT_USERNAME),
                CONF_VERIFY_SSL: user_input.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL),
            }
            system_info, error = await self._async_connect(data)
            if error is None:
                # https://developers.home-assistant.io/docs/config_entries_config_flow_handler#unique-ids
                await self.async_set_unique_id(
                    slugify(system_info["netgate_device_id"])
                )
                self._abort_if_unique_id_configured()

                name = user_input.get(CONF_NAME) or "{}.{}".format(
                    system_info["hostname"], system_info["domain"]
                )
                return self.async_create_entry(title=name, data=data)
            errors["base"] = error

        if not user_input:
            user_input = {}
        schema = vol.Schema(
            {
                vol.Required(CONF_URL, default=user_input.get(CONF_URL, "")): str,
                vol.Optional(
                    CONF_VERIFY_SSL,
                    default=user_input.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL),
                ): bool,
                vol.Optional(
                    CONF_USERNAME,
                    default=user_input.get(CONF_USERNAME, DEFAULT_USERNAME),
                ): str,
                vol.Required(
                    CONF_PASSWORD, default=user_input.get(CONF_PASSWORD, "")
                ): str,
                vol.Optional(CONF_NAME, default=user_input.get(CONF_NAME, "")): str,
            }
        )

        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reauth(self, entry_data):
        """pfSense rejected the stored credentials."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        """Ask for the new credentials."""
        entry = self._get_reauth_entry()
        errors = {}
        if user_input is not None:
            data = {CONF_VERIFY_SSL: DEFAULT_VERIFY_SSL} | entry.data | user_input
            _, error = await self._async_connect(data)
            if error is None:
                return self._async_save(entry, data, "reauth_successful")
            errors["base"] = error

        username = (user_input or entry.data).get(CONF_USERNAME, DEFAULT_USERNAME)
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_USERNAME, default=username): str,
                    vol.Required(CONF_PASSWORD): PASSWORD_SELECTOR,
                }
            ),
            errors=errors,
        )

    async def async_step_reconfigure(self, user_input=None):
        """Change url and credentials, keeps all devices and entities."""
        entry = self._get_reconfigure_entry()
        errors = {}
        if user_input is not None:
            data = {**entry.data, **user_input}
            data[CONF_PASSWORD] = (
                user_input.get(CONF_PASSWORD) or entry.data[CONF_PASSWORD]
            )
            system_info, error = await self._async_connect(data)
            if error is None:
                # not compared with this entry: the id of the same firewall can
                # change, see _async_pin_device_unique_id
                unique_id = slugify(system_info["netgate_device_id"])
                for other in self._async_current_entries():
                    if (
                        other.entry_id != entry.entry_id
                        and other.unique_id == unique_id
                    ):
                        return self.async_abort(reason="already_configured")
                return self._async_save(entry, data, "reconfigure_successful")
            errors["base"] = error

        values = {**entry.data, **(user_input or {})}
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_URL, default=values[CONF_URL]): str,
                    vol.Required(
                        CONF_VERIFY_SSL,
                        default=values.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL),
                    ): bool,
                    vol.Required(
                        CONF_USERNAME,
                        default=values.get(CONF_USERNAME, DEFAULT_USERNAME),
                    ): str,
                    vol.Optional(CONF_PASSWORD): PASSWORD_SELECTOR,
                }
            ),
            errors=errors,
        )

    @callback
    def _async_save(self, entry, data, reason):
        """Store new connection settings and restart the integration."""
        changed = self.hass.config_entries.async_update_entry(entry, data=data)
        # a running entry reloads itself on changes, see _async_update_listener
        if not (changed and entry.update_listeners):
            self.hass.config_entries.async_schedule_reload(entry.entry_id)
        return self.async_abort(reason=reason)

    async def async_step_import(self, user_input):
        """Handle import."""
        return await self.async_step_user(user_input)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        """Get the options flow for this handler."""
        return OptionsFlowHandler()


class OptionsFlowHandler(config_entries.OptionsFlow):
    """Handle option flow for pfSense."""

    def __init__(self) -> None:
        """Initialize options flow."""
        self.new_options = None

    async def async_step_init(self, user_input=None):
        """Handle options flow."""
        if user_input is not None:
            # keeps the selected devices when the tracker is disabled
            self.new_options = {**self.config_entry.options, **user_input}
            if user_input.get(CONF_DEVICE_TRACKER_ENABLED):
                return await self.async_step_device_tracker()
            return self.async_create_entry(title="", data=self.new_options)

        scan_interval = self.config_entry.options.get(
            CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
        )
        device_tracker_enabled = self.config_entry.options.get(
            CONF_DEVICE_TRACKER_ENABLED, DEFAULT_DEVICE_TRACKER_ENABLED
        )
        device_tracker_scan_interval = self.config_entry.options.get(
            CONF_DEVICE_TRACKER_SCAN_INTERVAL, DEFAULT_DEVICE_TRACKER_SCAN_INTERVAL
        )

        device_tracker_consider_home = self.config_entry.options.get(
            CONF_DEVICE_TRACKER_CONSIDER_HOME, DEFAULT_DEVICE_TRACKER_CONSIDER_HOME
        )

        base_schema = {
            vol.Optional(CONF_SCAN_INTERVAL, default=scan_interval): vol.All(
                vol.Coerce(int), vol.Clamp(min=10, max=300)
            ),
            vol.Optional(
                CONF_DEVICE_TRACKER_ENABLED, default=device_tracker_enabled
            ): bool,
            vol.Optional(
                CONF_DEVICE_TRACKER_SCAN_INTERVAL, default=device_tracker_scan_interval
            ): vol.All(vol.Coerce(int), vol.Clamp(min=30, max=300)),
            vol.Optional(
                CONF_DEVICE_TRACKER_CONSIDER_HOME, default=device_tracker_consider_home
            ): vol.All(vol.Coerce(int), vol.Clamp(min=0, max=600)),
        }

        return self.async_show_form(step_id="init", data_schema=vol.Schema(base_schema))

    async def async_step_device_tracker(self, user_input=None):
        """Handle device tracker list step."""
        url = self.config_entry.data[CONF_URL].strip()
        username = self.config_entry.data.get(CONF_USERNAME, DEFAULT_USERNAME)
        password = self.config_entry.data[CONF_PASSWORD]
        verify_ssl = self.config_entry.data.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL)
        client = Client(url, username, password, {"verify_ssl": verify_ssl})
        if user_input is None:
            errors = {}
            try:
                arp_table = await self.hass.async_add_executor_job(
                    client.get_arp_table, True
                )
            except Exception as err:
                _LOGGER.warning("Could not read the pfSense arp table: %r", err)
                arp_table = None
                errors["base"] = "cannot_connect"

            selected_devices = self.config_entry.options.get(CONF_DEVICES, [])

            # previously selected devices first (also when currently offline),
            # followed by all other arp table entries sorted by ip address
            labels = {device: f"{device} (not seen)" for device in selected_devices}
            others = []
            for entry in arp_table or []:
                mac = entry.get("mac-address", "").lower()
                if len(mac) < 1:
                    continue

                hostname = (entry.get("hostname") or "").strip("?").strip()
                ip = (entry.get("ip-address") or "").strip()

                labels[mac] = " · ".join(part for part in (hostname, ip, mac) if part)
                if mac not in selected_devices:
                    others.append((_ip_sort_key(ip), mac))

            # a mac can show up with several ips, list it only once
            ordered = list(
                dict.fromkeys(selected_devices + [mac for _, mac in sorted(others)])
            )

            return self.async_show_form(
                step_id="device_tracker",
                errors=errors,
                data_schema=vol.Schema(
                    {
                        vol.Optional(
                            CONF_DEVICES, default=selected_devices
                        ): SelectSelector(
                            SelectSelectorConfig(
                                options=[
                                    SelectOptionDict(value=mac, label=labels[mac])
                                    for mac in ordered
                                ],
                                multiple=True,
                                # dropdown mode renders a searchable combo box
                                mode=SelectSelectorMode.DROPDOWN,
                                sort=False,
                            )
                        ),
                    }
                ),
            )
        self.new_options[CONF_DEVICES] = user_input.get(CONF_DEVICES, [])
        return self.async_create_entry(title="", data=self.new_options)


def _ip_sort_key(ip: str):
    """Sort key ordering IPv4 before IPv6 and numerically within each."""
    try:
        address = ipaddress.ip_address(ip)
        return (address.version, int(address), ip)
    except ValueError:
        return (99, 0, ip)


class InvalidURL(Exception):
    """InavlidURL."""
