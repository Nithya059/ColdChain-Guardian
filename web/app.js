
let token=localStorage.getItem('cc_token'),shipments=[],incidents=[],selectedIncident=null;
const $=id=>document.getElementById(id);
const api=async(path,opt={})=>{
 opt.headers={...(opt.headers||{}),...(token?{Authorization:'Bearer '+token}:{})};
 let r=await fetch(path,opt);
 let d=await r.json().catch(()=>({detail:r.statusText}));
 if(!r.ok)throw Error(d.detail||'Request failed');
 return d
};
const body=x=>({method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(x)});
function msg(id,t,cls=''){ $(id).innerHTML=t;$(id).className=cls; }

async function login(){
 try{
  let x=await api('/api/auth/login',body({email:$('email').value,password:$('password').value}));
  token=x.access_token;
  localStorage.setItem('cc_token',token);
  await boot()
 }catch(e){msg('loginmsg',e.message,'error')}
}

function logout(){
 stopListening();
 if('speechSynthesis'in window)window.speechSynthesis.cancel();
 localStorage.removeItem('cc_token');
 token=null;
 $('app').classList.add('hidden');
 $('login').classList.remove('hidden')
}

async function boot(){
 try{
  let me=await api('/api/me');
  $('userlabel').textContent=me.email+' · '+me.role;
  $('login').classList.add('hidden');
  $('app').classList.remove('hidden');
  await refresh();
  show('overview')
 }catch(e){logout()}
}

/* Navigation and active blue tab */
function show(id){
 stopListening();
 if('speechSynthesis'in window)window.speechSynthesis.cancel();

 document.querySelectorAll('.view').forEach(x=>x.classList.add('hidden'));
 const selectedView=$(id);
 if(!selectedView)return;
 selectedView.classList.remove('hidden');

 document.querySelectorAll('.tabs button[onclick^="show("]').forEach(button=>{
  const match=button.getAttribute('onclick').match(/show\(['"]([^'"]+)['"]\)/);
  const active=!!(match&&match[1]===id);

  button.classList.toggle('active-tab',active);
  button.classList.toggle('secondary',!active);
  button.setAttribute('aria-current',active?'page':'false');
 });

 if(id==='audit')loadAudit();
 if(id==='agent')loadAgent()
}

async function refresh(){
 try{
  [shipments,incidents]=await Promise.all([
   api('/api/shipments'),
   api('/api/incidents')
  ]);
  let a=await api('/api/analytics');
  $('sCount').textContent=a.shipments;
  $('iCount').textContent=a.incidents;
  $('oCount').textContent=a.open_incidents;
  $('rCount').textContent=a.readings;
  renderShipments();
  renderIncidents()
 }catch(e){alert(e.message)}
}

async function createShipment(){
 try{
  await api('/api/shipments',body({
   code:$('code').value,
   product:$('product').value,
   driver_name:$('driver').value||'Unassigned',
   vehicle:$('vehicle').value||'Unassigned',
   min_c:+$('min').value,
   max_c:+$('max').value,
   breach_seconds:+$('breach').value,
   sensor_id:$('sensor').value,
   provider_shipment_id:$('providerShipment').value||null
  }));
  await refresh();
  alert('Shipment created')
 }catch(e){alert(e.message)}
}

function renderShipments(){
  let opts=shipments.map(s=>
    `<option value="${s.id}">${esc(s.code)} — ${esc(s.product)}</option>`
  ).join('');

  $('importShipment').innerHTML=opts;
  $('manualShipment').innerHTML=opts;

  $('shipmentList').innerHTML=shipments.map(s=>`
    <div class="item">
      <b>${esc(s.code)} · ${esc(s.product)}</b>

      <div class="muted">
        ${esc(s.vehicle)} · Driver: ${esc(s.driver_name)}
        · Tive ID: ${esc(s.provider_shipment_id||'not mapped')}
        · Range ${s.min_c} to ${s.max_c} °C
        · Breach ${s.breach_seconds}s
      </div>

      <button class="secondary" onclick="readings(${s.id})">
        View readings
      </button>

      ${s.code.startsWith('TEST-') ? `
        <button class="secondary" onclick="runTestMode(${s.id})">
          Run Test Mode
        </button>
      ` : ''}
    </div>
  `).join('')||'<p class="muted">No shipments yet.</p>';
}

