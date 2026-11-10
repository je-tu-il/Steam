/**
 * SteamTools v3 — Static Netlify-ready
 * AppID input → DLC selection → Manifest + Lua side-by-side → ZIP / Install
 * Integrates ManifestHub (GitHub branches) for pre-made manifests
 */

// ═══ State ═══
let isLocalMode = false;
let currentGame = null;
let allDlcList = [];      // [{ id, name, loaded }]
let generatedManifest = '';
let generatedLua = '';
let generatedGoldberg = '';
let generatedCream = '';

// ═══ Helpers ═══
const $ = id => document.getElementById(id);
function showToast(msg, type = 'info') {
  const c = $('toastContainer'), t = document.createElement('div');
  t.className = `toast ${type}`;
  t.innerHTML = `<span>${{success:'✅',error:'❌',info:'ℹ️'}[type]||''}</span><span>${msg}</span>`;
  c.appendChild(t);
  setTimeout(() => { t.classList.add('fadeOut'); setTimeout(() => t.remove(), 300); }, 4000);
}
function downloadFile(content, filename) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([content], {type:'text/plain;charset=utf-8'}));
  a.download = filename; a.click(); URL.revokeObjectURL(a.href);
}

// Steam API with multiple fallback proxies
async function steamApi(endpoint, params) {
  const qs = new URLSearchParams(params).toString();
  const directUrl = `https://store.steampowered.com/api/${endpoint}?${qs}`;

  // List of strategies to try in order
  const strategies = [
    // 1. Netlify proxy (works when deployed on Netlify)
    () => fetch(`/api/steam/${endpoint}?${qs}`),
    // 2. Local Python backend (works when running main.py)
    () => fetch(`/api/steam-info?${qs}`),
    // 3. corsproxy.io
    () => fetch(`https://corsproxy.io/?${encodeURIComponent(directUrl)}`),
    // 4. allorigins (returns JSON wrapper)
    async () => {
      const r = await fetch(`https://api.allorigins.win/get?url=${encodeURIComponent(directUrl)}`);
      const wrapper = await r.json();
      return new Response(wrapper.contents, { status: 200, headers: { 'Content-Type': 'application/json' } });
    },
  ];

  for (const strategy of strategies) {
    try {
      const r = await strategy();
      if (!r.ok) continue;
      const text = await r.text();
      // Validate it's actual JSON before parsing
      if (!text.trim().startsWith('{') && !text.trim().startsWith('[')) continue;
      const parsed = JSON.parse(text);

      // Local backend compatibility: /api/steam-info returns a flattened object.
      if (
        endpoint === 'appdetails' &&
        params?.appids &&
        parsed &&
        typeof parsed === 'object' &&
        !Object.prototype.hasOwnProperty.call(parsed, params.appids) &&
        Object.prototype.hasOwnProperty.call(parsed, 'appid')
      ) {
        return {
          [String(params.appids)]: {
            success: true,
            data: {
              name: parsed.name || '',
              type: parsed.type || '',
              header_image: parsed.header_image || '',
              dlc: parsed.dlc || [],
              short_description: parsed.short_description || '',
            }
          }
        };
      }

      return parsed;
    } catch { /* try next */ }
  }

  throw new Error('Impossible de contacter l\'API Steam. Vérifiez votre connexion.');
}

// ═══ STEP 1: Fetch Game Info ═══
$('btnFetch').addEventListener('click', fetchGame);
$('inputAppId').addEventListener('keydown', e => { if (e.key === 'Enter') fetchGame(); });

