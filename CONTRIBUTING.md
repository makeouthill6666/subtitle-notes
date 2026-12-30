# Contributing

Thanks for helping. Issues and pull requests are welcome in English or Korean.

## Set up

```bash
git clone https://github.com/makeouthill6666/subtitle-notes.git
cd subtitle-notes
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest -q
```

The tests use fake fetchers and never touch the network, so they run anywhere.

## Good first contributions

- Better paragraph splitting for a language you know (see `src/subtitle_notes/cleaner.py`).
- More sound tags to remove (`_NOISE_RE` in `cleaner.py`).
- New output formats in `src/subtitle_notes/render.py`.

## Scope

This project only reads captions that YouTube shows publicly. Pull requests that
sign in to services, get around paywalls, or download video or audio will not be merged.
