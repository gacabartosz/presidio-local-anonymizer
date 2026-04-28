// Options page script

const backendUrlInput = document.getElementById('backend-url');
const testBtn = document.getElementById('test-btn');
const saveBtn = document.getElementById('save-btn');
const resetBtn = document.getElementById('reset-btn');
const statusMessage = document.getElementById('status-message');

// Load saved configuration
document.addEventListener('DOMContentLoaded', async () => {
  await loadConfig();
  await loadSitesConfig();
  initializeTabs();
  initializeOSSelector();
  initializeInstallTestButtons();
  initializeSitesTab();

  testBtn.addEventListener('click', testConnection);
  saveBtn.addEventListener('click', saveConfig);
  resetBtn.addEventListener('click', resetConfig);
});

// ----------------------------------------------------------------------------
// Sites tab (per-site allowlist/blocklist)
// ----------------------------------------------------------------------------

async function loadSitesConfig() {
  try {
    const result = await chrome.storage.local.get(['siteMode', 'siteAllowlist', 'siteBlocklist']);
    const mode = result.siteMode || 'all';
    const allow = Array.isArray(result.siteAllowlist) ? result.siteAllowlist : [];
    const block = Array.isArray(result.siteBlocklist) ? result.siteBlocklist : [];

    const radio = document.querySelector(`input[name="site-mode"][value="${mode}"]`);
    if (radio) radio.checked = true;

    const allowEl = document.getElementById('site-allowlist');
    const blockEl = document.getElementById('site-blocklist');
    if (allowEl) allowEl.value = allow.join('\n');
    if (blockEl) blockEl.value = block.join('\n');

    syncSitesVisibility(mode);
  } catch (error) {
    console.error('Failed to load sites config:', error);
  }
}

function syncSitesVisibility(mode) {
  const allowSection = document.getElementById('allowlist-section');
  const blockSection = document.getElementById('blocklist-section');
  if (!allowSection || !blockSection) return;
  allowSection.style.display = mode === 'allowlist' ? '' : 'none';
  blockSection.style.display = mode === 'blocklist' ? '' : 'none';
}

function initializeSitesTab() {
  document.querySelectorAll('input[name="site-mode"]').forEach(r => {
    r.addEventListener('change', e => syncSitesVisibility(e.target.value));
  });
  const saveBtn = document.getElementById('save-sites-btn');
  if (saveBtn) saveBtn.addEventListener('click', saveSitesConfig);
}

function parseHostList(textareaValue) {
  return String(textareaValue || '')
    .split(/\r?\n/)
    .map(s => s.trim().toLowerCase())
    .filter(Boolean);
}

async function saveSitesConfig() {
  const mode = document.querySelector('input[name="site-mode"]:checked')?.value || 'all';
  const allow = parseHostList(document.getElementById('site-allowlist')?.value);
  const block = parseHostList(document.getElementById('site-blocklist')?.value);
  const status = document.getElementById('sites-status');
  try {
    await chrome.storage.local.set({
      siteMode: mode,
      siteAllowlist: allow,
      siteBlocklist: block,
    });
    if (status) {
      status.className = 'status-box success';
      status.textContent = `✅ Zapisano. Tryb: ${mode}, allow=${allow.length}, block=${block.length}`;
      status.classList.remove('hidden');
      setTimeout(() => status.classList.add('hidden'), 4000);
    }
  } catch (error) {
    if (status) {
      status.className = 'status-box error';
      status.textContent = '❌ Błąd zapisu: ' + error.message;
      status.classList.remove('hidden');
    }
  }
}

// Initialize tab switching
function initializeTabs() {
  const tabButtons = document.querySelectorAll('.tab-btn');
  const tabContents = document.querySelectorAll('.tab-content');

  tabButtons.forEach(button => {
    button.addEventListener('click', () => {
      const targetTab = button.dataset.tab;

      // Remove active class from all tabs
      tabButtons.forEach(btn => btn.classList.remove('active'));
      tabContents.forEach(content => content.classList.remove('active'));

      // Add active class to clicked tab
      button.classList.add('active');
      document.getElementById(`tab-${targetTab}`).classList.add('active');
    });
  });
}

