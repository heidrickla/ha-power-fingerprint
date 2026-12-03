# Breaker trips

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

## Which circuits are watched

A circuit is eligible when its recorded hourly minimum never reached 2 W and stayed above the eligibility floor, over the last 720 hours of the recorder's statistics, with at least 168 hours to judge on. The circuit sensor needs `state_class: measurement` for Home Assistant to keep those statistics. A dedicated appliance circuit reaches the noise floor whenever its appliance is off, which reads exactly like its breaker going, so it is not watched.

The hours of a recorded trip that took devices with it are left out, so a trip does not cost the circuit its eligibility. Any other fall to the floor counts against it for 720 hours: a trip that dropped nothing, a refused one, and one before detection was armed.

| Confidence | Eligibility floor |
|---|---|
| Cautious | 6 W |
| Balanced | 4 W |
| Eager | 3 W |

## What a trip records

The outage runs from the circuit's last live reading to 30 seconds after it reads above 2 W again. A circuit still dead after 2 minutes is reported then, with no end; the end is written when it reads above 2 W again. Entities that were available for the 5 minutes before the last live reading are classified:

| | Meaning |
|---|---|
| `confirmed` | A power meter fell to a tenth of its reading. |
| `suspected` | The entity went `unavailable`. `unknown` does not count. |

Never casualties: the mains sensor, this integration's entities, and every entity on the device of a configured circuit or mains sensor. A casualty is what its own integration marks unavailable inside the window: Wi-Fi and cloud devices within seconds, Zigbee and Z-Wave mains devices after their integration's own timeout, which is longer than an outage of seconds.

Each device gets one assignment on the tripped circuit, `established_by: breaker`, `confidence: inferred`, with the outage times and its entities in the evidence. It goes under the key the device already has an assignment on, else its own power sensor, else its first casualty. A stronger answer is never overwritten (see [Circuit shown on the device](reference.md#circuit-shown-on-the-device)).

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

## Outage evidence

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

The trip gains `outage`: `casualties` with each device's signal and times, `answered`, `indeterminate`, and `recovered` from [`record_breaker_evidence`](reference.md#record_breaker_evidence).
