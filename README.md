# subtitle-notes

**English** · [한국어](README.ko.md)

Turn public YouTube subtitles into clean Markdown notes you can read instead of watching.

Give it a list of video links. It downloads the captions YouTube already shows for each
video, removes auto-caption noise, groups the text into paragraphs, and writes one
note per video plus an index. You can then merge a whole folder into one file to read
on your phone or to hand to an AI model for summarizing.

```text
links.txt  ──►  subnotes fetch  ──►  notes/001_Talk-title_VIDEOID.md
                                     notes/002_...md
                                     notes/INDEX.md
           ──►  subnotes merge  ──►  notes_all.md
```

## Features

- Accepts watch links, `youtu.be` links, Shorts, live links, bare IDs, `.txt` lists and `.csv` lists.
- Picks captions in your language order (default `ko,en`), with optional fallback to
  YouTube's machine translation (`--translate ko`) or any available language (`--any-language`).
- Cleans `[Music]`, `[박수]`, `>>` markers and the repeated lines that rolling auto-captions produce.
- Groups text into readable paragraphs; handles Korean, Japanese and Chinese spacing.
- Markdown (with front matter), plain text or JSON output; optional clickable timestamps.
- Batch mode: one output folder per list file.
- Resumes where it stopped: notes that already exist are skipped.
- Polite by default: 2 workers, a pause between requests, retries with back-off for temporary errors.
- Writes `INDEX.md`, `manifest.json` and `errors.tsv` so you can see what failed and why.

## Install

Python 3.10 or newer.

```bash
git clone https://github.com/makeouthill6666/subtitle-notes.git
cd subtitle-notes
pip install .
```

This installs the `subnotes` command. You can also run it without installing:
`python -m subtitle_notes ...` from the `src` folder.

## Use

### Fetch a few videos

```bash
subnotes fetch https://youtu.be/jNQXAC9IVRw -o notes
```

### Fetch a list

```text
# links.txt — one link per line; text after " #" becomes a note
https://www.youtube.com/watch?v=jNQXAC9IVRw   # Me at the zoo
```

```bash
subnotes fetch -i links.txt -o notes --lang ko,en --timestamps
```

A CSV with a `url` column (and an optional `title` column) works too: `-i links.csv`.

### Fetch many lists at once

Put one list per topic in a folder (see `examples/lists/`):

```bash
subnotes batch my-lists -o notes --workers 2 --sleep 3
```

Each list `my-lists/01_topic-a.txt` becomes the folder `notes/01_topic-a/`.

### Merge a folder into one file

```bash
subnotes merge notes/01_topic-a --title "Topic A"
subnotes merge notes/01_topic-a --split 150000   # parts of about 150k characters
```

### Options

| Option | Meaning | Default |
| --- | --- | --- |
| `-o, --out` | Output folder | `notes` |
| `-l, --lang` | Caption languages in order of preference | `ko,en` |
| `--translate LANG` | If none of those exist, use YouTube's machine translation into LANG | off |
| `--any-language` | If none of those exist, take any caption | off |
| `-f, --format` | `md`, `txt` or `json` | `md` |
| `-t, --timestamps` | Start each paragraph with a timestamp link | off |
| `--max-chars` | Target paragraph length | `700` |
| `-w, --workers` | Parallel downloads | `2` |
| `-s, --sleep` | Seconds between requests per worker | `2` |
| `--retries` | Retries for temporary errors | `2` |
| `--force` | Fetch again even if the note exists | off |
| `--no-titles` | Don't look up titles (uses your notes or the video ID) | off |

## When a video fails

`errors.tsv` and the end of `INDEX.md` list each failure with a reason:

| Reason | What it means |
| --- | --- |
| `transcripts_disabled` | The uploader turned captions off. |
| `no_transcript` | No caption in your languages. Try `--any-language` or `--translate ko`. |
| `video_unavailable`, `age_restricted` | The video can't be read without signing in. This tool does not sign in. |
| `request_blocked`, `ip_blocked` | YouTube is limiting requests from your network. Wait, then run again with a larger `--sleep` and `--workers 1`. Cloud servers are often blocked. |

Running the same command again only fetches what is missing.

## Scope and responsible use

- **Public captions only.** The tool reads captions that YouTube shows to anyone on a public
  video. It never signs in, and it does not support paid or login-only course sites.
  Pull requests that add that will not be merged.
- **Respect copyright.** Captions belong to the people who made the videos. Use the notes for
  your own study and research, and don't republish full transcripts without permission.
- **YouTube's Terms of Service.** This project depends on
  [youtube-transcript-api](https://github.com/jdepoix/youtube-transcript-api) (MIT), which reads
  the same caption data the YouTube web player uses. That interface is not an official API, so
  it can change or break, and automated access may be limited by
  [YouTube's Terms of Service](https://www.youtube.com/t/terms). You are responsible for how
  you use it. Keep the default pacing and don't run it at large scale.
- Titles come from YouTube's public oEmbed endpoint. Use `--no-titles` to skip that request.

This project is not affiliated with or endorsed by YouTube or Google.

## Development

```bash
pip install -e ".[dev]"
python -m pytest -q
```

The tests use fake fetchers and do not need network access. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)
