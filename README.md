# Power Fingerprint

Identify what is running on a circuit from the shape of its load.

A Home Assistant custom integration for panels with per-circuit power monitoring. It reads any `device_class: power` sensors, whichever integration provides them, and needs no machine learning, cloud service or extra hardware. Install it from HACS ([Installation](#installation)), then read the [first result](#first-result).

## Screenshots

![The Power Fingerprint setup screen with the whole-panel and circuit sensor pickers](docs/images/setup.png)

Setup takes the whole-panel sensor and one sensor per breaker, pre-selected when the energy dashboard names them.

![The setup screen shown when Home Assistant has no power sensors](docs/images/no-sensors.png)

With no power sensors yet, setup says what it needs and checks again on Submit.

![The Power Fingerprint service device page with its sensors](docs/images/device.png)

The service device fed by example power sensors: 80 W of the mains reading is on no monitored circuit. The standby figures fill in as history builds up.

## Installation

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=heidrickla&repository=ha-power-fingerprint&category=integration)

1. Press the button above, then Download in HACS, and restart Home Assistant when it asks.
2. Press this button to start the setup:

[![Open your Home Assistant instance and start setting up Power Fingerprint.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=power_fingerprint)

The setup asks for nothing to be typed:

1. Power Fingerprint: the whole-panel power sensor and the circuit power sensors. They are already selected when your energy dashboard names them (its grid power sensor in a house with no solar or battery, and its individual devices' power sensors), or when the meter that reads the mains also reads circuits that add up to it. Check them and press Submit.
2. Electricity price: shown only when the energy dashboard has no price per kWh. Press Submit to keep 0.13, or enter what you pay.

The Advanced section of the first screen holds the coverage tolerance, the confidence, the breaker-trip probe and the switch/circuit pairs; the defaults fit most panels. If Home Assistant has fewer than two power sensors, the setup says what provides them, and Submit checks again.

Without the buttons: HACS, the three-dot menu, Custom repositories, add `https://github.com/heidrickla/ha-power-fingerprint` as an Integration, download Power Fingerprint and restart; then Settings, Devices & services, Add integration, Power Fingerprint. Manual install: copy `custom_components/power_fingerprint/` into your configuration's `custom_components` folder and restart.

Home Assistant 2026.8 or later, which supplies the Python 3.14 the source uses. The brand images ship inside the integration.

There is no discovery, and there is nothing to discover: this integration reads sensors another integration has already created, so it is added by hand and asks which of those sensors to use. Only one entry is allowed, because a second would count every circuit twice.

Entities group under a single service device. `Download diagnostics` produces a report with entity ids pseudonymised, since entity names describe rooms and appliances and diagnostics files end up in public issue trackers.

Renaming a source sensor on the meter's integration is followed: the circuit list, the switch/circuit pairs, the learned library and this integration's own entities all move with it. Renaming the mains, a circuit or a pair member updates the config entry, which reloads it. Renaming an entity that appears only in the learned library does not reload.

### Requirements

| Requirement | Detail |
|---|---|
| A whole-panel power sensor | Any `device_class: power` sensor reading the mains. |
| At least one circuit power sensor | One per breaker. Leave out phase and total sensors or they are counted twice. Breaker-trip detection reads their long-term statistics, which need `state_class: measurement`. |
| The recorder | Seeds the 24-hour window at startup, supplies history for `learn` and `map_devices`, and hourly statistics for which circuits are watched for trips. Without it the entry still loads, standby figures take a day to mean anything, those two actions refuse with an error saying the recorder is not running, and no circuit is watched for trips until it has 168 hours of live readings since Home Assistant last started or the entry last loaded. |

Setup validates this before the entry is created: a sensor that does not exist, is not reporting a number, or is not in a power unit is refused by name, and the message says whether it was the mains or a circuit that failed. If a sensor's unit later changes to a non-power unit, a repair issue names it.

### Removing it

Settings -> Devices & Services -> Power Fingerprint -> Delete. That removes the entry, its device and every entity, and deletes the fingerprint library in `.storage/power_fingerprint.<entry_id>`. Nothing is left behind; re-adding the integration starts from an empty library.

An automation paused for a probe is recorded to storage before being switched off, and restored at the next startup.

### Reconfiguring

Reconfigure (the entry's own menu) and Configure (the options button) show all seven fields on one form and run the same validation as setup. Reconfigure writes to the entry data and clears any saved options; Configure writes options, which take precedence at runtime. Either one reloads the entry.

### First result

After setup, `sensor.power_fingerprint_unmonitored_load` reads the mains minus the sum of the circuits, in watts, and `binary_sensor.power_fingerprint_ct_coverage_fault` reads `off` while that figure is inside the tolerance. With the example sensors in the device screenshot the unmonitored load reads 80 W. Standby power and cost fill in as history builds up.

Name a fingerprint to get an appliance sensor per circuit:

```yaml
action: power_fingerprint.learn
data:
  circuits: sensor.circuit_21_power
```

The action returns a description of each shape it found; `power_fingerprint.label` gives one a name (see [Learning fingerprints](#learning-fingerprints)).

## Why this is not NILM

Non-intrusive load monitoring tries to pull thirty overlapping appliances out of one meter reading. That is hard, which is why the field uses neural networks.

With a CT on each circuit the separation is already done in hardware. What is left is telling apart the two or three appliances sharing one circuit, which needs a handful of features and no machine learning.


## Entities

Available immediately, with no labelled fingerprints:

| Entity | Meaning |
|---|---|
| `sensor.power_fingerprint_unmonitored_load` | Mains minus the sum of the circuits. The attributes carry the circuits watched for [breaker trips](#breaker-trips) and the last trip. |
| `binary_sensor.power_fingerprint_ct_coverage_fault` | That figure moved outside tolerance. |
| `sensor.power_fingerprint_standby_power` | Total permanent draw, with a per-circuit ranking in the attributes. |
| `sensor.power_fingerprint_standby_annual_cost` | What that costs per year. |
| `binary_sensor.power_fingerprint_state_contradiction` | A switch reports `on` while its circuit draws nothing. |
| `sensor.power_fingerprint_unnamed_candidates` | Learned shapes waiting for a name, described in the attributes, with the [library audit](#library-audit). |
| `binary_sensor.power_fingerprint_silent_appliance` | A named appliance has stopped running when its own history says it should have. |

Every entity belongs to the `Power Fingerprint` service device, so its id carries the device name as a prefix.

After naming a fingerprint, an appliance sensor per circuit reads `idle`, `starting`, the appliance name, or `unknown`. Its id is built from the circuit sensor's own name: a circuit called `Circuit 21 Power` gets `sensor.power_fingerprint_circuit_21_power_appliance`. It is `unavailable` while that circuit's sensor cannot be read.

`unknown` means the circuit is drawing power in a shape no named fingerprint accounts for. That is a signal, not a failure.

### Circuit shown on the device

Once a device is mapped, a Circuit entity appears on that device's own page, next to its switch and its power reading. The attributes record how it was established:

| `established_by` | Meaning |
|---|---|
| `probe` | The integration switched the device and watched a circuit move, or the device stopped answering while its circuit was dead and answered once power was back. See [Outage evidence](#outage-evidence). |
| `breaker` | The device dropped when its circuit went dead. See [Breaker trips](#breaker-trips). |
| `correlation` | It observed the two moving together. |

`confidence` reads `measured` only for a probe that switched the device; any other answer is `inferred`. A weaker answer never replaces a stronger one; an equal one does. An answer naming another circuit that does not replace the current one is kept in `conflicts` on the row, the last five.

| Strength | Answer |
|---|---|
| 4 | `verify_circuit`, `measured` |
| 3 | A trip during which the device's own power meter fell to a tenth (`confirmed`) |
| 2 | `verify_circuit`, `inferred`, or a device that stopped answering during a trip |
| 1 | A device that went unavailable, dead or off during a trip (`suspected`) |
| 0 | Correlation |

A run that resolves nothing never erases a previous answer.

### Filtering by breaker

`power_fingerprint.apply_circuit_labels` adds a label such as `Circuit 23 Study` to each mapped device, so devices can be filtered by breaker anywhere in Home Assistant.

`via_device` would be the natural mechanism, but an integration may only set it on devices it owns and these belong to ZHA or Z-Wave. A device per circuit was rejected because entries named "Circuit 30" beside real devices read as duplicates.

Labels are the user's namespace and no integration API for them is documented, so the service defaults to a dry run, only adds to a device's existing labels, and `remove: true` takes them off.

### Attaching an entity to another integration's device

Returning the target device's `identifiers` in `DeviceInfo` does not merge. On Home Assistant 2026.8 it creates a second, nameless device beside the real one; the registry now carries `composite_device_id` and treats shared identifiers as a composite relationship.

Register with no device and point the entity's registry row at the target in `async_added_to_hass`. `setup_entry` removes nameless devices this integration owns that carry none of its own identifiers.

The id is built from the device name plus the entity name at registration, before the device is attached, so a new Circuit entity supplies the device name itself and arrives as `sensor.porch_lamp_circuit`. A device with no name of its own gives `sensor.circuit`.

An entity keeps the id it was registered with: the registry asks for a suggested id only when it creates a row. An entity registered as `sensor.circuit` is renamed by deleting it and letting the next poll recreate it; the unique id is the same either way, so nothing else moves.

## What people use it for

- Notify when the laundry finishes, with no sensor attached to the machine.
- Find which breaker a device is on.
- Know when a breaker trips, and what went with it.
- See standby draw per circuit, and what it costs.
- Detect a CT coming loose, in either direction.
- Catch a switch reporting `on` while its circuit draws nothing.

### Automation examples

Notify when a named appliance finishes:

```yaml
automation:
  - alias: Laundry is done
    triggers:
      - trigger: state
        entity_id: sensor.power_fingerprint_circuit_21_power_appliance
        from: Dryer
        to: idle
    actions:
      - action: notify.mobile_app_phone
        data:
          message: The dryer has finished.
```

Alert on a persistent coverage fault:

```yaml
automation:
  - alias: CT coverage fault persists
    triggers:
      - trigger: state
        entity_id: binary_sensor.power_fingerprint_ct_coverage_fault
        to: "on"
        for: "00:15:00"
    actions:
      - action: persistent_notification.create
        data:
          title: Panel coverage
          message: >-
            {{ state_attr('sensor.power_fingerprint_unmonitored_load',
            'mains_w') }} W at the mains against
            {{ state_attr('sensor.power_fingerprint_unmonitored_load',
            'circuits_w') }} W across the circuits.
```

Re-learn monthly:

```yaml
automation:
  - alias: Re-learn fingerprints monthly
    triggers:
      - trigger: time_pattern
        hours: "3"
    conditions:
      - condition: template
        value_template: "{{ now().day == 1 }}"
    actions:
      - action: power_fingerprint.learn
        data:
          days: 14
        response_variable: found
```

`learn` replaces a circuit's candidates. Each name already given moves to the nearest new shape within the match tolerance, whatever order the shapes come in. A named shape that did not run in the window is kept. To drop one, rename it to `unnamed_N` before learning.

## Confidence

One setting rather than a dozen thresholds:

| Setting | Effect |
|---|---|
| Cautious | Answers only where the evidence clearly beats coincidence. Roughly half as many placements. |
| Balanced | Default. What the measurements below were taken with. |
| Eager | More placements, some of them wrong. Useful while exploring a panel, not for driving automations. |

It moves step match, margin, correlation, probes required to agree, cluster tightness, absence patience and the breaker-trip eligibility floor together. An unrecognised value falls back to balanced.

The thresholds are not exposed individually because they were derived by measuring against a house with a clamp on every circuit to check answers against, which most installs do not have.

## Controls

Every match rate is reported alongside the score the same test achieves against data shifted in time. `analysis.control()` scores the real alignment, then scores it at several offsets where the same events did not happen.

```
measured 0.91   chance 0.40   lift 0.51   verdict: clear
measured 0.95   chance 0.93   lift 0.02   verdict: chance
```

The lowest of several offsets is used. A three-hour shift still overlaps the house's daily rhythm; nineteen hours does not.

## Breaker trips

Cutting a breaker is the only causal test here. Correlation and probes show that two things move together; a circuit going dead proves a device is fed by it.

The integration watches for trips on its own, from state changes rather than the 30-second poll. A trip needs exactly one watched circuit to fall to the noise floor, 2 W. Devices dropping while every circuit stays live are never a trip, however many drop.

| Condition | Result |
|---|---|
| One eligible circuit falls from above 2 W to 2 W or below | Trip |
| Another circuit falls from above the eligibility floor to 2 W or below, between 30 s before the fall and the close | Refused: a double-pole breaker or a main |
| The circuit's own reading becomes unreadable (`unavailable`, `unknown`, not a number) before it reads above 2 W again | Refused |
| The circuit was not above the eligibility floor 30 s before it fell | Refused |
| A reading that is unreadable, before or after the fall | Nothing |
| Home Assistant started, or the entry loaded, under 5 minutes ago | Nothing |

### Which circuits are watched

A circuit is eligible when its recorded hourly minimum never reached 2 W and stayed above the eligibility floor, over the last 720 hours of the recorder's statistics, with at least 168 hours to judge on. The circuit sensor needs `state_class: measurement` for Home Assistant to keep those statistics. A dedicated appliance circuit reaches the noise floor whenever its appliance is off, which reads exactly like its breaker going, so it is not watched.

The hours of a recorded trip that took devices with it are left out, so a trip does not cost the circuit its eligibility. Any other fall to the floor counts against it for 720 hours: a trip that dropped nothing, a refused one, and one before detection was armed.

| Confidence | Eligibility floor |
|---|---|
| Cautious | 6 W |
| Balanced | 4 W |
| Eager | 3 W |

### What a trip records

The outage runs from the circuit's last live reading to 30 seconds after it reads above 2 W again. A circuit still dead after 2 minutes is reported then, with no end; the end is written when it reads above 2 W again. Entities that were available for the 5 minutes before the last live reading are classified:

| | Meaning |
|---|---|
| `confirmed` | A power meter fell to a tenth of its reading. |
| `suspected` | The entity went `unavailable`. `unknown` does not count. |

Never casualties: the mains sensor, this integration's entities, and every entity on the device of a configured circuit or mains sensor. A casualty is what its own integration marks unavailable inside the window: Wi-Fi and cloud devices within seconds, Zigbee and Z-Wave mains devices after their integration's own timeout, which is longer than an outage of seconds.

Each device gets one assignment on the tripped circuit, `established_by: breaker`, `confidence: inferred`, with the outage times and its entities in the evidence. It goes under the key the device already has an assignment on, else its own power sensor, else its first casualty. A stronger answer is never overwritten (see [Circuit shown on the device](#circuit-shown-on-the-device)).

| Where | What |
|---|---|
| Event `power_fingerprint_breaker_trip` | `circuit`, `start`, `end` (null while still dead), `confirmed`, `suspected`: full lists. Fired again with `amended: true` and `outage` when [outage evidence](#outage-evidence) adds devices. |
| `sensor.power_fingerprint_unmonitored_load` | `breaker_trip_circuits`: the circuits watched now. `last_breaker_trip`: the event's keys, each list capped at 25, with `confirmed_not_shown` and `suspected_not_shown` counting the rest. |
| Diagnostics | Each circuit's eligibility and reason, the last trip with casualties counted, and the last refusal, circuits pseudonymised. |

No notification is created.

```yaml
automation:
  - alias: Breaker tripped
    triggers:
      - trigger: event
        event_type: power_fingerprint_breaker_trip
    actions:
      - action: notify.mobile_app_phone
        data:
          message: >-
            {{ trigger.event.data.circuit }} went dead at
            {{ trigger.event.data.start }};
            {{ (trigger.event.data.confirmed + trigger.event.data.suspected)
            | count }} entities dropped with it.
```

### Outage evidence

Three kinds of device do not go `unavailable` in an outage of minutes. While a trip's incident is open the integration collects evidence for them, and adds it to the trip once power has been back long enough.

| Device | Signal | Casualty when |
|---|---|---|
| Zigbee, mains, with an Identify cluster | Identify with a time of zero, awaited | The request fails while the circuit is dead and the same request is answered after power returns. |
| Z-Wave, mains | The node's ping button; Z-Wave JS marks a node that does not answer `dead` | The node status goes from `alive` to `dead` while the circuit is dead and back to `alive` with the power. |
| `media_player` and `remote` | State, per device: on while any of its media entities is on, off once all are; an unreadable one leaves it unknown | The device goes from on, playing or idle to `off` or `standby` within 30 s of the fall, with no user or parent context, and comes back on with the power. |

| Step | When |
|---|---|
| Zigbee requests, one at a time; Z-Wave pings, one a second | 15 s after the circuit reads dead, until it reads live again |
| The same Zigbee request to each that failed; a ping to each node still dead | 30 s after the circuit reads live, until 120 s after it; an answer after that says nothing |
| Judged | When every device that went down is back, or 120 s after the circuit reads live |

- Nodes and TVs count only if they held their state for the 5 minutes before the fall.
- A Zigbee device that answers while the circuit is dead is recorded in `outage.answered`: fed from elsewhere.
- A request finished within 30 s of the circuit's first live reading says nothing either way; the meter's reading trails the power.
- Battery devices and devices with a lock, cover, valve or alarm panel entity get no request, whether that entity is enabled or disabled.
- A circuit that reads dead again before its incident closes has not returned: the controls wait for the next live reading, requests around the short return say nothing, and probing starts again 15 s after the circuit reads dead again.
- Every casualty is `suspected`: a device that stops answering may have lost its parent router rather than its power. A Zigbee casualty is stored `established_by: probe`, `confidence: inferred`, with `probe_kind: breaker_reachability` in the evidence; Z-Wave and TV casualties are stored `established_by: breaker`. A casualty goes under the key its device already has an assignment on, else its own power sensor, else its first enabled main entity, else its first main entity.
- A refused incident records nothing from its outage. A circuit dead for 6 hours from the fall is not followed to its return. One incident is followed at a time: one that opens while another is followed gets no outage evidence, however long it stays open.
- `Probe devices during a breaker trip` in the configuration turns the requests off; node status and TV state are still read.

The trip gains `outage`: `casualties` with each device's signal and times, `answered`, `indeterminate`, and `recovered` from [`record_breaker_evidence`](#record_breaker_evidence).

## Naming

`power_fingerprint.autolabel` names shapes whose circuit already says what it is, reading the circuit sensor's title and, in preference, the name on the energy dashboard.

It applies a name only where the circuit has exactly one learned shape and its title contains something other than a number. A circuit with several shapes has its suggestion returned rather than applied. It never overwrites a name a person gave.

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

## Actions

Nine actions under `power_fingerprint.`. Every field is optional unless marked required. Where a default reads "confidence setting", leaving the field empty uses the value the [Confidence](#confidence) setting supplies, and a value overrides it for that call only.

### `learn`

Read history for each circuit, group the appliance runs by shape, and store them as candidates. Returns a description of every shape found. Each name already given moves to the nearest new shape within the match tolerance; a named shape that did not run in the window is kept and listed with `kept: true`.

| Field | Default | Meaning |
|---|---|---|
| `circuits` | all configured circuits | Limit to these power sensors. |
| `days` | 7 | Days of history to read, 1 to 30. |
| `threshold` | confidence setting (0.7 / 0.9 / 1.2) | How different two runs must be to count as different appliances. Lower splits more. 0.1 to 5.0. |

### `label`

Turn a candidate into an identification. Only named fingerprints drive entities.

| Field | Default | Meaning |
|---|---|---|
| `circuit` | required | The power sensor the fingerprint was learned on. |
| `current_label` | required | The existing label, for example `unnamed_0`. |
| `new_label` | required | What this appliance actually is. |

### `verify_circuit`

Switch a device and watch which circuit moves. It actuates the device, several times, and always restores its prior state. Only `switch` and `light` entities may be probed. It is an administrator action: a signed-in user who is not an administrator is refused before anything moves. It switches the device and pauses automations as the user who called it, so the logbook names that user. Automations and scripts are unaffected. See [Limits of active probing](#limits-of-active-probing).

| Field | Default | Meaning |
|---|---|---|
| `device` | required | The switch or light to probe. |
| `power_sensor` | the device's own power sensor, found from its device | Lets the ranking check magnitude, not only direction. |
| `probes` | confidence setting (3 / 2 / 1) | How many times to switch it. All probes must agree. 1 to 5. |
| `settle` | 30 | Seconds to wait for the meter after each switch, 10 to 120. Must be at least twice the meter's reporting interval; the action warns when it is not. |
| `pause_automations` | `false` | Switch off automations that reference the device or a circuit for the duration. See [Pausing interfering automations](#pausing-interfering-automations). |
| `force` | `false` | Probe even though the device is carrying a load. |

### `record_breaker_evidence`

Add outage evidence gathered by hand to a recorded trip, stored as [Outage evidence](#outage-evidence) is. Returns the trip.

| Field | Default | Meaning |
|---|---|---|
| `circuit` | required | The trip's circuit. |
| `start` | required | The trip's start, from the event or diagnostics; matched within 1 s. |
| `devices` | none | Per device: `entity`, `signal`, and two times. `zigbee_command` or `zigbee_identify`: `failed_at`, a request that failed with the circuit dead, and `answered_at`, the same device answering with power back. `zwave_node_dead` or `media_off`: `down_at` and `back_at`. |
| `answered` | none | Entities whose devices answered while the circuit was dead. |
| `recovered` | none | Devices that refused requests before the trip and answered after it: `entity`, `failed_at`, `answered_at`. Noted on the trip, never assigned. |

A time that went down before the circuit went dead, or came back more than 30 s before its first live reading, is refused. A `recovered` device must have refused before the fall and answered after the return. `devices` and `recovered` are refused for a trip whose circuit has not read live again; `answered` is not. A second call for the same trip adds to its `outage`: a device sits in one place, a casualty before answered, recovered and indeterminate.

```yaml
action: power_fingerprint.record_breaker_evidence
data:
  circuit: sensor.circuit_7_power
  start: "2026-09-30T23:30:46.655261+00:00"
  devices:
    - entity: light.ceiling_fan_light
      signal: zwave_node_dead
      down_at: "2026-09-30T23:32:01+00:00"
      back_at: "2026-09-30T23:35:34+00:00"
```

### `map_devices`

Correlate every self-metering power sensor against every circuit and record where each device sits. Reports what it could not place as well as what it could.

| Field | Default | Meaning |
|---|---|---|
| `days` | 3 | Days of history to compare, 1 to 14. |
| `step` | measured from the meter's own history | Grid seconds to resample onto, 1 to 300. |
| `min_correlation` | confidence setting (0.65 / 0.50 / 0.35) | Below this a device is left unplaced. Lower places more devices and more of them wrongly. 0 to 1. |

### `correlate`

Line each shape's runs up against the recorder's state changes and return the entities that move with them. Returns a response and changes nothing. See [Names from events](#names-from-events).

| Field | Default | Meaning |
|---|---|---|
| `circuits` | every circuit with a learned shape | Limit to these power sensors. |
| `days` | 7 | Days of history to read, 1 to 30. |
| `window` | 30 | Seconds either side of a run's start or end within which a change counts as a match, 10 to 300. |
| `include_named` | `false` | Also test shapes that already have a name. |
| `limit` | 5 | Suggestions returned per shape, 1 to 20. |

### `set_device_power`

Store what a device is and what it draws, from its specification, for [Names from events](#names-from-events) to judge fits by. Stores to the integration's own library; no response.

| Field | Default | Meaning |
|---|---|---|
| `device_id` | required | The device. |
| `kind` | required unless `remove` | `load`, `switch` or `sensor`. |
| `typical_w`, `max_w` | none | Typical and maximum draw in watts, 0 to 100000. |
| `source` | none | Where the figures came from. |
| `remove` | `false` | Delete the stored rating. |

### `autolabel`

Name every learned shape whose circuit already says what it is. No fields. See [Naming](#naming).

### `apply_circuit_labels`

Add a label naming the circuit to each mapped device, so devices can be filtered by breaker. It writes the label registry and other integrations' device entries, so a signed-in user who calls it must be an administrator. See [Filtering by breaker](#filtering-by-breaker).

| Field | Default | Meaning |
|---|---|---|
| `dry_run` | `true` | Show what would happen and change nothing. |
| `remove` | `false` | Take the circuit labels back off every device instead. |
| `prefix` | `Circuit` | What each label is called before the circuit's name. |

## Configuration

Reconfigure and Configure show all seven on one form. Setup shows the two sensors with the next four in its collapsed Advanced section, and asks for the price last, only when the energy dashboard has none.

| Field | Required | Default | Meaning |
|---|---|---|---|
| Whole-panel power sensor | yes | the energy dashboard's grid power sensor, when nothing else feeds the house | The sensor reading the mains. Its total should be close to the sum of the circuits. |
| Circuit power sensors | yes, at least one | the energy dashboard's individual devices, else the mains meter's other power sensors when they add up to the mains | One per breaker. Leave out phase and total sensors, or they are counted twice. The mains may not also be a circuit. |
| Electricity price per kWh | no | the energy dashboard's price, else 0.13 | Turns standby watts into an annual figure. A price set here beats the dashboard's. |
| Coverage tolerance | no | 5 % | How far the circuits may drift from the mains before a fault is raised. |
| How sure do you want to be? | no | Balanced | See [Confidence](#confidence). |
| Probe devices during a breaker trip | no | on | Sends the requests described in [Outage evidence](#outage-evidence). Neither changes the device. |
| Switch/circuit pairs | no | none | One `switch.entity: sensor.circuit_power` per line, checked for a switch that says on while its circuit draws nothing. |

## How it updates

The coordinator polls the state machine every 30 seconds and keeps a 24-hour rolling window in memory, seeded once from the recorder at startup. It does not query the recorder on every refresh.

30 seconds is the resolution the standby figure needs. The live appliance match reads whatever the meter last published; the meter's own cadence is measured and reported in diagnostics.

Learning and probing are actions you run. Nothing switches anything unless `verify_circuit` is called. During a breaker trip mains Zigbee devices get an Identify with a time of zero and mains Z-Wave nodes a ping, which change nothing; `Probe devices during a breaker trip` turns them off.

Breaker trips are read from state changes as they happen, since an outage of a few seconds falls between two polls. Eligibility is read from the recorder's hourly statistics at startup and every hour.

## Troubleshooting

| Symptom | Cause |
|---|---|
| Every circuit reports zero runs | Usually a unit mismatch. Check the `source` block in diagnostics for `kW`. |
| Coverage fault that never clears | The mains sensor and the circuits are not measuring the same thing. A panel with two units has a total per unit. |
| A circuit listed as silent | Its maximum over 24 hours is under 5 W. Normal for an unused circuit. |
| `learn` returns `no history in window` | The recorder has nothing for that entity in the window. |
| `learn` or `map_devices` fails with "The recorder is not running" | The recorder integration is disabled. Enable it; the entry itself loads without it. |
| A probe returns `suspect` | An automation fired during it. Re-run with `pause_automations: true`. |
| A probe warns about settle time | The meter reports more slowly than the probe waits. |
| Entities unavailable | Every configured source is gone. A single circuit dropping out does not blank the others. |
| One appliance sensor unavailable | Its circuit's sensor is unavailable. The aggregates stay up and the coverage sensor reports the gap. |
| Setup keeps retrying | A configured power sensor has not appeared yet. The integration card names the first one it is waiting for. |
| A circuit is missing from `breaker_trip_circuits` | Diagnostics `breaker.circuits` gives each circuit's reason: its lowest reading, or the hours of history it has. |

```yaml
logger:
  logs:
    custom_components.power_fingerprint: debug
```

## Design notes

Four things in `analysis.py` exist because the obvious approach failed, each with a regression test.

Otsu's method, not a percentile, for the on/off threshold. A percentile assumes a duty cycle. On a furnace at 68% duty the 40th percentile lands inside a run, putting the threshold above the load, and the circuit reports zero runs with no error anywhere.

Events keep their sub-threshold samples. Storing only samples above the threshold pins `floor_w` to the threshold by construction, destroying the feature that separates a washer from a dryer.

Duration and energy are weighted to zero for clustering. With duration counted, one furnace split into four clusters identical in power and differing only in how long each run lasted.

The floor while running is the discriminator. A washer and dryer sharing a circuit have near-identical peaks. The washer drops to near zero between fill, soak and spin; the dryer holds a 350-400 W floor.

### Resolution limit

An appliance shorter than a few reporting intervals is two or three data points and cannot be fingerprinted. At a 6 s reporting interval that covers kettles, microwaves and disposals.

## Meters and units

Two properties of a meter matter, and both are measured rather than assumed. Nothing here is written against a vendor API.

| Property | Why | Handling |
|---|---|---|
| Unit | Every threshold is in watts. `device_class: power` does not constrain the unit. | Converted at ingestion (W, kW, MW, GW, mW, BTU/h). A non-power unit is dropped and named in the log once. |
| Reporting cadence | Sets the step-matching window. | Measured from your own history as the median inter-sample gap. |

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

## Virtual circuits

A workstation tool, `tools/virtual_circuits.py`, not an entity: the integration does not load it. For houses with no per-circuit clamps. It infers large appliances from a whole-house meter: a dryer, an oven, an air conditioner, a well pump, an EV charger. It does not infer lamps.

A load is identified by its on-step and matching off-step. `segment()` is not usable, because it finds runs by watching a trace fall back to idle and a whole-house trace never does.

Level shifts, not adjacent samples. A compressor ramps over half a minute, so a 2 kW load arrives as several smaller deltas and no single one clears the bar. Comparing the median of the samples before a point against the median after sees the ramp as one step.

### The floor is the meter's own noise floor

`--validate` sweeps the floor against a house that also has real clamps and reports the fraction of inferred runs that magnitude-match a real circuit. Raising the floor filters out single appliances rather than noise: what survives is the moments when several loads moved together, and a combination matches no individual circuit. The default is the meter's measured noise floor, with no fixed minimum, since a constant taken from one install destroys accuracy on another.

The pair rate, the fraction of level shifts that find a partner, is not used to tune it: it stays high at floors that match no real circuit.

Detecting an event in the aggregate works. Attributing it to a specific appliance on time and magnitude alone does not. It is reliable above roughly a kilowatt and unreliable below, and best for loads that run by themselves and stop, such as a dryer, an oven or a charger.

### Subtracting self-metering devices

A device that meters itself needs no inference; it is already an exact virtual circuit. `--subtract` removes its trace from the aggregate before inferring.

It is for a metered device that is large against the aggregate, such as a smart-plugged dryer or an EV charger; a lamp changes nothing against a kilowatt aggregate.

## Design choices

No deep learning. The data volumes do not justify it and an unexplainable classifier is worthless once it drives an alert. The most useful feature, the floor while running, came from domain knowledge.

No cloud. Everything runs locally against sensors already in Home Assistant.

## Documentation and licence

| | |
|---|---|
| [docs/development.md](docs/development.md) | Tools, tests and the quality scale. |
| [docs/contributing.md](docs/contributing.md) | How to report a problem or send a change. |
| [CHANGELOG.md](CHANGELOG.md) | What each release changed. |
| [SECURITY.md](SECURITY.md) | Reporting a vulnerability. |
| [LICENSE](LICENSE) | MIT. |

