"""Fixtures for the Home Assistant layer tests.

These run against Home Assistant, in CI and on a Windows workstation alike.
`tests/winposix.py` supplies what Windows does not have: the `fcntl` and
`resource` modules, an escape for the socket pair the ProactorEventLoop builds
its self-pipe from, and the selector loop aiodns needs. It is loaded by
`-p tests.winposix` from `pyproject.toml`, early enough for the first two, and
`install_ha_layer_shims()` below installs the last two.

They skip when the harness is absent, so the pure-module suite one level up
still runs on a bare checkout and the default run does not imply coverage that
does not exist.

THIS CONFTEST LIVES IN ITS OWN DIRECTORY ON PURPOSE.

It declares an autouse fixture that pulls in Home Assistant machinery. A pytest
conftest applies to everything at or below its directory, so with this file in
`tests/` the fixture attached itself to the pure-module tests too and errored
every one of them at setup. Keeping it beside only the tests that need it is
what stops that.

The pure modules (analysis, fingerprint, attribution, verify) are tested one
level up, without Home Assistant at all, and load their targets by path.
"""

import asyncio
from datetime import timedelta
from unittest.mock import patch

import pytest

# Skips this whole directory when Home Assistant is not installed, so the
# pure-module suite one level up still runs on a bare checkout.
pytest.importorskip("pytest_homeassistant_custom_component")

from tests.winposix import install_ha_layer_shims

install_ha_layer_shims()

from homeassistant.core import State
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.power_fingerprint.const import (
    CONF_CIRCUITS,
    CONF_MAINS,
    CONF_PAIRS,
    CONF_PRICE,
    CONF_TOLERANCE,
    DOMAIN,
)

MAINS = "sensor.mains_power"
CIRCUIT_A = "sensor.circuit_a_power"
CIRCUIT_B = "sensor.circuit_b_power"


@pytest.fixture(autouse=True)
async def enable_event_loop_debug() -> None:
    """The plugin's loop checks without the call stack every future would record.

    set_debug switches on the checks for callbacks on the wrong thread. get_debug is
    what each new future and task asks before it walks the stack, a third of a run.
    """
    loop = asyncio.get_running_loop()
    loop.set_debug(True)
    loop.get_debug = lambda: False  # type: ignore[method-assign]


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Required for Home Assistant to load a custom component in tests."""
    return


@pytest.fixture
def config_entry():
    return MockConfigEntry(
        domain=DOMAIN,
        title="Power Fingerprint",
        unique_id=DOMAIN,
        data={
            CONF_MAINS: MAINS,
            CONF_CIRCUITS: [CIRCUIT_A, CIRCUIT_B],
            CONF_PRICE: 0.13,
            CONF_TOLERANCE: 5.0,
            CONF_PAIRS: "",
        },
    )


@pytest.fixture
def powered(hass):
    """Put a plausible panel on the state machine.

    Circuits sum to 150 W against a 155 W mains reading - a 5 W remainder, well
    inside tolerance, so the coverage sensor should read healthy.
    """

    def _set(mains=155.0, a=100.0, b=50.0):
        for entity, value in ((MAINS, mains), (CIRCUIT_A, a), (CIRCUIT_B, b)):
            hass.states.async_set(
                entity,
                value,
                {
                    "device_class": "power",
                    "state_class": "measurement",
                    "unit_of_measurement": "W",
                },
            )

    _set()
    return _set


class _Recorder:
    """Stands in for the recorder instance the actions ask for a job.

    Runs the query function inline rather than on a thread: the fake history
    is a dict lookup, and a real executor job would need a real recorder.
    """

    async def async_add_executor_job(self, func, *args):
        return func(*args)


@pytest.fixture
def history():
    """Answer every recorder history query from traces the test supplies.

    Both the coordinator's startup seed and the learn/map actions go through
    `history.get_significant_states`, so patching it there drives the real
    code path in both - including the unit conversion, the downsampling and
    the minimal-response filtering.

    Yields a dict of entity id to (timestamp, value) rows, or (timestamp,
    value, attributes) where the attributes matter. Power values are stated in
    watts and read back through whatever unit the live state declares, which
    is how the integration itself reads them. A query with `no_attributes`
    gets none, as the recorder answers it.
    """
    traces = {}

    def _significant_states(hass, start, end, entity_ids=None, **kwargs):
        out = {}
        keep = not kwargs.get("no_attributes", False)
        for entity in entity_ids or []:
            rows = traces.get(entity)
            if not rows:
                continue
            out[entity] = [
                State(
                    entity,
                    str(row[1]),
                    row[2] if keep and len(row) > 2 else {},
                    last_changed=row[0],
                    last_updated=row[0],
                )
                for row in rows
                if start <= row[0] <= end
            ]
        return out

    with (
        patch(
            "homeassistant.components.recorder.history.get_significant_states",
            _significant_states,
        ),
        patch("homeassistant.helpers.recorder.get_instance", return_value=_Recorder()),
    ):
        yield traces


@pytest.fixture
def cycling():
    """Build a trace of one appliance cycling, as the recorder would keep it.

    Long enough runs and gaps for `segment` to find discrete events and for
    `cadence` to learn a rhythm from when they happened.
    """

    def _build(watts, idle=2.0, runs=8, step_s=30, hours_apart=2):
        rows = []
        stamp = dt_util.utcnow() - timedelta(hours=runs * hours_apart)
        for _ in range(runs):
            for _ in range(4):
                rows.append((stamp, idle))
                stamp += timedelta(seconds=step_s)
            for _ in range(10):
                rows.append((stamp, watts))
                stamp += timedelta(seconds=step_s)
            for _ in range(4):
                rows.append((stamp, idle))
                stamp += timedelta(seconds=step_s)
            stamp += timedelta(hours=hours_apart) - timedelta(seconds=18 * step_s)
        return rows

    return _build
