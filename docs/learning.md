# Learning, naming and mapping

## Learning fingerprints

Two services. Clustering finds the recurring shapes and cannot name them; naming needs someone who knows what is plugged in.

```yaml
# Propose candidates from history. Returns a description of each shape.
action: power_fingerprint.learn
data:
  days: 7
response_variable: found

# Name one.
action: power_fingerprint.label
data:
  circuit: sensor.circuit_21_power
  current_label: unnamed_0
  new_label: Dryer
```

Matching happens on a partial run rather than waiting for it to finish, which works because duration and energy are weighted to zero for identity. Three outcomes: the appliance name, `idle`, or `unknown`.

### Library audit

Two conditions worth a look, reported and never acted on:

| Key | Meaning |
|---|---|
| `duplicate_labels` | One name on two or more shapes of one circuit. `label` renames the first match only, and the shapes share one last-seen time. |
| `small_shapes` | Shapes learned from three runs or fewer, which may be one-off events or fragments of another shape. |

Both appear in the attributes of `sensor.power_fingerprint_unnamed_candidates` (25 rows each, with a `_not_shown` count beyond that), in the `learn` response under `audit`, and in diagnostics with circuits pseudonymised and labels omitted.

### Names from events

`power_fingerprint.correlate` lines each shape's runs up against the recorder's state changes for every entity in the window, and returns per shape the entities whose changes land near its run starts or ends more often than timing alone explains. It reads and suggests; `label` applies a name.

| Step | Rule |
|---|---|
| Series | One per entity and state entered. `unavailable` and `unknown` are skipped, a timestamp state is `fired`, and more than 12 states collapse to `changed`. A device's power sensor gives on and off edges at its on threshold, 5 W at least. A thermostat's `hvac_action` is its own series. Numeric sensors, the circuit's own devices and this integration's entities are left out. |
| Match | A run start or end with a change of the series within `window` seconds. One change serves one run, and a run already going at the first reading or still going at the last has no edge there. |
| Chance | The highest of three: the series' event rate over the window, the series shifted by 3, 7, 13 and 19 hours, and the series shifted by one to three days. The day shifts stop a sensor that keeps the household's hours from scoring. |
| Verdict | The binomial tail of the matched count, times the number of tests (series with two or more events, per edge). `clear` below 0.01 with 3 or more matched and a day shift inside the window (`day_control`), `weak` up to 1. A 1-day request has no day shift and returns only `weak`. |
| Role | `context`: motion, door and other binary sensors, events, buttons, scenes, scripts, people, locks, cameras, device trackers on battery devices. `switch`: lights, switches, fans and thermostats, which carry whatever load is behind them. `meter`: a device's power sensor. `load`: everything else. A stored kind replaces the role. |
| Fit | The device's own meter during the runs it matched, then a stored rating, then the circuit's median step at the entity's events. A device's own meter is its only power sensor; on a device with several, an entity other than a meter has none. |

| Fit | Meaning |
|---|---|
| `fits` | Meter or step 0.5 to 1.5 times the draw, or a draw inside the rating: up to 1.25 times the maximum and at least 0.3 times the typical. |
| `too_small` | The device draws less than the shape: the draw is over 1.25 times its maximum, or its meter or step is under half the draw. |
| `too_large` | The device draws more than the shape: its meter or step is over 1.5 times the draw, or the draw is under 0.3 times its typical. |
| `not_a_load` | A context entity under a shape above 5 W. Motion sensors run on batteries or wall adapters. |
| `upstream` | A meter reading over 1.5 times the draw, such as a whole-house or battery meter. Listed under context. |
| `unknown` | No meter, rating or step to judge by. A thermostat is never judged by the step, since its reports trail the compressor. |

The step reads every event of the series, up to 200 spread across the window, from the minute before the event to the minute starting 15 s after it; at matched events alone it would equal the draw whatever caused the run. A switch's rating can only rule it out, as its draw is the load behind it. One row is listed per device, edge and set of matched runs, on each side: a switch and its meter collapse into one. `draw_w` is the shape's draw above the circuit's floor: `mean`, `peak`, and `start` from the first two readings, where start-up current shows. Above 600 W the shape carries `hint: heating element or motor likelier`. A large incandescent lighting load passes 600 W too, and a light stays a candidate.

`power_fingerprint.set_device_power` stores what a device is and what it draws, from its manufacturer's specification. Correlate reads the manufacturer and model from the device registry and returns them with each suggestion, so the rating can be looked up.

