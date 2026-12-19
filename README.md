Check one saved ORCID https URI against the published checksum loop.

[![Checks](https://github.com/bde-labs/orcid-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/orcid-check/actions/workflows/checks.yml)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue)
![Zero dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen)
![MIT](https://img.shields.io/badge/license-MIT-blue)

## Quickstart

Run directly with uvx:

```sh
uvx --from git+https://github.com/bde-labs/orcid-check orcid-check samples/clean.txt
```

Or install with pipx:

```sh
pipx install git+https://github.com/bde-labs/orcid-check
orcid-check samples/clean.txt
```

From a checkout, run:

```sh
python3 -B -m orcid_check samples/clean.txt
```

The clean sample prints:

```text
orcid 0000-0000-0000-0001
```

## What it checks

The tool reads one saved URI and checks its shape and check digit. Errors are reported as a single line.

## Scope and non-goals

The tool does not contact a registry or test assignment blocks. It does not accept `http` or a 16-digit form with the hyphens removed.

## Contributing

Issues, fixtures, and pull requests are welcome. Run `bash check` before submitting changes.