async function fetchGame() {
  const appId = $('inputAppId').value.trim();
  if (!appId || !/^\d+$/.test(appId)) { showToast('Entrez un AppID valide (chiffres)', 'error'); return; }

  $('searchSpinner').style.display = 'block';
  $('btnFetch').disabled = true;

  try {
    const data = await steamApi('appdetails', { appids: appId, l: 'french' });
    if (!data || !data[appId] || !data[appId].success) {
      showToast('Jeu non trouvé pour cet AppID', 'error'); return;
    }
    const d = data[appId].data;
    currentGame = { appid: appId, name: d.name || '', header_image: d.header_image || '',
      short_description: d.short_description || '', dlcIds: d.dlc || [], install_dir: d.name || '' };

    // Show hero
    $('gameHeroImage').src = currentGame.header_image;
    $('gameHeroName').textContent = currentGame.name;
    $('gameHeroAppId').textContent = `AppID: ${appId}`;
    $('gameHeroDlcCount').textContent = `${currentGame.dlcIds.length} DLC`;
    $('gameHeroDesc').textContent = currentGame.short_description;
    $('searchSection').style.display = 'none';
    $('gameHeroSection').style.display = 'block';
    $('inputInstallDir').value = currentGame.install_dir;

    // Reset
    resetPreviews();

    // Check ManifestHub
    checkManifestHub(appId);

    // Load DLC
    if (currentGame.dlcIds.length > 0) {
      $('dlcCard').style.display = 'block';
      await loadDlcDetails(currentGame.dlcIds);
    } else {
      $('dlcCard').style.display = 'none';
      allDlcList = [];
    }

    $('generatorSection').style.display = 'block';
    showToast(`"${currentGame.name}" chargé !`, 'success');
  } catch (e) {
    showToast('Erreur: ' + e.message, 'error');
  } finally {
    $('searchSpinner').style.display = 'none';
    $('btnFetch').disabled = false;
  }
}

// ═══ ManifestHub Check ═══
async function checkManifestHub(appId) {
  const card = $('hubCard');
  card.style.display = 'block';
  const term = $('terminalOutput');
  const badge = $('hubStatusBadge');
  const actions = $('hubActions');
  const notFound = $('hubNotFound');
  actions.style.display = 'none';
  notFound.style.display = 'none';
  term.textContent = '';
  badge.textContent = 'Vérification...';
  badge.style.background = 'rgba(245,158,11,.12)';
  badge.style.color = 'var(--orange)';

  await typeTerminal(term, `> Vérification ManifestHub pour AppID: ${appId}\n`);
  await typeTerminal(term, `> Interrogation de la base de données GitHub...\n`);

  try {
    const r = await fetch(`https://api.github.com/repos/SSMGAlt/ManifestHub2/branches/${appId}`);
    if (r.status === 200) {
      await typeTerminal(term, `> ✅ Manifest trouvé dans ManifestHub !\n`);
      await typeTerminal(term, `> Lien de téléchargement prêt.\n`);
      const url = `https://codeload.github.com/SSMGAlt/ManifestHub2/zip/refs/heads/${appId}`;
      $('btnDownloadHub').href = url;
      actions.style.display = 'flex';
      badge.textContent = '✅ Disponible';
      badge.style.background = 'rgba(34,197,94,.12)';
      badge.style.color = 'var(--green)';
      $('manifestHubBadge').style.display = '';
      $('manifestHubBadge').textContent = '📦 ManifestHub ✅';
    } else {
      await typeTerminal(term, `> ❌ Non trouvé dans ManifestHub.\n`);
      await typeTerminal(term, `> Utilisez le générateur ci-dessous.\n`);
      notFound.style.display = 'block';
      badge.textContent = '❌ Non disponible';
      badge.style.background = 'rgba(239,68,68,.12)';
      badge.style.color = 'var(--red)';
      $('manifestHubBadge').style.display = 'none';
    }
  } catch {
    await typeTerminal(term, `> ⚠️ Erreur de connexion à GitHub.\n`);
    notFound.style.display = 'block';
    badge.textContent = '⚠️ Erreur';
    $('manifestHubBadge').style.display = 'none';
  }
}

