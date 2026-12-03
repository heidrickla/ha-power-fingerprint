# Power Fingerprint

Identify what is running on each circuit of a per-circuit power monitor from the shape of its load, and get breaker-trip, standby-cost and coverage alerts, with no cloud and no machine learning.

![The Power Fingerprint service device page with its sensors](docs/images/device.png)

The service device fed by example power sensors: 80 W of the mains reading is on no monitored circuit. The standby figures fill in as history builds up.

## Install

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=heidrickla&repository=ha-power-fingerprint&category=integration)

Press the button, then Download, and restart Home Assistant when it asks.

Manual install: copy `custom_components/power_fingerprint/` into your configuration's `custom_components` folder and restart Home Assistant.

Then start the setup:

[![Open your Home Assistant instance and start setting up Power Fingerprint.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=power_fingerprint)

## Requirements

| Need | Detail |
|---|---|
| Whole-panel power sensor | Any `device_class: power` sensor reading the mains, from any integration |
| Circuit power sensors | One per breaker, with `state_class: measurement` for breaker-trip detection |
| Recorder | Seeds the 24-hour window and supplies history for `learn` and `map_devices` |
| Home Assistant | 2026.8 or newer |

## Setup

Setup pre-selects the sensors your energy dashboard names, so it usually needs only Submit. The integration takes one entry.

| Field | What to enter |
|---|---|
| Whole-panel power sensor | The sensor reading the mains |
| Circuit power sensors | One per breaker; leave out phase and total sensors |
| Electricity price per kWh | Asked only when the energy dashboard has none; default 0.13 |
| Coverage tolerance (Advanced) | How far the circuits may drift from the mains before a fault, default 5 % |
| How sure do you want to be? (Advanced) | Cautious, Balanced or Eager, default Balanced |
| Probe devices during a breaker trip (Advanced) | On by default: Zigbee Identify and Z-Wave ping requests during a trip, which change nothing |
| Switch/circuit pairs (Advanced) | One `switch.entity: sensor.circuit_power` per line |

After setup, Configure and Reconfigure both show all seven fields on one form and reload the entry.

## What you get

| Kind | Name | What it shows or does |
|---|---|---|
| Sensor | Unmonitored load | Mains minus the sum of the circuits; the watched circuits and last breaker trip in its attributes |
| Binary sensor | CT coverage fault | On while that figure is outside the tolerance |
| Sensor | Standby power, Standby annual cost | Permanent draw with a per-circuit ranking, and what it costs per year |
| Binary sensor | State contradiction | A switch reports on while its circuit draws nothing |
| Sensor | Unnamed candidates | Learned shapes waiting for a name |
| Binary sensor | Silent appliance | A named appliance stopped running on its usual cadence |
| Sensor | `<circuit>` appliance | Per circuit once a fingerprint is named: `idle`, `starting`, the appliance or `unknown` |
| Sensor | Circuit | On a mapped device's own page: the breaker it is fed from |
| Event | `power_fingerprint_breaker_trip` | A breaker tripped, with the devices that went with it |
| Action | `learn`, `label`, `autolabel`, `correlate` | Find recurring shapes and name them |
| Action | `map_devices`, `set_device_power`, `record_breaker_evidence` | Place self-metering devices on circuits |
| Action | `verify_circuit` | Switch a device and watch which circuit moves. Admin only |
| Action | `apply_circuit_labels` | Label each mapped device with its circuit. Admin only |

Admin only means a signed-in user who is not an administrator is refused; automations and scripts run them. Nothing switches a device unless `verify_circuit` is called.

## Example

Learn the shapes on one circuit, then name one:

```yaml
action: power_fingerprint.learn
data:
  circuits: sensor.circuit_21_power
response_variable: found
```

The response describes each shape found, named `unnamed_0`, `unnamed_1` and so on. Give one a name with `power_fingerprint.label` (`circuit: sensor.circuit_21_power`, `current_label: unnamed_0`, `new_label: Dryer`), and `sensor.power_fingerprint_circuit_21_power_appliance` reads `Dryer` while it runs and `idle` after.

## Documentation

| Page | Covers |
|---|---|
| [Configuration](docs/configuration.md) | Setup detail, requirements, every field, the confidence setting, reconfiguring, removal, first result |
| [Reference](docs/reference.md) | Every entity and action with its fields, automation examples |
| [Learning, naming and mapping](docs/learning.md) | Learning fingerprints, naming, correlation, active probing, self-metering devices, absence detection |
| [Breaker trips](docs/breaker-trips.md) | Which circuits are watched, what a trip records, outage evidence |
| [How it works](docs/how-it-works.md) | Polling, meters and units, controls, design notes, virtual circuits |
| [Troubleshooting](docs/troubleshooting.md) | Symptoms, causes, debug logging |
| [Development](docs/development.md) | Reporting a problem, sending a change, tools, tests, quality scale |
| [CHANGELOG.md](CHANGELOG.md) | What each release changed |
| [SECURITY.md](SECURITY.md) | Reporting a vulnerability |
| [Issues](https://github.com/heidrickla/ha-power-fingerprint/issues) | Bug reports and requests |
| [LICENSE](LICENSE) | MIT |
