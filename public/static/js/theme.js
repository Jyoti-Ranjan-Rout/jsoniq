// Runs before first paint so the saved theme never flashes. Dark is the default.
try {
  var saved = localStorage.getItem('jsoniq-theme');
  if (saved === 'light' || saved === 'dark') document.documentElement.dataset.theme = saved;
} catch (e) { /* storage unavailable: keep default */ }