function typeTerminal(el, text) {
  return new Promise(resolve => {
    let i = 0;
    const iv = setInterval(() => {
      if (i < text.length) { el.textContent += text.charAt(i); i++; }
      else { clearInterval(iv); resolve(); }
    }, 15);
  });
}

// ═══ DLC Loading with checkboxes ═══
async function loadDlcDetails(dlcIds) {
  const list = $('dlcList');
  const progress = $('dlcProgress');
  const fill = $('dlcProgressFill');
  const badge = $('dlcCountBadge');
  progress.style.display = 'block';
  allDlcList = dlcIds.map(id => ({ id: String(id), name: `Chargement...`, loaded: false, selected: true }));
  renderDlcList();

  const batchSize = 5;
  let loaded = 0;
  for (let i = 0; i < dlcIds.length; i += batchSize) {
    const batch = dlcIds.slice(i, i + batchSize);
    const promises = batch.map(async (did) => {
      try {
        const data = await steamApi('appdetails', { appids: did, l: 'french' });
        const name = (data && data[did] && data[did].success) ? data[did].data.name : `DLC ${did}`;
        return { id: String(did), name };
      } catch { return { id: String(did), name: `DLC ${did}` }; }
    });
    const results = await Promise.all(promises);
    results.forEach(r => {
      const idx = allDlcList.findIndex(d => d.id === r.id);
      if (idx !== -1) { allDlcList[idx].name = r.name; allDlcList[idx].loaded = true; }
    });
    loaded += batch.length;
    fill.style.width = `${Math.round((loaded / dlcIds.length) * 100)}%`;
    badge.textContent = `${loaded}/${dlcIds.length} DLC`;
    renderDlcList();
  }

  progress.style.display = 'none';
  badge.textContent = `${dlcIds.length} DLC`;
  updateSelectedCount();
  showToast(`${dlcIds.length} DLC chargé(s)`, 'success');
}

function renderDlcList() {
  const list = $('dlcList');
  list.innerHTML = allDlcList.map((d, i) => `
    <label class="dlc-item ${d.loaded ? '' : 'loading'}">
      <input type="checkbox" ${d.selected ? 'checked' : ''} data-idx="${i}">
      <span class="dlc-id">${d.id}</span>
      <span class="dlc-name">${d.name}</span>
    </label>
  `).join('');
  list.querySelectorAll('input[type="checkbox"]').forEach(cb => {
    cb.addEventListener('change', () => {
      allDlcList[parseInt(cb.dataset.idx)].selected = cb.checked;
      updateSelectedCount();
    });
  });
}

function getSelectedDlc() { return allDlcList.filter(d => d.selected); }

function updateSelectedCount() {
  const sel = getSelectedDlc().length;
  $('dlcSelectedCount').textContent = `${sel} sélectionné(s)`;
}

$('btnSelectAll').addEventListener('click', () => {
  allDlcList.forEach(d => d.selected = true); renderDlcList(); updateSelectedCount();
});
$('btnDeselectAll').addEventListener('click', () => {
  allDlcList.forEach(d => d.selected = false); renderDlcList(); updateSelectedCount();
});

// ═══ Change Game ═══
$('btnChangeGame').addEventListener('click', () => {
  $('searchSection').style.display = 'block';
  $('gameHeroSection').style.display = 'none';
  $('generatorSection').style.display = 'none';
  $('hubCard').style.display = 'none';
  $('dlcCard').style.display = 'none';
  $('inputAppId').value = '';
  $('inputAppId').focus();
  currentGame = null; allDlcList = [];
});