async function readings(id){
 try{
  let x=await api('/api/shipments/'+id+'/readings');
  alert(x.slice(0,25).map(r=>
   `${r.observed_at} · ${r.temperature_c}°C · ${r.source}`
  ).join('\n')||'No readings yet')
 }catch(e){alert(e.message)}
}

async function uploadCSV(){
 let f=$('csv').files[0];
 if(!f)return alert('Choose a CSV file');

 let fd=new FormData();
 fd.append('file',f);

 try{
  let x=await api('/api/import/csv?shipment_id='+$('importShipment').value,{
   method:'POST',
   body:fd
  });

  $('importResult').textContent=
   `Received ${x.rows_received}; imported ${x.created}; duplicates ${x.duplicates_skipped}; row errors ${x.errors.length}. Source: ${x.source_type}`;

  await refresh()
 }catch(e){$('importResult').textContent=e.message}
}

async function addManual(){
 try{
  let dt=$('manualTime').value?
   new Date($('manualTime').value).toISOString():
   new Date().toISOString();

  let x=await api('/api/shipments/'+$('manualShipment').value+'/readings',body({
   temperature_c:+$('manualTemp').value,
   observed_at:dt,
   device_id:$('manualDevice').value||'operator-entry',
   source:'operator_manual'
  }));

  alert('Measurement saved. Duplicate: '+(!x.created));
  await refresh()
 }catch(e){alert(e.message)}
}

function renderIncidents(){
 $('incidentList').innerHTML=incidents.map(i=>`
  <div class="item">
   <b>#${i.id} · ${esc(i.shipment_code)}</b>
   <p>${esc(i.summary)}</p>
   <span class="pill ${i.status==='monitoring_recovered'?'good':''}">
    ${esc(i.status)}
   </span>
   <div class="muted">
    ${i.min_observed_c}°C–${i.max_observed_c}°C · ${i.started_at}
   </div>
   <button onclick="selectIncident(${i.id})">Investigate</button>
  </div>
 `).join('')||'<p class="muted">No incidents. Import or receive readings to evaluate shipments.</p>';

 $('overviewInc').innerHTML=$('incidentList').innerHTML
}

async function selectIncident(id){
 selectedIncident=id;
 let i=incidents.find(x=>x.id===id);

 $('incidentDetail').innerHTML=`
  <h3>${esc(i.shipment_code)} · Incident #${i.id}</h3>
  <p>${esc(i.summary)}</p>
  <p class="muted">Sensor evidence range: ${i.min_observed_c}–${i.max_observed_c}°C</p>
  <h3>Driver report</h3>
  <textarea id="transcript" rows="3" placeholder="Enter transcript, or use microphone where supported"></textarea>
  <div class="row">
   <select id="voiceLanguage" aria-label="Voice language">
    <option value="en-IN">English</option>
    <option value="hi-IN">हिन्दी</option>
    <option value="kn-IN">ಕನ್ನಡ</option>
   </select>
   <button id="voiceStart" onclick="listen()">🎙 Start voice input</button>
   <button class="secondary" id="voiceStop" onclick="stopListening()" disabled>■ Stop</button>
   <button class="secondary" onclick="speakTranscript()">🔊 Read transcript</button>
   <button class="secondary" onclick="submitVoice()">Process report</button>
  </div>
  <p id="voiceStatus" class="notice" role="status" aria-live="polite">
   Voice ready. Choose a language, allow microphone access, and speak only when safely parked.
  </p>
  <p class="muted">
   The browser handles speech recognition and playback. Recognition quality and installed voices vary by device, browser, language and network. Review the transcript before processing; never use the screen while driving.
  </p>
  <div id="voiceResult"></div>
  <h3>Recovery action</h3>
  <input id="actionText" placeholder="Action to perform">
  <input id="assigned" placeholder="Assigned person / team">
  <button onclick="saveAction()">Assign recovery action</button>
  <div id="actionList"></div>
  <h3>Incident status</h3>
<div id="resolveArea"></div>

<h3>Audit timeline</h3>
<div id="timeline"></div>
`;

 loadIncidentData(id)
}

