# Reference

Entities, actions and automation examples.

## Entities

Available immediately, with no labelled fingerprints:

| Entity | Meaning |
|---|---|
| `sensor.power_fingerprint_unmonitored_load` | Mains minus the sum of the circuits. The attributes carry the circuits watched for [breaker trips](breaker-trips.md#breaker-trips) and the last trip. |
| `binary_sensor.power_fingerprint_ct_coverage_fault` | That figure moved outside tolerance. |
| `sensor.power_fingerprint_standby_power` | Total permanent draw, with a per-circuit ranking in the attributes. |
| `sensor.power_fingerprint_standby_annual_cost` | What that costs per year. |
| `binary_sensor.power_fingerprint_state_contradiction` | A switch reports `on` while its circuit draws nothing. |
| `sensor.power_fingerprint_unnamed_candidates` | Learned shapes waiting for a name, described in the attributes, with the [library audit](learning.md#library-audit). |
| `binary_sensor.power_fingerprint_silent_appliance` | A named appliance has stopped running when its own history says it should have. |

Every entity belongs to the `Power Fingerprint` service device, so its id carries the device name as a prefix.

After naming a fingerprint, an appliance sensor per circuit reads `idle`, `starting`, the appliance name, or `unknown`. Its id is built from the circuit sensor's own name: a circuit called `Circuit 21 Power` gets `sensor.power_fingerprint_circuit_21_power_appliance`. It is `unavailable` while that circuit's sensor cannot be read.

`unknown` means the circuit is drawing power in a shape no named fingerprint accounts for. That is a signal, not a failure.

### Circuit shown on the device

Once a device is mapped, a Circuit entity appears on that device's own page, next to its switch and its power reading. The attributes record how it was established:

| `established_by` | Meaning |
|---|---|
| `probe` | The integration switched the device and watched a circuit move, or the device stopped answering while its circuit was dead and answered once power was back. See [Outage evidence](breaker-trips.md#outage-evidence). |
| `breaker` | The device dropped when its circuit went dead. See [Breaker trips](breaker-trips.md#breaker-trips). |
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

## Actions

Nine actions under `power_fingerprint.`. Every field is optional unless marked required. Where a default reads "confidence setting", leaving the field empty uses the value the [Confidence](configuration.md#confidence) setting supplies, and a value overrides it for that call only.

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

Switch a device and watch which circuit moves. It actuates the device, several times, and always restores its prior state. Only `switch` and `light` entities may be probed. It is an administrator action: a signed-in user who is not an administrator is refused before anything moves. It switches the device and pauses automations as the user who called it, so the logbook names that user. Automations and scripts are unaffected. See [Limits of active probing](learning.md#limits-of-active-probing).

| Field | Default | Meaning |
|---|---|---|
| `device` | required | The switch or light to probe. |
| `power_sensor` | the device's own power sensor, found from its device | Lets the ranking check magnitude, not only direction. |
| `probes` | confidence setting (3 / 2 / 1) | How many times to switch it. All probes must agree. 1 to 5. |
| `settle` | 30 | Seconds to wait for the meter after each switch, 10 to 120. Must be at least twice the meter's reporting interval; the action warns when it is not. |
| `pause_automations` | `false` | Switch off automations that reference the device or a circuit for the duration. See [Pausing interfering automations](learning.md#pausing-interfering-automations). |
| `force` | `false` | Probe even though the device is carrying a load. |

### `record_breaker_evidence`

Add outage evidence gathered by hand to a recorded trip, stored as [Outage evidence](breaker-trips.md#outage-evidence) is. Returns the trip.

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

Line each shape's runs up against the recorder's state changes and return the entities that move with them. Returns a response and changes nothing. See [Names from events](learning.md#names-from-events).

| Field | Default | Meaning |
|---|---|---|
| `circuits` | every circuit with a learned shape | Limit to these power sensors. |
| `days` | 7 | Days of history to read, 1 to 30. |
| `window` | 30 | Seconds either side of a run's start or end within which a change counts as a match, 10 to 300. |
| `include_named` | `false` | Also test shapes that already have a name. |
| `limit` | 5 | Suggestions returned per shape, 1 to 20. |

### `set_device_power`

Store what a device is and what it draws, from its specification, for [Names from events](learning.md#names-from-events) to judge fits by. Stores to the integration's own library; no response.

| Field | Default | Meaning |
|---|---|---|
| `device_id` | required | The device. |
| `kind` | required unless `remove` | `load`, `switch` or `sensor`. |
| `typical_w`, `max_w` | none | Typical and maximum draw in watts, 0 to 100000. |
| `source` | none | Where the figures came from. |
| `remove` | `false` | Delete the stored rating. |

### `autolabel`

Name every learned shape whose circuit already says what it is. No fields. See [Naming](learning.md#naming).

### `apply_circuit_labels`

Add a label naming the circuit to each mapped device, so devices can be filtered by breaker. It writes the label registry and other integrations' device entries, so a signed-in user who calls it must be an administrator. See [Filtering by breaker](#filtering-by-breaker).

| Field | Default | Meaning |
|---|---|---|
| `dry_run` | `true` | Show what would happen and change nothing. |
| `remove` | `false` | Take the circuit labels back off every device instead. |
| `prefix` | `Circuit` | What each label is called before the circuit's name. |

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
