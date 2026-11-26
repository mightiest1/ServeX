(() => {
  const $ = (id) => document.getElementById(id);
  let currentUrl = '';
  let timer;
  function toast(message) { const node = $('toast'); node.textContent = message; node.classList.add('show'); clearTimeout(timer); timer = setTimeout(() => node.classList.remove('show'), 2400); }
  function validTable(value) { return /^[A-Za-z0-9_-]{1,16}$/.test(value); }
  async function generate() {
    const table = $('qr-table').value.trim();
    if (!validTable(table)) { toast('Use 1–16 letters, numbers, hyphens or underscores.'); $('qr-table').focus(); return; }
    const query = `table=${encodeURIComponent(table)}&restaurant=servex-demo`;
    try {
      const response = await fetch(`/api/v1/qr-link?${query}`);
      const data = await response.json(); if (!response.ok) throw new Error(data.detail || 'Could not create this QR code.');
      currentUrl = data.url;
      $('qr-image').src = `/api/v1/qr?${query}&v=${Date.now()}`;
      $('qr-table-label').textContent = `TABLE ${table.toUpperCase()}`;
      $('qr-url').textContent = currentUrl;
      $('download-qr').href = `/api/v1/qr?${query}`;
      $('download-qr').download = `servex-table-${table}.png`;
      document.querySelectorAll('[data-table]').forEach((button) => button.classList.toggle('active', button.dataset.table === table.toUpperCase()));
    } catch (error) { toast(error.message); }
  }
  document.querySelectorAll('[data-table]').forEach((button) => button.addEventListener('click', () => { $('qr-table').value = button.dataset.table; generate(); }));
  $('generate-qr').addEventListener('click', generate);
  $('qr-table').addEventListener('keydown', (event) => { if (event.key === 'Enter') generate(); });
  $('copy-qr-link').addEventListener('click', async () => { try { await navigator.clipboard.writeText(currentUrl || $('qr-url').textContent); toast('Table link copied.'); } catch { toast('Copy is unavailable in this browser.'); } });
  $('print-qr').addEventListener('click', () => window.print());
  generate();
})();
