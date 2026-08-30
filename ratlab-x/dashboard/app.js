const API = '/api';
const state = { token: localStorage.getItem('ratlabToken') || '', devices: [], events: [], samples: [] };
const $ = (s) => document.querySelector(s);
const content = $('#content');

async function api(path, options = {}) {
  const headers = {'X-Lab-Token': state.token, ...(options.headers || {})};
  const res = await fetch(API + path, {...options, headers});
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
  return data;
}

async function bootstrap() {
  try {
    if (!state.token) {
      const token = prompt('Enter the RATLAB API token printed by the backend:');
      if (token) { state.token = token.trim(); localStorage.setItem('ratlabToken', state.token); }
    }
    await loadAll();
    $('#api-state').textContent = 'API ONLINE';
  } catch (e) {
    $('#api-state').textContent = 'API AUTH REQUIRED';
    showError(e.message);
  }
}

async function loadAll() {
  const [d,e,s] = await Promise.all([api('/devices'), api('/events'), api('/samples')]);
  state.devices = d.devices; state.events = e.events; state.samples = s.samples;
  render('dashboard');
}

function showError(message) { content.innerHTML = `<div class="card warning"><strong>Unable to load lab data</strong><p class="muted">${escapeHtml(message)}</p><p class="mono">Set the token and refresh.</p></div>`; }
function escapeHtml(v){ return String(v ?? '').replace(/[&<>'"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[c])); }
function card(title, body){ return `<div class="card"><div class="section-title"><h2>${title}</h2></div>${body}</div>`; }
function stat(label,value){ return `<div class="card"><div class="stat-label">${label}</div><div class="stat-value">${value}</div></div>`; }
function devicesMarkup(){ return state.devices.map(d=>`<div class="device"><div><strong>${escapeHtml(d.name)}</strong><div class="muted">${escapeHtml(d.manufacturer)} ${escapeHtml(d.model)} · Android ${escapeHtml(d.android_version)}</div><div class="mono">${d.device_id} · SDK ${d.sdk}</div></div><div><div class="status ${d.status==='online'?'online':'offline'}">● ${d.status.toUpperCase()}</div><div class="muted">Battery ${d.battery ?? '—'}%</div></div></div>`).join(''); }
function eventsMarkup(){ return state.events.slice(0,12).map(e=>`<div class="event"><span class="mono">${new Date(e.created_at).toLocaleTimeString()}</span><span>${escapeHtml(e.event_type)}</span><span class="severity-${e.severity}">${e.severity}</span><span class="muted">${escapeHtml(e.message)}</span></div>`).join('') || '<div class="muted">No events.</div>'; }

function render(tab){
  const title = tab.replace(/\b\w/g, c=>c.toUpperCase()); $('#page-title').textContent = title;
  if(tab==='dashboard') content.innerHTML = `<div class="grid stats">${stat('Lab Devices',state.devices.length)}${stat('Online',state.devices.filter(d=>d.status==='online').length)}${stat('APK Samples',state.samples.length)}${stat('Security Events',state.events.length)}</div><div class="grid two"><div>${card('Laboratory Devices',devicesMarkup())}</div><div>${card('Live Security Events',eventsMarkup())}</div></div>`;
  else if(tab==='devices') content.innerHTML = `<div class="grid two"><div>${card('Paired Devices',devicesMarkup() || '<div class="muted">No paired devices.</div>')}</div><div>${card('Pairing Policy','<p class="muted">Only devices explicitly paired with the laboratory can receive safe lab commands.</p><pre class="mono">PAIRING FLOW\n\nGenerate code → User approves → Authenticate → Register device</pre>')}</div></div>`;
  else if(tab==='apk') renderApk();
  else if(tab==='commands') renderCommands();
  else if(tab==='screen') content.innerHTML = card('Screen Monitor — User Approved', `<div class="network-map"><div class="node"><div class="muted">SCREEN SHARING</div><strong>WAITING FOR USER APPROVAL</strong><p class="muted">The Android client must use an official consent-based capture flow.</p><button onclick="alert('This demo does not start hidden capture. Use the Android client approval flow.')">Request Approval</button></div></div>`);
  else if(tab==='camera') content.innerHTML = card('Camera Lab', `<div class="network-map"><div class="node"><div class="muted">CAMERA TEST</div><strong>WAITING FOR USER APPROVAL</strong><p class="muted">Camera access is visible and permission-gated.</p><button onclick="alert('Camera access remains disabled until the Android system permission flow is approved.')">Request Camera Access</button></div></div>`);
  else if(tab==='apps') content.innerHTML = card('Application Inventory', '<p class="muted">The Android client can display only information exposed by Android package APIs. Private app data is never collected.</p><pre class="mono">Chrome     com.android.chrome\nYouTube    com.google.android.youtube\nRatLab     com.example.ratlab</pre>');
  else if(tab==='network') content.innerHTML = `<div class="grid two"><div>${card('Network Monitor','<div class="network-map"><div class="node">ANDROID LAB DEVICE</div></div>')}</div><div>${card('Observed Test Telemetry','<pre class="mono">20:40:05 DNS test-endpoint.local\n20:40:07 HTTPS API request\n20:40:09 Heartbeat\n20:40:12 Lab event received</pre>')}</div></div>`;
  else if(tab==='events') content.innerHTML = card('Live Event Stream',eventsMarkup());
  else if(tab==='audit') loadAudit();
}

function renderApk(){ content.innerHTML = `<div class="grid two"><div>${card('APK Sample Upload',`<div class="toolbar"><input id="apk-file" type="file" accept=".apk"><button id="analyze-btn">Analyze Sample</button></div><p class="muted">The APK is analyzed as a sample. It is never repackaged into malware.</p><div id="apk-result"></div>`)}</div><div>${card('Sample Library',state.samples.map(s=>`<div class="device"><div><strong>${escapeHtml(s.sample_id)}</strong><div class="muted">${escapeHtml(s.filename)}</div><div class="mono">${s.sha256}</div></div><div><strong>${s.risk_score}/100</strong><div class="severity-${s.risk_level}">${s.risk_level}</div></div></div>`).join('') || '<div class="muted">No samples yet.</div>')}</div></div>`; $('#analyze-btn').onclick = analyzeApk; }
async function analyzeApk(){ const f=$('#apk-file').files[0]; if(!f){alert('Choose an APK sample first.');return;} const fd=new FormData(); fd.append('file',f); $('#apk-result').textContent='Analyzing…'; try{const r=await api('/samples/analyze',{method:'POST',body:fd,headers:{}}); $('#apk-result').innerHTML=`<pre class="mono">SAMPLE: ${escapeHtml(r.sample_id)}\nSHA-256: ${r.sha256}\nSize: ${r.size} bytes\nRisk: ${r.risk_score}/100 (${r.risk_level})</pre>`; await loadAll(); render('apk');}catch(e){$('#apk-result').textContent=e.message;}}

function renderCommands(){ content.innerHTML = card('Safe Lab Command Center', `<p class="muted">Commands are strictly allow-listed and can target only paired laboratory devices.</p><div class="toolbar"><select id="device"><option value="">Choose device</option>${state.devices.map(d=>`<option value="${d.device_id}">${escapeHtml(d.name)}</option>`).join('')}</select><select id="command"><option>PING</option><option>GET_DEVICE_INFO</option><option>GET_BATTERY</option><option>GET_STORAGE</option><option>GET_NETWORK_STATUS</option><option>GET_APP_VERSION</option><option>REQUEST_USER_APPROVAL</option><option>START_TEST_ACTIVITY</option><option>STOP_TEST_ACTIVITY</option></select><button id="send">Queue Command</button></div><pre class="mono">No arbitrary shell execution.\nNo hidden surveillance.\nEvery command is authenticated and audited.</pre>`); $('#send').onclick=async()=>{const id=$('#device').value, type=$('#command').value;if(!id){alert('Select a paired lab device.');return;}try{await api(`/devices/${encodeURIComponent(id)}/commands`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({type})});alert('Command queued and audit-logged.');await loadAll();render('commands');}catch(e){alert(e.message);}}; }
async function loadAudit(){try{const r=await api('/audit');content.innerHTML=card('Immutable Audit Log',r.events.map(e=>`<div class="event"><span class="mono">${new Date(e.created_at).toLocaleTimeString()}</span><span>${escapeHtml(e.action)}</span><span>${escapeHtml(e.result)}</span><span class="muted">${escapeHtml(e.target)}</span></div>`).join('') || '<div class="muted">No audit records.</div>');}catch(e){showError(e.message)}}

document.querySelectorAll('.nav-item').forEach(b=>b.addEventListener('click',()=>{document.querySelectorAll('.nav-item').forEach(x=>x.classList.remove('active'));b.classList.add('active');render(b.dataset.tab);}));
$('#demo-refresh').addEventListener('click',()=>loadAll().catch(e=>showError(e.message)));
bootstrap();
