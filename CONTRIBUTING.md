# Contributing

Thank you for helping. Please read the [safety model](docs/safety/safety-model.md) first: changes that add
an erase path, disable TLS validation, modify network settings or act without confirmation will not be
accepted.

## Development setup

```powershell
py -3.12 -m venv .venv; .venv\Scripts\Activate.ps1
pip install -e .
python -m unittest discover -s tests -t .
node scripts/build/build-frontend.mjs
npm install; npm run typecheck
scripts\build\build-native.cmd        # optional, needs VS 2022 Build Tools
python scripts/development/privacy_scan.py
```

## Log fixtures

Never commit real logs. Write short fixtures by hand that reproduce the pattern, with invented values,
and run the privacy scanner. Use `--terms FILE` with a file **outside** the repository listing your own
names, device names and identifiers.

## Pull requests

- One topic per pull request, with tests for parsers and safety checks.
- Describe how you tested, on which device and Windows version (no identifiers).
- Do not test driver changes or updates on a device that holds data you cannot lose.

By contributing you agree that your contribution is licensed under GPL-3.0-or-later.
