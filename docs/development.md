# Development

Notes for working on the integration. The user guide is the [README](../README.md).

Report a problem on the [issue tracker](https://github.com/heidrickla/ha-power-fingerprint/issues). For a security issue, follow [SECURITY.md](../SECURITY.md) instead. Include the integration version from `manifest.json`, the Home Assistant version and a diagnostics download, which carries no entity id.

## Sending a change

| Rule | Detail |
|---|---|
| Python 3.14 | The source and `tools/validate_local.py` use 3.14 syntax. Home Assistant 2026.8 or later supplies it. |
| Lint and format | `ruff check .` and `ruff format --check .`, with the ruff version pinned in `pyproject.toml`. |
| Types | `mypy custom_components/power_fingerprint` passes with the strict block in `pyproject.toml`. |
| Tests | `python -m pytest tests -q`. A change to behavior comes with a test that fails without it; coverage stays above 95 %. |
| Offline gate | `python3.14 tools/validate_local.py` passes. It checks the manifest, translations, services, the quality scale file and that nothing private is in the tree or the commits. |
| Pure modules | `analysis`, `fingerprint`, `attribution`, `verify`, `virtual`, `breaker`, `outage` and `correlate` import nothing from Home Assistant and import none of each other, so the tools can load them by path. |
| Version | `manifest.json` and `const.VERSION` carry the same number; a change that ships bumps both and adds a [CHANGELOG](../CHANGELOG.md) entry. |
| Commits | [Conventional Commits](https://www.conventionalcommits.org/): `type(scope): description`. |

Install the push hook with `cp tools/hooks/pre-push .git/hooks/pre-push`; the [Tests](#tests) section covers it.

A change must not carry real device identifiers, internal host names, addresses, tokens or the names of rooms or people. Test fixtures use generic ids and the documentation address forms the validator allows.

## Tools

Development scripts in `tools/`, run from a workstation. Most read the REST API; `labelled_set.py` reads exported traces. They load the pure modules by path and need no Home Assistant install.

The REST tools read `HA_URL` and `HA_TOKEN` and verify the install's certificate. `HA_INSECURE=1` accepts a self-signed one.

| Script | Purpose |
|---|---|
| `identify.py` | Segment and cluster history for one circuit. |
| `attribute.py` | Map self-metering devices to circuits. |
| `virtual_circuits.py` | Infer appliances from a whole-house meter, with `--validate` against real clamps. |
| `one_appliance.py` | Test whether the mains contains one known circuit's runs, with its chance baseline. |
| `validate_local.py` | The offline half of the HACS and hassfest checks. |
| `hooks/pre-push` | Runs `validate_local.py` at push time. Copy it to `.git/hooks/`. |
| `make_brand.py` | Generate and size-check the brand images. |
| `labelled_set.py` | Build a labelled set of runs from exported recorder history, freeze it by hash, and score matching changes on it. |

### Labelled set

`labelled_set.py` reads one exported trace per entity; its docstring gives the recorder query. Labels come from outside the matcher:

| Source | A run is labelled |
|---|---|
| `dedicated` | On a breaker that feeds one appliance, every run is that appliance. |
| `declared`, `probe` | A metered device whose own on-stretch starts and ends with the run, at a matching draw. A run it reads off for throughout lists it as absent; unread time is neither. |
| `summed` | The sum of two dedicated circuits' traces, labelled by which one ran, or both. |

Device labels are counted again with each device trace shifted by 3, 7, 13 and 19 hours, which gives what coincidence alone labels. Runs split by start time into fit (14 days), tune (6) and held-out (the rest). `score` learns on fit, names each shape by its labelled members, and counts correct, wrong, unknown and partial answers per circuit, per run or with `--live` at every poll the coordinator would make. A wrong answer counts twice against a correct one.

## Quality scale

Built to Home Assistant's Integration Quality Scale, tracked rule by rule in [`quality_scale.yaml`](../custom_components/power_fingerprint/quality_scale.yaml) with a reason on every exemption.

Every rule is `done` or `exempt` with a written reason, and the file says which. `test-coverage` is `done`: coverage is over 99% of `custom_components/power_fingerprint` and the build fails below 95%.

The GitHub `Tests` workflow runs both test suites under coverage with that gate, mypy with the full strict block and the offline validator on every push, against Home Assistant 2026.8.3 on Python 3.14. `tools/validate_local.py` checks the file against the pinned rule list, refuses to let `manifest.json` claim a tier, and refuses `test-coverage: done` if the workflow ever loses the gate.

The scale is a core-integration concept. A custom integration builds to the rules and is not scored.

## Tests

```bash
python -m pytest tests/ -q
python3.14 tools/validate_local.py
```

`tools/validate_local.py` is 3.14 source and reports a SyntaxError under an older interpreter. `tools/hooks/pre-push` runs it at push time and picks its interpreter by version; install it with `cp tools/hooks/pre-push .git/hooks/pre-push`.

342 tests cover the pure modules - `analysis`, `fingerprint`, `attribution`, `verify`, `virtual`, `breaker`, `outage`, `correlate` - and `tools/labelled_set.py`, which import nothing from Home Assistant and are loaded by path, so they run on a bare checkout.

`tests/fixtures/breaker_trips.json` holds recorder windows from one install with every entity id replaced by a generic one: a 7-second breaker flip, a Home Assistant restart, one integration dropping 22 entities with no circuit moving, eight appliance circuits reaching the noise floor, and 720 hourly minima per circuit. `tests/test_breaker_replay.py` replays them through the trip detector.

`tools/validate_local.py` also refuses a development host or device in the published tree and in the commits a push carries, message included. Five rules:

| Rule | What it refuses | Where it runs |
|---|---|---|
| address | A literal inside the CIDRs pinned in `tools/_netblocks.py`, IPv4 and IPv6. | Every run. |
| URL host | A URL whose host is one of those addresses or ends in a private suffix. | Every run. |
| private suffix | A bare host ending in a suffix from the pinned list, such as `.lan` or `.internal`. | Every run. |
| device identifier | A MAC, EUI-48 or EUI-64 literal with a vendor OUI. Locally administered addresses and the pinned documentation forms are exempt. | Every run. |
| bare name | A development host named in prose. The names come from `PF_INTERNAL_HOSTS`, the gitignored `.internal-hosts` or the git remotes. | A workstation run. |

Neither workflow supplies the names, so the bare-name rule is a workstation gate and the CI run says so. The reason is not the printed string, which is redacted under `CI`: a report names the file and the line, which on a public repository locates the string either way, and a repository secret would be a second copy of the names outside the network. In a fresh clone with `CI=true` and no names the run exits 0, with a note naming `PF_INTERNAL_HOSTS` and stating which rules the result covers.

The commit half reads `PF_PUSH_RANGE`, which the GitHub `Tests` workflow sets from the push event; the forge's validator runs on dispatch, which names no earlier commit, so it sets none. A range derived from the tracking branch answers on a workstation and cannot answer in CI, where a checkout points that branch at the commit it checked out; a derived range that reads nothing is reported as coverage the run did not have rather than as a count of zero.

A match under `CI` prints the file, the line and the rule with the matched text replaced by `[redacted]`. A local run prints the match. Each matcher fires on a control line built at runtime first, and the redaction is controlled the same way, so a clean result is a matcher that matched rather than one that stopped working.

278 more in `tests/ha/` cover the Home Assistant layer.

| Area | What is covered |
|---|---|
| Entry lifecycle | Setup, unload and removal; the store goes with the entry. |
| Flows | Config, reconfigure and options, each validation refusal followed by a recovery to a created entry; the sensors setup pre-selects and the ones it will not guess, the Advanced section, the price step and the check-again step. |
| Entities | Derived values, availability, device grouping, the appliance sensor following its circuit, the diagnostics download carrying no entity id. |
| Store | Evidence strength deciding which answer stands and the conflicts kept, `measured` reserved for probes on write and on the minor-2 migration, amendments to a trip adding up, device ratings kept across a reload and absent from a minor-2 store, and the rename migration. |
| Dashboard | The energy dashboard reader, price and power sensors, against every shape the energy schema has had. |
| Coordinator | The recorder seed, blind-time accounting behind the absence alert, and unit conversion at ingestion. |
| Actions | All nine driven end to end, the history actions against recorded history, including the probe's restore path, its five refusals and the automations it pauses, and `record_breaker_evidence`'s timing refusals, its refusal of casualties on a trip with no return, a second import adding to the first, and `correlate`'s roles, fits and context list against recorded state changes, ratings and stored kinds. |
| Breaker trips | One assignment per device and the event, arming after startup, eligibility from statistics, what is excluded as a casualty, a probe never overwritten. |
| Outage evidence | A trip with a Zigbee device, a Z-Wave node and a TV on a measured trip's timings; a TV switched off by a person; a node that never comes back; a refused incident; a circuit dead past the limit; a second trip during an outage; probing off; an unload mid-outage; a request that hangs; discovery leaving out battery and lock devices, enabled or disabled; reading a failed request by its cause; a return near the dead limit; a return that does not hold, before and after the first probe; the controls cut off at the window's end; one media entity going off, and one unreadable; a device with its main entity disabled; an incident opened during a run. |

They skip when the harness is absent. On Windows `tests/winposix.py` supplies `fcntl` and `resource`, releases `socketpair` from the harness's socket block, and selects the selector event loop. `pyproject.toml` loads it with `-p tests.winposix`, before the harness plugin reaches the `fcntl` import.

GitHub Actions runs both suites on every push under one coverage measurement and fails the build below 95%. It is 99%.
