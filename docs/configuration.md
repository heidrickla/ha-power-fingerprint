# Configuration

Setup detail, requirements, every field, the confidence setting, reconfiguring and removal.

## Setup detail

The setup asks for nothing to be typed:

1. Power Fingerprint: the whole-panel power sensor and the circuit power sensors. They are already selected when your energy dashboard names them (its grid power sensor in a house with no solar or battery, and its individual devices' power sensors), or when the meter that reads the mains also reads circuits that add up to it. Check them and press Submit.
2. Electricity price: shown only when the energy dashboard has no price per kWh. Press Submit to keep 0.13, or enter what you pay.

The Advanced section of the first screen holds the coverage tolerance, the confidence, the breaker-trip probe and the switch/circuit pairs; the defaults fit most panels. If Home Assistant has fewer than two power sensors, the setup says what provides them, and Submit checks again.

Without the buttons: HACS, the three-dot menu, Custom repositories, add `https://github.com/heidrickla/ha-power-fingerprint` as an Integration, download Power Fingerprint and restart; then Settings, Devices & services, Add integration, Power Fingerprint. Manual install: copy `custom_components/power_fingerprint/` into your configuration's `custom_components` folder and restart.

Home Assistant 2026.8 or later, which supplies the Python 3.14 the source uses. The brand images ship inside the integration.

There is no discovery, and there is nothing to discover: this integration reads sensors another integration has already created, so it is added by hand and asks which of those sensors to use. Only one entry is allowed, because a second would count every circuit twice.

Entities group under a single service device. `Download diagnostics` produces a report with entity ids pseudonymised, since entity names describe rooms and appliances and diagnostics files end up in public issue trackers.

Renaming a source sensor on the meter's integration is followed: the circuit list, the switch/circuit pairs, the learned library and this integration's own entities all move with it. Renaming the mains, a circuit or a pair member updates the config entry, which reloads it. Renaming an entity that appears only in the learned library does not reload.

![The Power Fingerprint setup screen with the whole-panel and circuit sensor pickers](images/setup.png)

Setup takes the whole-panel sensor and one sensor per breaker, pre-selected when the energy dashboard names them.

![The setup screen shown when Home Assistant has no power sensors](images/no-sensors.png)

With no power sensors yet, setup says what it needs and checks again on Submit.

## Requirements

| Requirement | Detail |
|---|---|
| A whole-panel power sensor | Any `device_class: power` sensor reading the mains. |
| At least one circuit power sensor | One per breaker. Leave out phase and total sensors or they are counted twice. Breaker-trip detection reads their long-term statistics, which need `state_class: measurement`. |
| The recorder | Seeds the 24-hour window at startup, supplies history for `learn` and `map_devices`, and hourly statistics for which circuits are watched for trips. Without it the entry still loads, standby figures take a day to mean anything, those two actions refuse with an error saying the recorder is not running, and no circuit is watched for trips until it has 168 hours of live readings since Home Assistant last started or the entry last loaded. |

Setup validates this before the entry is created: a sensor that does not exist, is not reporting a number, or is not in a power unit is refused by name, and the message says whether it was the mains or a circuit that failed. If a sensor's unit later changes to a non-power unit, a repair issue names it.

## Fields

Reconfigure and Configure show all seven on one form. Setup shows the two sensors with the next four in its collapsed Advanced section, and asks for the price last, only when the energy dashboard has none.

| Field | Required | Default | Meaning |
|---|---|---|---|
| Whole-panel power sensor | yes | the energy dashboard's grid power sensor, when nothing else feeds the house | The sensor reading the mains. Its total should be close to the sum of the circuits. |
| Circuit power sensors | yes, at least one | the energy dashboard's individual devices, else the mains meter's other power sensors when they add up to the mains | One per breaker. Leave out phase and total sensors, or they are counted twice. The mains may not also be a circuit. |
| Electricity price per kWh | no | the energy dashboard's price, else 0.13 | Turns standby watts into an annual figure. A price set here beats the dashboard's. |
| Coverage tolerance | no | 5 % | How far the circuits may drift from the mains before a fault is raised. |
| How sure do you want to be? | no | Balanced | See [Confidence](#confidence). |
| Probe devices during a breaker trip | no | on | Sends the requests described in [Outage evidence](breaker-trips.md#outage-evidence). Neither changes the device. |
| Switch/circuit pairs | no | none | One `switch.entity: sensor.circuit_power` per line, checked for a switch that says on while its circuit draws nothing. |

## Confidence

One setting rather than a dozen thresholds:

| Setting | Effect |
|---|---|
| Cautious | Answers only where the evidence clearly beats coincidence. Roughly half as many placements. |
| Balanced | Default. |
| Eager | More placements, some of them wrong. Useful while exploring a panel, not for driving automations. |

It moves step match, margin, correlation, probes required to agree, cluster tightness, absence patience and the breaker-trip eligibility floor together. An unrecognised value falls back to balanced.

The thresholds are not exposed individually because they were derived by measuring against a house with a clamp on every circuit to check answers against, which most installs do not have.

## Reconfiguring

Reconfigure (the entry's own menu) and Configure (the options button) show all seven fields on one form and run the same validation as setup. Reconfigure writes to the entry data and clears any saved options; Configure writes options, which take precedence at runtime. Either one reloads the entry.

## Removing it

Settings -> Devices & Services -> Power Fingerprint -> Delete. That removes the entry, its device and every entity, and deletes the fingerprint library in `.storage/power_fingerprint.<entry_id>`. Nothing is left behind; re-adding the integration starts from an empty library.

An automation paused for a probe is recorded to storage before being switched off, and restored at the next startup.

## First result

After setup, `sensor.power_fingerprint_unmonitored_load` reads the mains minus the sum of the circuits, in watts, and `binary_sensor.power_fingerprint_ct_coverage_fault` reads `off` while that figure is inside the tolerance. With the example sensors in the device screenshot the unmonitored load reads 80 W. Standby power and cost fill in as history builds up.

Name a fingerprint to get an appliance sensor per circuit:

```yaml
action: power_fingerprint.learn
data:
  circuits: sensor.circuit_21_power
```

The action returns a description of each shape it found; `power_fingerprint.label` gives one a name (see [Learning fingerprints](learning.md#learning-fingerprints)).
