# JSONIQ

A JSON formatter, validator and minifier for developers. Python's own `json` parser is the source of truth, and invalid input gets an exact line, column and code excerpt instead of a bare "Invalid JSON".

Stack: Flask, HTML5, CSS3 and vanilla JavaScript. No frontend frameworks.

## Run locally

Requires Python 3.9 or newer.

```bash
# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

```powershell
# Windows (PowerShell)
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
python app.py
```

Open http://127.0.0.1:5000.

## Run the tests

```bash
python -m pytest
```

## Features

- Format with 2 spaces, 4 spaces, tabs or a custom 1 to 8 spaces; optional alphabetical key sorting.
- Minify to a single line. Unicode is preserved, never escaped.
- Live validation and optional auto format (450 ms debounce).
- Error report: type, line, column, character offset, parser message, the offending line with a caret, and a **Go to error** button.
- Suggestions are labelled as guesses and kept separate from the parser's facts. Input is never modified.
- Warnings for duplicate keys, which JSON parsers silently collapse.
- Statistics: characters, lines, objects, arrays, keys, depth, size.
- Syntax highlighting with line numbers, copy, download, paste, upload (or drag and drop), sample data.
- Shortcuts: `Ctrl/Cmd + Enter` formats, `Ctrl/Cmd + Shift + C` copies the output.
- Dark-first theme with a light toggle; responsive down to phones.

## API

All endpoints take `POST` with a JSON body: `{"json": "<text>", "indent": 2, "sort_keys": false}`.
`indent` is 1 to 8 or `"tab"`, and is ignored by `/api/minify` and `/api/validate`.

| Endpoint | Valid JSON | Invalid JSON |
| --- | --- | --- |
| `/api/format` | `200` with `output`, `stats`, `warnings` | `422` with `error` |
| `/api/minify` | `200` with `output`, `stats`, `warnings` | `422` with `error` |
| `/api/validate` | `200` with `valid: true`, `stats`, `warnings` | `200` with `valid: false`, `error` |

Other statuses: `400` for bad requests (empty input, wrong types, bad indent), `413` when the body exceeds the limit, `500` for unexpected errors (generic message, no internals).

Error object:

```json
{
  "type": "JSONDecodeError",
  "message": "Expecting ',' delimiter",
  "line": 3, "column": 3, "offset": 22,
  "context": [{"line": 3, "text": "  \"age\": 19", "error": true, "caret": 2}],
  "hint": "A comma may be missing after the \"Virat\" value."
}
```

`type`, `message`, `line`, `column` and `offset` come from the parser. `hint` is a heuristic suggestion. When the parser runs off the end of the input (a missing closing bracket), `line` and `column` point just after the last character, and the raw parser values are in `parser`.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `JSONIQ_MAX_BYTES` | `5242880` | Maximum request size in bytes |
| `JSONIQ_GITHUB_URL` | creator's GitHub profile | Target of the header GitHub link |
| `PORT` | `5000` | Dev server port |
| `FLASK_DEBUG` | off | Set to `1` for debug mode |

No secrets are used. For production, run behind a WSGI server, for example `pip install gunicorn && gunicorn app:app`.

## Deploy on Vercel

```bash
npm i -g vercel
vercel          # preview deployment
vercel --prod   # production
```

Or push to GitHub and import the repo at vercel.com/new. Vercel detects `app.py` and its `app` object automatically. Static files live in `public/static/` because Vercel serves `public/` from its CDN and ignores Flask's own static folder. In the Vercel dashboard, add the environment variable `JSONIQ_MAX_BYTES=4000000` so the limit stays under Vercel's request-body cap (about 4.5 MB; check the current limit in their docs).

## Privacy and security

- Submitted JSON is processed in memory per request. It is never stored or logged.
- JSON is only parsed, never executed. All user content is HTML-escaped before display.
- A Content Security Policy, `nosniff`, `no-referrer` and `X-Frame-Options` headers are set; external links use `rel="noopener noreferrer"`.

## Known limits

- Numbers pass through Python floats, so very high-precision decimals can lose precision on output.
- Duplicate keys keep the last value (and you are warned).
- `NaN` and `Infinity` are rejected because they are not valid JSON.
- Syntax colouring is skipped for outputs over 600,000 characters to keep the page fast.
- Google Fonts load from the web; without internet the page falls back to system fonts.

## Structure

```
app.py          Flask app and API routes
formatter.py    format and minify
validator.py    parsing, stats and error reporting
templates/      index.html
public/static/  css/style.css, js/script.js, js/theme.js (public/ is where Vercel serves static files)
tests/          formatter, validator and API tests
```