let activeRecognition=null,voiceFinalText='';

function setVoiceStatus(text,kind='notice'){
 const el=$('voiceStatus');
 if(el){el.textContent=text;el.className=kind}
}

function listen(){
 const SR=window.SpeechRecognition||window.webkitSpeechRecognition;

 if(!SR){
  setVoiceStatus('Speech recognition is unavailable in this browser. You can type the report or use a supported Chromium-based browser with microphone permission.','error');
  return
 }

 if(activeRecognition){
  setVoiceStatus('Voice capture is already running.','notice');
  return
 }

 try{
  const rec=new SR();
  activeRecognition=rec;
  voiceFinalText=$('transcript').value.trim();
  rec.lang=$('voiceLanguage')?.value||'en-IN';
  rec.interimResults=true;
  rec.continuous=true;
  rec.maxAlternatives=3;

  rec.onstart=()=>{
   if($('voiceStart'))$('voiceStart').disabled=true;
   if($('voiceStop'))$('voiceStop').disabled=false;
   setVoiceStatus('Listening in '+rec.lang+'. Speak clearly; press Stop when finished.','success')
  };

  rec.onresult=e=>{
   let interim='';
   for(let i=e.resultIndex;i<e.results.length;i++){
    const phrase=e.results[i][0].transcript;
    if(e.results[i].isFinal){
     voiceFinalText=(voiceFinalText+' '+phrase).trim()
    }else{
     interim+=' '+phrase
    }
   }
   $('transcript').value=(voiceFinalText+(interim?' '+interim:'')).trim()
  };

  rec.onerror=e=>{
   const detail={
    'not-allowed':'Microphone permission was denied. Allow microphone access in browser site settings.',
    'service-not-allowed':'The browser speech service is blocked. Check browser/network policy.',
    'no-speech':'No speech was detected. Try again in a quiet place.',
    'audio-capture':'No usable microphone was found.'
   }[e.error]||('Speech recognition error: '+e.error);

   setVoiceStatus(detail,'error')
  };

  rec.onend=()=>{
   activeRecognition=null;
   if($('voiceStart'))$('voiceStart').disabled=false;
   if($('voiceStop'))$('voiceStop').disabled=true;
   setVoiceStatus('Voice capture stopped. Review and correct the transcript before processing.','notice')
  };

  rec.start()
 }catch(e){
  activeRecognition=null;
  setVoiceStatus('Could not start microphone capture: '+e.message,'error')
 }
}

function stopListening(){
 if(activeRecognition){
  try{activeRecognition.stop()}
  catch(e){activeRecognition=null}
 }
}

function speakText(text){
 if(!('speechSynthesis'in window)){
  setVoiceStatus('Spoken playback is unavailable in this browser.','error');
  return
 }

 if(!text||!String(text).trim()){
  setVoiceStatus('There is no text to read aloud.','notice');
  return
 }

 const synth=window.speechSynthesis;
 synth.cancel();

 const u=new SpeechSynthesisUtterance(String(text));
 u.lang=$('voiceLanguage')?.value||'en-IN';
 u.rate=0.92;
 u.pitch=1;

 u.onstart=()=>setVoiceStatus('Speaking in '+u.lang+'.','success');
 u.onend=()=>setVoiceStatus('Spoken playback finished.','notice');
 u.onerror=()=>setVoiceStatus('Speech playback failed. Check whether a voice for the selected language is installed.','error');

 const voices=synth.getVoices();
 const exact=voices.find(v=>v.lang.toLowerCase()===u.lang.toLowerCase());
 const regional=voices.find(v=>v.lang.toLowerCase().startsWith(u.lang.slice(0,2).toLowerCase()));

 if(exact||regional)u.voice=exact||regional;
 synth.speak(u)
}

function speakTranscript(){
 speakText($('transcript')?.value||'')
}

