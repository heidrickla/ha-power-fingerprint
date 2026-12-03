# Troubleshooting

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
