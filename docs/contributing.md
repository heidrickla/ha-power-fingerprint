# Contributing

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

Install the push hook with `cp tools/hooks/pre-push .git/hooks/pre-push`. Tools, the test layout and the quality scale are in [development.md](development.md).

## What a change must not carry

Real device identifiers, internal host names, addresses, tokens and the names of rooms or people. Test fixtures use generic ids and the documentation address forms the validator allows.