// ═══ Generators ═══
function genManifest() {
  if (!currentGame) return '';
  const ts = Math.floor(Date.now() / 1000);
  const dir = $('inputInstallDir').value.trim() || currentGame.name;
  const lang = $('inputLanguage').value;
  const dlcs = getSelectedDlc();
  let m = `"AppState"\n{\n\t"appid"\t\t"${currentGame.appid}"\n\t"Universe"\t\t"1"\n`;
  m += `\t"name"\t\t"${currentGame.name}"\n\t"StateFlags"\t\t"4"\n`;
  m += `\t"installdir"\t\t"${dir}"\n\t"LastUpdated"\t\t"${ts}"\n`;
  m += `\t"SizeOnDisk"\t\t"0"\n\t"StagingSize"\t\t"0"\n`;
  m += `\t"buildid"\t\t"0"\n\t"LastOwner"\t\t"0"\n`;
  m += `\t"UpdateResult"\t\t"0"\n\t"BytesToDownload"\t\t"0"\n`;
  m += `\t"BytesDownloaded"\t\t"0"\n\t"BytesToStage"\t\t"0"\n`;
  m += `\t"BytesStaged"\t\t"0"\n\t"AutoUpdateBehavior"\t\t"1"\n`;
  m += `\t"AllowOtherDownloadsWhileRunning"\t\t"0"\n\t"ScheduledAutoUpdate"\t\t"0"\n`;
  m += `\t"UserConfig"\n\t{\n\t\t"language"\t\t"${lang}"\n\t}\n`;
  m += `\t"MountedConfig"\n\t{\n\t\t"language"\t\t"${lang}"\n\t}\n`;
  if (dlcs.length) {
    m += `\t"InstalledDepots"\n\t{\n`;
    dlcs.forEach(d => { m += `\t\t"${d.id}"\n\t\t{\n\t\t\t"manifest"\t\t"0"\n\t\t\t"size"\t\t"0"\n\t\t}\n`; });
    m += `\t}\n`;
  }
  m += `}`;
  return m;
}

function genLua() {
  if (!currentGame) return '';
  const dlcs = getSelectedDlc();
  const now = new Date().toISOString().slice(0,19).replace('T',' ');
  let l = `-- ${currentGame.name} (AppID: ${currentGame.appid})\n-- Auto-generated by SteamTools\n-- Date: ${now}\n\n`;
  l += `local dlcs = {\n`;
  dlcs.forEach(d => { l += `    [${d.id}] = "${d.name}",\n`; });
  l += `}\n\nreturn dlcs\n`;
  return l;
}

function genGoldberg() {
  if (!currentGame) return '';
  const dlcs = getSelectedDlc();
  let g = `# ${currentGame.appid} - DLC List (Goldberg)\n# Generated by SteamTools\n\n`;
  dlcs.forEach(d => { g += `${d.id}=${d.name}\n`; });
  return g;
}

function genCreamApi() {
  if (!currentGame) return '';
  const dlcs = getSelectedDlc();
  let c = `[steam]\nappid = ${currentGame.appid}\nunlockall = false\norgapi = steam_api_o.dll\n`;
  c += `orgapi64 = steam_api64_o.dll\nextraprotection = false\nforceoffline = false\n`;
  c += `language = ${$('inputLanguage').value}\n\n[dlc]\n`;
  dlcs.forEach(d => { c += `${d.id} = ${d.name}\n`; });
  return c;
}

function resetPreviews() {
  generatedManifest = generatedLua = generatedGoldberg = generatedCream = '';
  $('manifestPreview').innerHTML = '<span class="preview-placeholder">Cliquez "Générer"...</span>';
  $('luaPreview').innerHTML = '<span class="preview-placeholder">Cliquez "Générer"...</span>';
  $('goldbergPreview').innerHTML = '<span class="preview-placeholder">Générer...</span>';
  $('creamPreview').innerHTML = '<span class="preview-placeholder">Générer...</span>';
  ['btnCopyManifest','btnDlManifest','btnCopyLua','btnDlLua','btnCopyGoldberg','btnDlGoldberg',
   'btnCopyCream','btnDlCream','btnDownloadZip','btnInstallDirect'].forEach(id => $(id).disabled = true);
}

function updateZipBtn() { $('btnDownloadZip').disabled = !(generatedManifest || generatedLua); $('btnInstallDirect').disabled = $('btnDownloadZip').disabled; }