```yaml
action: power_fingerprint.set_device_power
data:
  device_id: "<device id>"
  kind: load
  typical_w: 128
  max_w: 360
  source: "Manufacturer specification"
```

## Naming

`power_fingerprint.autolabel` names shapes whose circuit already says what it is, reading the circuit sensor's title and, in preference, the name on the energy dashboard.

It applies a name only where the circuit has exactly one learned shape and its title contains something other than a number. A circuit with several shapes has its suggestion returned rather than applied. It never overwrites a name a person gave.

## Passive and active together

`map_devices` correlates each self-metering device against every circuit. `verify_circuit` switches a device and watches which circuit moves. Passive covers everything at once but is inference; active is measurement but touches one device at a time.

### Limits of active probing

- Only `switch` and `light` entities are probed. Config and diagnostic entities are refused: a Z-Wave dimmer publishes its settings in the same domain as its load, and flipping `invert_switch` reconfigures the device while moving no current.
- A device currently drawing a sustained load is refused, because switching it off would interrupt whatever is running. An unmetered device that is on is refused rather than guessed at.
- Battery devices are refused: they draw no mains current.
- A single probe never returns `measured`. The defence against coincidence is that independent probes agree, which is vacuous with one.
- The device's own power sensor is discovered automatically. Without it, ranking falls back to which circuit moved most, and on a house with air conditioning the answer is always the air conditioning.

### Pausing interfering automations

`pause_automations: true` switches off automations that reference the probed device or any circuit, using Home Assistant's `referenced_entities`.

An automation is never paused if it touches any entity in these domains, or any sensor with one of these device classes. This is the one list; `verify.py` carries it and `services.yaml` points here.

| Never paused | |
|---|---|
| Domains | `lock`, `alarm_control_panel`, `cover`, `valve`, `water_heater`, `climate`, `siren`, `humidifier`, `vacuum`, `notify`, `persistent_notification`, `device_tracker`, `person` |
| Device classes | `moisture`, `smoke`, `gas`, `carbon_monoxide`, `safety`, `problem`, `tamper` |

The list is a denylist and deliberately broad: the cost of leaving an automation running is a noisier measurement, the cost of pausing the wrong one is a door that stays locked or a leak alert that never fires. Refusals are returned in the action's response, not swallowed.

The pause list is written to storage before anything is switched off, and restored at the next startup if a probe dies mid-run.

## Self-metering devices

Most homes with per-circuit monitoring also have devices that meter themselves. They give labelled fingerprints without asking anyone and support automatic device-to-circuit mapping.

Attribution should be treated as a suggestion. Correlation alone misses a small load on a circuit that swings hundreds of watts, because a 10 W lamp contributes almost nothing to the variance. Step matching recovers most of those, and requiring the winner to beat the runner-up refuses devices that always switch together, such as lights on one switch.

The resampling grid is measured from the meter's own history rather than fixed: a grid coarser than the meter's cadence lets one circuit claim devices from unrelated areas.

### No candidate versus nothing to look at

A device that never switched during the window cannot be placed. Correlation and step matching both work on transitions.

This is a property of the window, not the device. Network gear draws very differently when it starts; it is simply never switched. Such a device reports `no transition in window`.

The test is steps, not spread. A light on 3% of the time has an identical 95th and 5th percentile; slow thermal drift has a wide one.

## Absence detection

The only check here that alerts on too little. A freezer that stopped cycling crosses no threshold.

`learn` records when each shape ran, so every named fingerprint carries its own cadence: median and 90th-percentile gap between runs. Below five runs it records nothing, because four gaps cannot distinguish "runs weekly" from "ran four times and stopped".

`binary_sensor.power_fingerprint_silent_appliance` turns on when a named appliance has been silent for more than its own p90 gap times the confidence setting's patience (3 for Cautious, 2 for Balanced, 1.5 for Eager).

### Blind time is not silence

Unobserved seconds are tracked per circuit and subtracted before judging, from two sources:

| Source | Why |
|---|---|
| A circuit `unavailable` at a poll | One poll interval unobserved. |
| Home Assistant restarted | The whole gap since the last recorded poll. |

When more than half of the silent stretch was unobserved the answer is `unknown`. The `unjudgeable` attribute names which appliances are being declined rather than counted healthy.

Last-seen times are persisted, so a restart does not reset every appliance to "never seen".
