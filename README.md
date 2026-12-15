# JSONIQ

**Paste the chaos. Get the clarity.**

JSONIQ is a developer-focused JSON formatter, validator and minifier. It helps you format messy JSON, identify syntax errors with precise locations, and get helpful suggestions for fixing common mistakes.

### Features

- **Format:** Beautify JSON with customizable indentation.
- **Validate:** Detect invalid JSON with exact error locations.
- **Minify:** Compress JSON into a single line.
- **Error Insights:** View parser errors, code excerpts and helpful suggestions.
- **Syntax Highlighting:** Read JSON with clear formatting and line numbers.
- **Developer Tools:** Copy, download, upload and drag-and-drop JSON.
- **Privacy First:** Your input is processed in memory, never stored or logged.
- **Responsive Design:** Works across desktop and mobile devices.

### Tech Stack

- Python
- Flask
- HTML5
- CSS3
- Vanilla JavaScript

### Run Locally

```bash
git clone <your-repository-url>
cd JSONIQ

python -m venv .venv
.venv\Scripts\Activate.ps1

pip install -r requirements.txt
python app.py
```

Open **http://127.0.0.1:5000** in your browser.

### Run Tests

```bash
python -m pytest
```

### Project Structure

```text
JSONIQ/
├── app.py
├── formatter.py
├── validator.py
├── templates/
├── public/
│   └── static/
│       ├── css/
│       └── js/
├── tests/
├── requirements.txt
└── README.md
```

### Privacy & Security

JSONIQ processes submitted JSON in memory. Your data is never stored or logged. JSON is parsed, never executed.

### Creator

**Jyoti Ranjan Rout**

- GitHub: [@Jyoti-Ranjan-Rout](https://github.com/Jyoti-Ranjan-Rout)
- Instagram: [@theviratvision018](https://instagram.com/theviratvision018)

---

*Built for developers who value clean code and clarity.*