// Manifest
$('btnGenManifest').addEventListener('click', () => {
  if (!currentGame) return;
  generatedManifest = genManifest();
  $('manifestPreview').textContent = generatedManifest;
  $('btnCopyManifest').disabled = false; $('btnDlManifest').disabled = false;
  updateZipBtn(); showToast('Manifest généré !', 'success');
});
$('btnCopyManifest').addEventListener('click', () => { navigator.clipboard.writeText(generatedManifest); showToast('Copié !', 'success'); });
$('btnDlManifest').addEventListener('click', () => downloadFile(generatedManifest, `appmanifest_${currentGame.appid}.acf`));

// Lua
$('btnGenLua').addEventListener('click', () => {
  if (!currentGame) return;
  generatedLua = genLua();
  $('luaPreview').textContent = generatedLua;
  $('btnCopyLua').disabled = false; $('btnDlLua').disabled = false;
  updateZipBtn(); showToast('Script Lua généré !', 'success');
});
$('btnCopyLua').addEventListener('click', () => { navigator.clipboard.writeText(generatedLua); showToast('Copié !', 'success'); });
$('btnDlLua').addEventListener('click', () => downloadFile(generatedLua, `${currentGame.appid}.lua`));

// Goldberg
$('btnGenGoldberg').addEventListener('click', () => {
  if (!currentGame) return;
  generatedGoldberg = genGoldberg();
  $('goldbergPreview').textContent = generatedGoldberg;
  $('btnCopyGoldberg').disabled = false; $('btnDlGoldberg').disabled = false;
  showToast('Goldberg généré !', 'success');
});
$('btnCopyGoldberg').addEventListener('click', () => { navigator.clipboard.writeText(generatedGoldberg); showToast('Copié !', 'success'); });
$('btnDlGoldberg').addEventListener('click', () => downloadFile(generatedGoldberg, 'DLC.txt'));

// CreamAPI
$('btnGenCream').addEventListener('click', () => {
  if (!currentGame) return;
  generatedCream = genCreamApi();
  $('creamPreview').textContent = generatedCream;
  $('btnCopyCream').disabled = false; $('btnDlCream').disabled = false;
  showToast('CreamAPI généré !', 'success');
});
$('btnCopyCream').addEventListener('click', () => { navigator.clipboard.writeText(generatedCream); showToast('Copié !', 'success'); });
$('btnDlCream').addEventListener('click', () => downloadFile(generatedCream, 'cream_api.ini'));