async function submitVoice(){
 try{
  let r=await api('/api/incidents/'+selectedIncident+'/voice-reports',body({
   transcript:$('transcript').value
  }));

  window.lastReport=r;

  $('voiceResult').innerHTML=`
   <div class="item">
    <b>Extracted — verify before confirming</b>
    <p>Cause: ${esc(r.cause||'Not identified')}</p>
    <p>Duration: ${r.duration_minutes??'Not identified'} minutes</p>
    <p>Corrective action: ${esc(r.corrective_action||'Not identified')}</p>
    <p class="notice">${esc(r.follow_up_question)}</p>
    <button class="secondary" onclick="speakText('Please verify the extracted details. Do not confirm until accurate.')">🔊 Speak confirmation reminder</button>
    <input id="fixCause" placeholder="Correct / enter cause" value="${esc(r.cause)}">
    <input id="fixDuration" type="number" placeholder="Duration minutes" value="${r.duration_minutes??''}">
    <input id="fixAction" placeholder="Corrective action" value="${esc(r.corrective_action)}">
    <button onclick="confirmVoice(true)">Confirm report</button>
    <button class="secondary" onclick="confirmVoice(false)">Save as unconfirmed</button>
   </div>
  `;

  loadIncidentData(selectedIncident)
 }catch(e){alert(e.message)}
}

async function confirmVoice(ok){
 try{
  let r=window.lastReport;

  await api('/api/voice-reports/'+r.id+'/confirm',body({
   confirmed:ok,
   cause:$('fixCause').value,
   duration_minutes:$('fixDuration').value===''?null:+$('fixDuration').value,
   corrective_action:$('fixAction').value
  }));

  alert(ok?'Driver report confirmed':'Report saved unconfirmed');
  loadIncidentData(selectedIncident)
 }catch(e){alert(e.message)}
}

async function saveAction(){
 try{
  await api('/api/incidents/'+selectedIncident+'/actions',body({
   action:$('actionText').value,
   assigned_to:$('assigned').value,
   status:'assigned'
  }));

  $('actionText').value='';
  await loadIncidentData(selectedIncident)
 }catch(e){alert(e.message)}
}
async function resolveIncident(){
    if(!selectedIncident)return;

    if(!confirm('Resolve this incident?'))return;

    try{
        await api('/api/incidents/'+selectedIncident+'/resolve',{
            method:'POST'
        });

        alert('Incident resolved successfully.');
        await refresh();
        await selectIncident(selectedIncident);

    }catch(e){
        alert('Could not resolve incident: '+e.message);
    }
}
async function loadIncidentData(id){
 let [acts,timeline]=await Promise.all([
  api('/api/incidents/'+id+'/actions'),
  api('/api/incidents/'+id+'/timeline')
 ]);

 $('actionList').innerHTML=acts.map(a=>`
  <div class="item">
   ${esc(a.action)} · ${esc(a.assigned_to)} · ${esc(a.status)}
   ${a.status!=='completed'?`<button class="secondary" onclick="completeAction(${a.id})">Mark complete with evidence</button>`:''}
  </div>
 `).join('')||'<p class="muted">No actions assigned.</p>';

 const allCompleted = acts.length > 0 && acts.every(a => a.status === 'completed');

$('resolveArea').innerHTML = allCompleted
    ? '<button onclick="resolveIncident()">Resolve incident</button>'
    : '<p>Complete all recovery actions before resolving this incident.</p>';
 $('timeline').innerHTML=timeline.map(t=>`
  <div class="item">
   <b>${esc(t.event)}</b>
   <div class="muted">${esc(t.actor)} · ${t.created_at}</div>
  </div>
 `).join('')||'<p class="muted">No audit events.</p>'
}

async function completeAction(id){
 let ev=prompt('Enter completion evidence (required):');
 if(!ev)return;

 try{
  await api('/api/actions/'+id,{
   method:'PATCH',
   headers:{'Content-Type':'application/json'},
   body:JSON.stringify({status:'completed',completion_evidence:ev})
  });
  await loadIncidentData(selectedIncident)
 }catch(e){alert(e.message)}
}

async function loadAudit(){
 let x=await api('/api/audit');
 $('auditList').innerHTML=x.map(a=>`
  <div class="item">
   <b>${esc(a.event)}</b>
   <div class="muted">${esc(a.actor)} · ${a.created_at} · ${esc(a.details)}</div>
  </div>
 `).join('')
}

function esc(s){
 return String(s??'').replace(/[&<>"']/g,c=>({
  '&':'&amp;',
  '<':'&lt;',
  '>':'&gt;',
  '"':'&quot;',
  "'":'&#39;'
 }[c]))
}