// Initialize OS selector
function initializeOSSelector() {
  const osButtons = document.querySelectorAll('.os-btn');
  const osInstructions = document.querySelectorAll('.os-instructions');

  osButtons.forEach(button => {
    button.addEventListener('click', () => {
      const selectedOS = button.dataset.os;

      // Remove active class from all OS buttons
      osButtons.forEach(btn => btn.classList.remove('active'));

      // Hide all instructions
      osInstructions.forEach(instructions => {
        instructions.classList.add('hidden');
      });

      // Show selected OS instructions
      button.classList.add('active');
      document.getElementById(`install-${selectedOS}`).classList.remove('hidden');
    });
  });

  // Auto-detect OS and select appropriate button
  detectAndSelectOS(osButtons);
}

// Detect user's OS and auto-select
function detectAndSelectOS(osButtons) {
  const userAgent = navigator.userAgent.toLowerCase();
  let detectedOS = 'windows'; // default

  if (userAgent.indexOf('mac') !== -1) {
    detectedOS = 'mac';
  } else if (userAgent.indexOf('linux') !== -1) {
    detectedOS = 'linux';
  } else if (userAgent.indexOf('win') !== -1) {
    detectedOS = 'windows';
  }

  // Auto-click the detected OS button
  osButtons.forEach(button => {
    if (button.dataset.os === detectedOS) {
      button.click();
    }
  });
}

// Initialize test connection buttons in installation wizard
function initializeInstallTestButtons() {
  const testButtons = [
    document.getElementById('test-connection-windows'),
    document.getElementById('test-connection-mac'),
    document.getElementById('test-connection-linux')
  ];

  testButtons.forEach(button => {
    if (button) {
      button.addEventListener('click', testConnection);
    }
  });
}

// Load config from storage
async function loadConfig() {
  try {
    const result = await chrome.storage.sync.get(['backendUrl']);
    if (result.backendUrl) {
      backendUrlInput.value = result.backendUrl;
    }
  } catch (error) {
    showStatus('Błąd wczytywania konfiguracji: ' + error.message, 'error');
  }
}

// Test backend connection
async function testConnection() {
  const url = backendUrlInput.value.trim();

  if (!url) {
    showStatus('Wprowadź URL backendu', 'error');
    return;
  }

  testBtn.disabled = true;
  testBtn.textContent = '⏳ Testowanie...';

  try {
    const response = await chrome.runtime.sendMessage({
      action: 'testConnection',
      url: url
    });

    if (response.success) {
      showStatus(`✅ Połączenie udane! Status: ${response.status}`, 'success');
    } else {
      showStatus(`❌ Połączenie nieudane: ${response.message}`, 'error');
    }
  } catch (error) {
    showStatus('❌ Błąd testowania: ' + error.message, 'error');
  } finally {
    testBtn.disabled = false;
    testBtn.textContent = '🔍 Testuj Połączenie';
  }
}

// Save configuration
async function saveConfig() {
  const url = backendUrlInput.value.trim();

  if (!url) {
    showStatus('Wprowadź URL backendu', 'error');
    return;
  }

  // Validate URL format
  try {
    new URL(url);
  } catch (error) {
    showStatus('Nieprawidłowy format URL', 'error');
    return;
  }

  saveBtn.disabled = true;
  saveBtn.textContent = '⏳ Zapisywanie...';

  try {
    await chrome.storage.sync.set({ backendUrl: url });
    showStatus('✅ Konfiguracja zapisana pomyślnie!', 'success');
  } catch (error) {
    showStatus('❌ Błąd zapisu: ' + error.message, 'error');
  } finally {
    saveBtn.disabled = false;
    saveBtn.textContent = '💾 Zapisz';
  }
}

// Reset to defaults
async function resetConfig() {
  backendUrlInput.value = 'http://localhost:4222';
  
  try {
    await chrome.storage.sync.set({ backendUrl: 'http://localhost:4222' });
    showStatus('✅ Przywrócono ustawienia domyślne', 'success');
  } catch (error) {
    showStatus('❌ Błąd resetowania: ' + error.message, 'error');
  }
}

// Show status message
function showStatus(message, type) {
  statusMessage.textContent = message;
  statusMessage.className = `status-box ${type}`;
  statusMessage.classList.remove('hidden');

  if (type === 'success') {
    setTimeout(() => {
      statusMessage.classList.add('hidden');
    }, 5000);
  }
}