// ═══ ZIP ═══
$('btnDownloadZip').addEventListener('click', async () => {
  if (!currentGame) return;
  const zip = new JSZip();
  const safe = currentGame.name.replace(/[<>:"/\\|?*]/g, '_');
  const folder = zip.folder(safe);
  if (generatedManifest) folder.file(`appmanifest_${currentGame.appid}.acf`, generatedManifest);
  if (generatedLua) folder.file(`${currentGame.appid}.lua`, generatedLua);
  if (generatedGoldberg) folder.file('DLC.txt', generatedGoldberg);
  if (generatedCream) folder.file('cream_api.ini', generatedCream);
  const blob = await zip.generateAsync({ type: 'blob' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = `${safe}_SteamTools.zip`; a.click();
  URL.revokeObjectURL(a.href);
  showToast('ZIP téléchargé !', 'success');
});

// ═══ Local Mode ═══
$('btnToggleLocal').addEventListener('click', () => {
  isLocalMode = !isLocalMode;
  $('modeBadge').textContent = isLocalMode ? '🖥 LOCAL' : '🌐 WEB';
  $('modeBadge').className = `badge ${isLocalMode ? 'local' : 'online'}`;
  $('localInstallGroup').style.display = isLocalMode ? 'flex' : 'none';
  document.querySelectorAll('.local-only-btn').forEach(btn => {
    btn.style.display = isLocalMode ? 'inline-flex' : 'none';
  });
  if (isLocalMode) detectSteamPaths();
  showToast(isLocalMode ? 'Mode local activé' : 'Mode web activé', 'info');
});

async function detectSteamPaths() {
  try {
    const r = await fetch('/api/detect-steam');
    const data = await r.json();
    const sel = $('selectSteamPath');
    sel.innerHTML = '';
    if (data.paths?.length) {
      data.paths.forEach(p => { const o = document.createElement('option'); o.value = p; o.textContent = p; if (p === data.last_used) o.selected = true; sel.appendChild(o); });
    } else { sel.innerHTML = '<option value="">Aucun Steam détecté</option>'; }
  } catch { showToast('Serveur local non disponible', 'error'); }
}
$('btnRefreshPaths').addEventListener('click', detectSteamPaths);

$('btnInstallDirect').addEventListener('click', async () => {
  if (!isLocalMode || !currentGame) return;
  const sp = $('selectSteamPath').value;
  if (!sp) { showToast('Sélectionnez un dossier Steam', 'error'); return; }
  const files = [];
  if (generatedManifest) files.push({ name: `appmanifest_${currentGame.appid}.acf`, content: btoa(unescape(encodeURIComponent(generatedManifest))) });
  if (generatedLua) files.push({ name: `${currentGame.appid}.lua`, content: btoa(unescape(encodeURIComponent(generatedLua))) });
  try {
    const r = await fetch('/api/install-files', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ files, steam_path: sp }) });
    const data = await r.json();
    data.results.forEach(r => showToast(r.success ? `${r.name} installé !` : (r.error||'Erreur'), r.success ? 'success' : 'error'));
  } catch (e) { showToast('Erreur: ' + e.message, 'error'); }
});

// ═══ ManifestHub Direct Install ═══
$('btnInstallHub').addEventListener('click', async () => {
  if (!isLocalMode || !currentGame) return;
  const sp = $('selectSteamPath').value;
  if (!sp) { showToast('Sélectionnez un dossier Steam (en bas de page)', 'error'); return; }
  
  const btn = $('btnInstallHub');
  const originalText = btn.textContent;
  btn.disabled = true;
  btn.textContent = '⏳ Téléchargement...';

  try {
    const url = `https://codeload.github.com/SSMGAlt/ManifestHub2/zip/refs/heads/${currentGame.appid}`;
    const r = await fetch(url);
    if (!r.ok) throw new Error("Impossible de télécharger le ZIP depuis ManifestHub");
    
    btn.textContent = '⏳ Extraction...';
    const blob = await r.blob();
    const zip = await JSZip.loadAsync(blob);
    
    const files = [];
    for (const [filename, fileData] of Object.entries(zip.files)) {
      if (fileData.dir) continue;
      // We only want the files themselves, disregarding parent folders in the ZIP
      const name = filename.split('/').pop();
      if (!name) continue;
      
      const content = await fileData.async("uint8array");
      // Convert to base64
      let binary = '';
      for (let i = 0; i < content.byteLength; i++) {
        binary += String.fromCharCode(content[i]);
      }
      const b64 = btoa(binary);
      files.push({ name, content: b64 });
    }
    
    if (files.length === 0) {
      throw new Error("Aucun fichier trouvé dans le ZIP");
    }
    
    btn.textContent = '⏳ Installation...';
    const r2 = await fetch('/api/install-files', { 
      method: 'POST', 
      headers: {'Content-Type':'application/json'}, 
      body: JSON.stringify({ files, steam_path: sp }) 
    });
    
    const data = await r2.json();
    data.results.forEach(res => showToast(res.success ? `${res.name} installé !` : (res.error||'Erreur'), res.success ? 'success' : 'error'));
    
  } catch (e) {
    showToast('Erreur: ' + e.message, 'error');
  } finally {
    btn.disabled = false;
    btn.textContent = originalText;
  }
});
