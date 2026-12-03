# How it works

## Why this is not NILM

Non-intrusive load monitoring tries to pull thirty overlapping appliances out of one meter reading. That is hard, which is why the field uses neural networks.

With a CT on each circuit the separation is already done in hardware. What is left is telling apart the two or three appliances sharing one circuit, which needs a handful of features and no machine learning.

## How it updates

The coordinator polls the state machine every 30 seconds and keeps a 24-hour rolling window in memory, seeded once from the recorder at startup. It does not query the recorder on every refresh.

30 seconds is the resolution the standby figure needs. The live appliance match reads whatever the meter last published; the meter's own cadence is measured and reported in diagnostics.

Learning and probing are actions you run. Nothing switches anything unless `verify_circuit` is called. During a breaker trip mains Zigbee devices get an Identify with a time of zero and mains Z-Wave nodes a ping, which change nothing; `Probe devices during a breaker trip` turns them off.

Breaker trips are read from state changes as they happen, since an outage of a few seconds falls between two polls. Eligibility is read from the recorder's hourly statistics at startup and every hour.

## Meters and units

Two properties of a meter matter, and both are measured rather than assumed. Nothing here is written against a vendor API.

| Property | Why | Handling |
|---|---|---|
| Unit | Every threshold is in watts. `device_class: power` does not constrain the unit. | Converted at ingestion (W, kW, MW, GW, mW, BTU/h). A non-power unit is dropped and named in the log once. |
| Reporting cadence | Sets the step-matching window. | Measured from your own history as the median inter-sample gap. |

## Controls

Every match rate is reported alongside the score the same test achieves against data shifted in time. `analysis.control()` scores the real alignment, then scores it at several offsets where the same events did not happen.

```
measured 0.91   chance 0.40   lift 0.51   verdict: clear
measured 0.95   chance 0.93   lift 0.02   verdict: chance
```

The lowest of several offsets is used. A three-hour shift still overlaps the house's daily rhythm; nineteen hours does not.

## Design notes

Four things in `analysis.py` exist because the obvious approach failed, each with a regression test.

Otsu's method, not a percentile, for the on/off threshold. A percentile assumes a duty cycle. On a furnace at 68% duty the 40th percentile lands inside a run, putting the threshold above the load, and the circuit reports zero runs with no error anywhere.

Events keep their sub-threshold samples. Storing only samples above the threshold pins `floor_w` to the threshold by construction, destroying the feature that separates a washer from a dryer.

Duration and energy are weighted to zero for clustering. With duration counted, one furnace split into four clusters identical in power and differing only in how long each run lasted.

The floor while running is the discriminator. A washer and dryer sharing a circuit have near-identical peaks. The washer drops to near zero between fill, soak and spin; the dryer holds a 350-400 W floor.

### Resolution limit

An appliance shorter than a few reporting intervals is two or three data points and cannot be fingerprinted. At a 6 s reporting interval that covers kettles, microwaves and disposals.

## Design choices

No deep learning. The data volumes do not justify it and an unexplainable classifier is worthless once it drives an alert. The most useful feature, the floor while running, came from domain knowledge.

No cloud. Everything runs locally against sensors already in Home Assistant.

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