async function loadAgent(){
 try{
  let [s,recs,jobs,notices]=await Promise.all([
   api('/api/agent/status'),
   api('/api/agent/recommendations'),
   api('/api/agent/jobs'),
   api('/api/agent/notifications')
  ]);

  $('agentStatus').innerHTML=`
   <div class="grid">
    <div class="stat">Worker<strong>${esc(s.worker)}</strong></div>
    <div class="stat">Queued jobs<strong>${s.queued_jobs}</strong></div>
    <div class="stat">Completed jobs<strong>${s.completed_jobs}</strong></div>
    <div class="stat">Pending approvals<strong>${s.pending_human_approvals}</strong></div>
   </div>
   <p class="muted">
    Notification adapter: ${esc(s.notification_adapter)}
    · Delivered notifications: ${s.notifications_delivered}
    · Blocked notifications: ${s.notifications_blocked}
    · Dead-letter jobs: ${s.dead_letter_jobs}
   </p>
  `;

  $('recommendationList').innerHTML=recs.map(r=>`
   <div class="item">
    <b>#${r.id} · Incident ${r.incident_id}: ${esc(r.title)}</b>
    <p>${esc(r.rationale)}</p>
    <p class="muted">
     Evidence: latest ${r.evidence.latest_temperature_c??'unknown'}°C
     · range ${r.evidence.configured_min_c}–${r.evidence.configured_max_c}°C
     · shipment ${esc(r.evidence.shipment_code)}
    </p>
    <span class="pill ${r.approval_status==='approved'?'good':''}">
     ${esc(r.approval_status)}
    </span>
    ${r.approval_status==='pending'?`
     <div class="row">
      <button onclick="decideRecommendation(${r.id},'approved')">Approve</button>
      <button class="secondary" onclick="decideRecommendation(${r.id},'rejected')">Reject</button>
     </div>
    `:''}
   </div>
  `).join('')||'<p class="muted">No agent recommendations yet. A recommendation is generated when a configured excursion creates an incident.</p>';

  $('agentJobs').innerHTML=jobs.map(j=>`
   <div class="item">
    Job #${j.id} · Incident ${j.incident_id} · ${esc(j.kind)}
    <span class="pill">${esc(j.status)}</span>
    <div class="muted">Attempts ${j.attempts} · ${esc(j.last_error)}</div>
   </div>
  `).join('')||'<p class="muted">No jobs yet.</p>';

  $('agentNotifications').innerHTML=notices.map(n=>`
   <div class="item">
    Incident ${n.incident_id} · ${esc(n.channel)}
    · <span class="pill">${esc(n.status)}</span>
    <div class="muted">Attempts ${n.attempts} · ${esc(n.last_error)}</div>
   </div>
  `).join('')||'<p class="muted">No notifications yet.</p>'
 }catch(e){$('agentStatus').textContent=e.message}
}

async function decideRecommendation(id,decision){
 try{
  await api('/api/agent/recommendations/'+id,{
   method:'PATCH',
   headers:{'Content-Type':'application/json'},
   body:JSON.stringify({approval_status:decision})
  });
  await loadAgent()
 }catch(e){alert(e.message)}
}

async function runTestMode(id){
  const shipment=shipments.find(s=>s.id===id);

  if(!shipment)return;

  if(!shipment.code.startsWith('TEST-')){
    return alert('Test Mode is only available for TEST- shipments.');
  }

  const confirmed=confirm(
    'Run a SIMULATED temperature-breach test for '+shipment.code+
    '?\n\nThis creates simulated readings, NOT real sensor measurements.'
  );

  if(!confirmed)return;

  try{
    const result=await api('/api/shipments/'+id+'/test-mode',{
      method:'POST'
    });

    alert(
      'Test Mode completed.\n\n'+
      'Simulated temperature: '+result.simulated_temperature_c+'°C\n'+
      'Readings created: '+result.readings_created+'\n'+
      'Incident: '+
      (result.incident_id
        ? '#'+result.incident_id+' ('+result.incident_status+')'
        : 'Not created — check breach duration.')
    );

    await refresh();

  }catch(e){
    alert('Test Mode failed: '+e.message);
  }
}

if(token)boot();
