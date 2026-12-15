(() => {
  'use strict';

  const $ = (id) => document.getElementById(id);
  const MAX_BYTES = Number(document.body.dataset.maxBytes) || 5 * 1024 * 1024;
  const HIGHLIGHT_LIMIT = 600000; // skip colouring for huge outputs to stay fast
  const SAMPLE = '{"project":"JSONIQ","version":"1.0.0","tags":["json","formatter","validator"],' +
    '"features":{"autoFormat":true,"liveValidation":true,"indent":[2,4]},"rating":4.8,' +
    '"sponsor":null,"greeting":"नमस्ते, 世界 ✓"}';

  const el = {};
  [
    'input', 'inGutter', 'charCount', 'formatBtn', 'validateBtn', 'minifyBtn', 'clearAllBtn', 'indentSelect',
    'customIndent', 'customIndentWrap', 'sortKeys', 'autoFormat', 'statusPill', 'pasteBtn', 'uploadBtn',
    'sampleBtn', 'copyInputBtn', 'clearInputBtn', 'fileInput', 'editor', 'outputTitle', 'copyOutputBtn',
    'downloadBtn', 'emptyState', 'emptyTitle', 'emptyText', 'codeView', 'outGutter', 'outCode',
    'validationView', 'validTitle', 'validText', 'errorReport', 'errType', 'errLocation', 'errMessage',
    'errCode', 'errHint', 'errHintText', 'jumpBtn', 'warnings', 'warningList', 'statChars', 'statLines',
    'statObjects', 'statArrays', 'statKeys', 'statDepth', 'statSize', 'toast', 'themeToggle', 'navToggle',
    'mainNav',
  ].forEach((id) => { el[id] = $(id); });

  const state = { mode: 'formatter', output: '', kind: '', stats: null, error: null, valid: null,
                  controller: null, seq: 0, timer: null, toastTimer: null };

  // ---------- helpers ----------
  const fmt = (n) => Number(n).toLocaleString();
  const escapeHtml = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

  const TOKEN = /("(?:\\.|[^"\\])*")(\s*:)?|\b(true|false|null)\b|(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)|([{}[\],:])/g;
  function highlight(text) {
    // Escape first, then wrap tokens: user content can never become markup.
    return escapeHtml(text).replace(TOKEN, (m, str, colon, lit, num, punc) => {
      if (str) return `<span class="${colon ? 'tk-key' : 'tk-str'}">${str}</span>` +
        (colon ? `<span class="tk-punc">${colon}</span>` : '');
      if (lit) return `<span class="tk-lit">${lit}</span>`;
      if (num) return `<span class="tk-num">${num}</span>`;
      return `<span class="tk-punc">${punc}</span>`;
    });
  }

  function gutterHtml(count, errLine) {
    const parts = new Array(count);
    for (let i = 1; i <= count; i++) parts[i - 1] = i === errLine ? `<span class="err-ln">${i}</span>` : String(i);
    return parts.join('\n');
  }

  function toast(message) {
    el.toast.textContent = message;
    el.toast.classList.add('show');
    clearTimeout(state.toastTimer);
    state.toastTimer = setTimeout(() => el.toast.classList.remove('show'), 2200);
  }

  async function copyText(text, label) {
    if (!text) { toast('Nothing to copy yet'); return; }
    let ok = false;
    try { await navigator.clipboard.writeText(text); ok = true; } catch (e) {
      const ta = document.createElement('textarea');
      ta.value = text; ta.className = 'sr-copy'; ta.setAttribute('readonly', '');
      document.body.appendChild(ta); ta.select();
      try { ok = document.execCommand('copy'); } catch (e2) { ok = false; }
      ta.remove();
    }
    toast(ok ? `${label} copied` : 'Copy failed. Select the text and press Ctrl + C.');
  }

  // ---------- input meta ----------
  function updateMeta(errLine = 0) {
    const value = el.input.value;
    const lines = value.split('\n').length;
    el.charCount.textContent = `${fmt(value.length)} characters · ${fmt(lines)} ${lines === 1 ? 'line' : 'lines'}`;
    el.statChars.textContent = fmt(value.length);
    el.statLines.textContent = fmt(lines);
    el.inGutter.innerHTML = gutterHtml(lines, errLine);
    el.inGutter.scrollTop = el.input.scrollTop;
  }

  function setStatus(kind, error) {
    const pill = el.statusPill;
    pill.className = 'pill';
    if (kind === 'valid') { pill.classList.add('ok'); pill.textContent = 'Valid JSON'; }
    else if (kind === 'invalid') {
      pill.classList.add('bad');
      pill.textContent = error && error.line ? `Invalid · line ${error.line}, column ${error.column}` : 'Invalid JSON';
    } else if (kind === 'busy') { pill.classList.add('idle'); pill.textContent = 'Checking…'; }
    else { pill.classList.add('idle'); pill.textContent = 'Empty'; }
    state.valid = kind === 'valid' ? true : kind === 'invalid' ? false : null;
  }

  // ---------- rendering ----------
  function renderStats() {
    const s = state.stats;
    const dash = '–';
    el.statObjects.textContent = s ? fmt(s.objects) : dash;
    el.statArrays.textContent = s ? fmt(s.arrays) : dash;
    el.statKeys.textContent = s ? fmt(s.keys) : dash;
    el.statDepth.textContent = s ? fmt(s.depth) : dash;
    el.statSize.textContent = s ? (s.bytes < 1024 ? `${s.bytes} B` : `${(s.bytes / 1024).toFixed(1)} KB`) : dash;
  }

  function renderOutput() {
    const validator = state.mode === 'validator';
    const hasOutput = Boolean(state.output);

    el.validationView.hidden = !validator;
    el.emptyState.hidden = validator || hasOutput;
    el.codeView.hidden = validator || !hasOutput;
    el.outputTitle.textContent = validator ? 'Validation' : (state.kind || 'Output');
    el.copyOutputBtn.disabled = el.downloadBtn.disabled = !hasOutput;

    if (validator) {
      el.validationView.className = 'empty validation' + (state.valid === true ? ' ok' : state.valid === false ? ' bad' : '');
      if (state.valid === true) {
        el.validTitle.textContent = 'Valid JSON';
        el.validText.textContent = 'Python’s JSON parser accepted this input. Structure counts are shown below.';
      } else if (state.valid === false) {
        el.validTitle.textContent = 'Invalid JSON';
        el.validText.textContent = 'The details are in the error report below the editors.';
      } else {
        el.validTitle.textContent = 'Nothing to validate yet';
        el.validText.textContent = 'Paste JSON and press Validate JSON. Results update as you type.';
      }
      return;
    }
    if (!hasOutput) {
      const bad = state.valid === false;
      el.emptyTitle.textContent = bad ? 'No output' : 'Nothing to show yet';
      el.emptyText.textContent = bad
        ? 'Fix the error reported below and the output will appear here.'
        : 'Paste JSON on the left and press Format JSON. Valid JSON is formatted automatically.';
      return;
    }
    const lines = state.output.split('\n').length;
    el.outGutter.innerHTML = gutterHtml(lines, 0);
    el.outCode.innerHTML = state.output.length > HIGHLIGHT_LIMIT ? escapeHtml(state.output) : highlight(state.output);
    el.codeView.classList.toggle('wrap', state.kind === 'Minified');
  }

  function showError(err) {
    state.error = err;
    el.errorReport.hidden = false;
    el.errType.textContent = err.type;
    el.errMessage.textContent = err.message;
    el.errLocation.textContent = err.line
      ? `Line ${err.line}, column ${err.column} (character ${err.offset})`
      : 'Not available for this error';
    el.jumpBtn.hidden = !err.line;

    el.errCode.replaceChildren();
    const rows = err.context || [];
    const width = rows.length ? String(rows[rows.length - 1].line).length : 1;
    rows.forEach((row) => {
      const line = document.createElement('div');
      line.className = 'cb-row' + (row.error ? ' is-err' : '');
      const n = document.createElement('span'); n.className = 'n'; n.textContent = String(row.line).padStart(width, ' ');
      const src = document.createElement('span'); src.textContent = row.text;
      line.append(n, src);
      el.errCode.append(line);
      if (row.error) {
        const caret = document.createElement('div'); caret.className = 'cb-row caret';
        const cn = document.createElement('span'); cn.className = 'n';
        const cs = document.createElement('span'); cs.textContent = ' '.repeat(row.caret) + '^';
        caret.append(cn, cs);
        el.errCode.append(caret);
      }
    });
    el.errCode.hidden = rows.length === 0;
    el.errHint.hidden = !err.hint;
    el.errHintText.textContent = err.hint || '';
    updateMeta(err.line || 0);
  }

  function hideError() {
    state.error = null;
    el.errorReport.hidden = true;
  }

  function renderWarnings(list) {
    el.warnings.hidden = list.length === 0;
    el.warningList.replaceChildren(...list.map((w) => {
      const li = document.createElement('li'); li.textContent = w.message; return li;
    }));
  }

  function resetResults() {
    if (state.controller) state.controller.abort();
    hideError(); renderWarnings([]);
    state.output = ''; state.kind = ''; state.stats = null;
    setStatus('empty'); renderStats(); renderOutput(); updateMeta();
  }

  // ---------- API ----------
  function getIndent() {
    const v = el.indentSelect.value;
    if (v !== 'custom') return v;
    return Math.min(8, Math.max(1, parseInt(el.customIndent.value, 10) || 2));
  }

  const ENDPOINTS = { format: '/api/format', validate: '/api/validate', minify: '/api/minify' };

  async function run(action, { auto = false } = {}) {
    const text = el.input.value;
    if (!text.trim()) {
      resetResults();
      if (!auto) { toast('Add some JSON first'); el.input.focus(); }
      return;
    }
    if (state.controller) state.controller.abort();
    const controller = new AbortController();
    state.controller = controller;
    const seq = ++state.seq;
    setStatus('busy');

    let status, data;
    try {
      const res = await fetch(ENDPOINTS[action], {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, signal: controller.signal,
        body: JSON.stringify({ json: text, indent: getIndent(), sort_keys: el.sortKeys.checked }),
      });
      status = res.status;
      data = await res.json().catch(() => null);
    } catch (e) {
      if (e.name === 'AbortError') return;
      setStatus('empty'); toast('Could not reach the server. Is it still running?');
      return;
    }
    if (seq !== state.seq) return; // a newer request superseded this one
    handleResult(action, status, data, auto);
  }

  function handleResult(action, status, data, auto) {
    if (!data) { setStatus('empty'); toast('Unexpected response from the server.'); return; }
    const err = data.error;
    if (status === 422 || (action === 'validate' && data.valid === false)) {
      state.output = ''; state.kind = ''; state.stats = null; renderWarnings([]);
      setStatus('invalid', err); showError(err); renderStats(); renderOutput();
      return;
    }
    if (!data.success) { setStatus('empty'); toast(err ? err.message : 'Something went wrong.'); return; }

    hideError(); updateMeta();
    state.stats = data.stats;
    renderWarnings(data.warnings || []);
    if (action !== 'validate') {
      state.output = data.output;
      state.kind = action === 'minify' ? 'Minified' : 'Formatted';
    }
    setStatus('valid'); renderStats(); renderOutput();
    if (!auto) toast(action === 'validate' ? 'Valid JSON' : `${state.kind} successfully`);
  }

  function autoAction() {
    return state.mode === 'validator' || !el.autoFormat.checked ? 'validate' : 'format';
  }

  // ---------- modes ----------
  function setMode(mode, rerun = true) {
    state.mode = mode;
    document.body.dataset.mode = mode;
    document.querySelectorAll('.nav-link[data-mode]').forEach((b) => {
      if (b.dataset.mode === mode) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current');
    });
    renderOutput();
    if (rerun && el.input.value.trim()) run(autoAction(), { auto: true });
  }

  // ---------- actions ----------
  function jumpToError() {
    const e = state.error;
    if (!e || e.offset == null) return;
    const len = el.input.value.length;
    const start = Math.min(e.offset, len);
    el.input.focus();
    el.input.setSelectionRange(start, Math.min(start + 1, len));
    const style = getComputedStyle(el.input);
    el.input.scrollTop = Math.max(0, (e.line - 3) * (parseFloat(style.lineHeight) || 21));
    el.input.scrollLeft = Math.max(0, (e.column - 20) * (parseFloat(style.fontSize) * 0.6 || 8));
    el.editor.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  }

  function download() {
    if (!state.output) { toast('Nothing to download yet'); return; }
    const blob = new Blob([state.output + '\n'], { type: 'application/json' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `jsoniq-${state.kind === 'Minified' ? 'minified' : 'formatted'}.json`;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    toast('Download started');
  }

  function loadText(text, { format = true } = {}) {
    el.input.value = text;
    el.input.scrollTop = el.input.scrollLeft = 0;
    updateMeta();
    if (format) { setMode('formatter', false); run('format', { auto: true }); }
  }

  async function loadFile(file) {
    if (!file) return;
    if (file.size > MAX_BYTES) { toast(`File is too large. The limit is ${(MAX_BYTES / 1048576).toFixed(0)} MB.`); return; }
    try { loadText(await file.text()); toast(`Loaded ${file.name}`); }
    catch (e) { toast('Could not read that file.'); }
  }

  function clearAll() {
    el.input.value = '';
    resetResults();
    el.input.focus();
  }

  function onInput() {
    updateMeta();
    clearTimeout(state.timer);
    if (!el.input.value.trim()) { resetResults(); return; }
    setStatus('busy');
    state.timer = setTimeout(() => run(autoAction(), { auto: true }), 450);
  }

  // ---------- events ----------
  el.input.addEventListener('input', onInput);
  el.input.addEventListener('scroll', () => { el.inGutter.scrollTop = el.input.scrollTop; });

  el.formatBtn.addEventListener('click', () => { setMode('formatter', false); run('format'); });
  el.minifyBtn.addEventListener('click', () => { setMode('formatter', false); run('minify'); });
  el.validateBtn.addEventListener('click', () => run('validate'));
  el.clearAllBtn.addEventListener('click', clearAll);
  el.clearInputBtn.addEventListener('click', () => { el.input.value = ''; onInput(); el.input.focus(); });
  el.copyInputBtn.addEventListener('click', () => copyText(el.input.value, 'Input'));
  el.copyOutputBtn.addEventListener('click', () => copyText(state.output, state.kind || 'Output'));
  el.downloadBtn.addEventListener('click', download);
  el.sampleBtn.addEventListener('click', () => loadText(SAMPLE));
  el.jumpBtn.addEventListener('click', jumpToError);

  el.pasteBtn.addEventListener('click', async () => {
    try { loadText(await navigator.clipboard.readText()); }
    catch (e) { toast('Clipboard access was blocked. Press Ctrl + V in the input instead.'); el.input.focus(); }
  });
  el.uploadBtn.addEventListener('click', () => el.fileInput.click());
  el.fileInput.addEventListener('change', () => { loadFile(el.fileInput.files[0]); el.fileInput.value = ''; });

  ['dragenter', 'dragover'].forEach((t) => el.editor.addEventListener(t, (e) => { e.preventDefault(); el.editor.classList.add('dragging'); }));
  ['dragleave', 'drop'].forEach((t) => el.editor.addEventListener(t, () => el.editor.classList.remove('dragging')));
  el.editor.addEventListener('drop', (e) => { e.preventDefault(); loadFile(e.dataTransfer.files[0]); });

  const optionChanged = () => { if (el.input.value.trim()) run(state.output || el.autoFormat.checked ? 'format' : 'validate', { auto: true }); };
  el.indentSelect.addEventListener('change', () => { el.customIndentWrap.hidden = el.indentSelect.value !== 'custom'; optionChanged(); });
  el.customIndent.addEventListener('change', optionChanged);
  el.sortKeys.addEventListener('change', optionChanged);
  el.autoFormat.addEventListener('change', () => { if (el.autoFormat.checked) optionChanged(); });

  document.querySelectorAll('.nav-link[data-mode]').forEach((b) => b.addEventListener('click', () => {
    setMode(b.dataset.mode); el.mainNav.classList.remove('open'); el.navToggle.setAttribute('aria-expanded', 'false');
  }));
  document.querySelectorAll('.nav-link:not([data-mode])').forEach((a) => a.addEventListener('click', () => {
    el.mainNav.classList.remove('open'); el.navToggle.setAttribute('aria-expanded', 'false');
  }));
  el.navToggle.addEventListener('click', () => {
    const open = el.mainNav.classList.toggle('open');
    el.navToggle.setAttribute('aria-expanded', String(open));
  });

  el.themeToggle.addEventListener('click', () => {
    const next = document.documentElement.dataset.theme === 'light' ? 'dark' : 'light';
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem('jsoniq-theme', next); } catch (e) { /* ignore */ }
  });

  document.addEventListener('keydown', (e) => {
    const mod = e.ctrlKey || e.metaKey;
    if (mod && e.key === 'Enter') { e.preventDefault(); setMode('formatter', false); run('format'); }
    else if (mod && e.shiftKey && e.key.toLowerCase() === 'c') { e.preventDefault(); copyText(state.output, state.kind || 'Output'); }
  });

  // ---------- init ----------
  updateMeta(); renderStats(); renderOutput();
})();
