const SET_FIELDS = [["max_hr","Max. HF (bpm)"],["lthr","Laktatschwelle HF (bpm)"],["resting_hr","Ruhepuls (bpm)"],["ftp","FTP (Watt)"],["weight_kg","Gewicht (kg)"],["startup_sync_days","Auto-Sync beim Start (Tage, 0=aus)"]];
async function loadSettings(){
  const s = await get("/api/settings");
  document.getElementById("settingsGrid").innerHTML = SET_FIELDS.map(([k,l])=>
    `<div class="set-field"><label>${l}</label><input id="set_${k}" type="number" step="any" value="${s[k]??""}"></div>`).join("");
  loadHrZones();
  loadConnStatus();
  loadUpdateCard();
}

// ── Updates (GitHub) ──
async function loadUpdateCard(){
  const box=document.getElementById("updBox"); if(!box) return;
  const btn=document.getElementById("updBtn"); const msg=document.getElementById("updMsg");
  let v={}; try{ v=await get("/api/version"); }catch(e){ box.textContent="Version unbekannt (offline?)"; return; }
  box.innerHTML=`Installiert: <b>${v.local||"?"}</b>`+(v.remote?` · GitHub: <b>${v.remote}</b>`:"");
  if(v.update_available){
    box.innerHTML+=` <span style="color:var(--green-bright)">— Update verfügbar</span>`;
    if(btn) btn.style.display = v.can_self_update?"inline-flex":"none";
    if(msg) msg.textContent = v.can_self_update?"" : "Update per update.bat (Git) bzw. neues ZIP/.exe vom Absender.";
  } else {
    if(btn) btn.style.display="none";
    box.innerHTML+=` <span style="color:var(--muted2)">— aktuell</span>`;
  }
}
async function checkUpdatesNow(){
  const m=document.getElementById("updMsg"); if(m) m.textContent="⏳ Prüfe…";
  await loadUpdateCard();
  if(m && m.textContent==="⏳ Prüfe…") m.textContent="";
}
async function runUpdate(){
  const m=document.getElementById("updMsg"), b=document.getElementById("updBtn");
  if(m) m.textContent="⏳ Aktualisiere… (kann etwas dauern)"; if(b) b.disabled=true;
  let r={}; try{ r=await postJSON("/api/update/run","POST",{}); }catch(e){ if(m)m.textContent="⚠ Update fehlgeschlagen"; if(b)b.disabled=false; return; }
  if(b) b.disabled=false;
  if(m) m.innerHTML=(r.ok?"✓ ":"⚠ ")+(r.msg||"")+(r.output?` <a class="lk" style="cursor:pointer" onclick='showImportLog(${JSON.stringify(r.output)})'>Details</a>`:"");
  if(r.ok){ toast("Update installiert – App neu starten"); loadUpdateCard(); }
}

// ── HF-Zonen: Methodik & Vorschau ──
let _hz={mode:"fixed",method:"max",pcts:[60,70,80,90],max_hr:0,rhr:0,zones:null};
let _hzBounds=[128,160,175,191];
async function loadHrZones(){
  let s={}; try{ s=await get("/api/settings"); }catch(e){}
  _hz.mode   = s.hr_zone_mode || "fixed";
  _hz.method = s.hr_zone_method || "max";
  _hz.pcts   = (Array.isArray(s.hr_zone_pcts)&&s.hr_zone_pcts.length>=4) ? s.hr_zone_pcts.slice(0,4) : [60,70,80,90];
  _hz.max_hr = parseInt(s.max_hr)||0;
  _hz.rhr    = parseInt(s.resting_hr)||0;
  _hz.zones  = s.hr_zones||null;
  const ap=document.getElementById("autoPlanChk"); if(ap) ap.checked=(s.auto_plan_mode!=="off");
  renderHrZones();
}
async function saveAutoPlan(){
  const on=document.getElementById("autoPlanChk").checked;
  await postJSON("/api/settings","POST",{auto_plan_mode:on?"on":"off"});
  toast(on?"Auto-Regelkreis aktiv":"Auto-Regelkreis aus");
}

// ── Verbindungen (Strava-OAuth + Status) ──
async function loadConnStatus(){
  const el=document.getElementById("connStatus"); if(!el) return;
  let g={has_token:false}, s={connected:false};
  try{ g=await get("/api/garmin/status"); }catch(e){}
  try{ s=await get("/api/strava/config"); }catch(e){}
  const dot=ok=>`<span style="color:${ok?'var(--green-bright)':'var(--muted2)'}">${ok?'✓ verbunden':'– nicht verbunden'}</span>`;
  el.innerHTML=`⌚ Garmin: ${dot(g.has_token)} &nbsp;·&nbsp; 🟧 Strava: ${dot(s.connected)}`;
}
async function stravaConnectDialog(){
  let s={client_id:"",has_secret:false,connected:false}; try{ s=await get("/api/strava/config"); }catch(e){}
  showModal(`<h3>Strava verbinden</h3>
    <p style="font-size:.82rem;color:var(--muted)">Einmalig: Lege auf <a class="lk" href="https://www.strava.com/settings/api" target="_blank">strava.com/settings/api</a> eine App an (Callback-Domain: <code>localhost</code>) und trage Client-ID &amp; Secret ein.</p>
    <label>Client ID</label><input id="sv_id" value="${(s.client_id||'').replace(/"/g,'&quot;')}">
    <label>Client Secret ${s.has_secret?'<span style="color:var(--green-bright);font-size:.75rem">(gesetzt – leer lassen zum Behalten)</span>':''}</label><input id="sv_sec" type="password" placeholder="${s.has_secret?'••••••':'Client Secret'}">
    <div id="sv_msg" style="font-size:.8rem;color:var(--muted);margin-top:8px">${s.connected?'✓ aktuell verbunden':''}</div>
    <div class="btnrow"><button class="btn btn-primary" id="sv_btn" onclick="stravaAuthorize()">Speichern &amp; Autorisieren</button>
      <button class="btn btn-ghost" onclick="closeModal()">Abbrechen</button></div>`);
}
async function stravaAuthorize(){
  const m=document.getElementById("sv_msg"); m.textContent="⏳ Speichere…";
  const body={client_id:val("sv_id")}; const sec=val("sv_sec"); if(sec) body.client_secret=sec;
  if(!body.client_id){ m.innerHTML="⚠ Client ID fehlt"; return; }
  await postJSON("/api/strava/config","POST",body);
  // zur Strava-Autorisierung weiterleiten (kehrt über /api/strava/callback zurück)
  window.location.href="/api/strava/connect";
}
function _hzFromBounds(b){ return [[0,b[0]-1],[b[0],b[1]-1],[b[1],b[2]-1],[b[2],b[3]-1],[b[3],null]]; }
function _hzCompute(method,max,rhr,pcts){
  max=parseInt(max)||0; rhr=parseInt(rhr)||0;
  if(max<=0) return null;
  const edge=p=>{ const f=parseFloat(p)/100; return (method==="hrr"&&rhr>0)?Math.round(rhr+f*(max-rhr)):Math.round(f*max); };
  return _hzFromBounds(pcts.slice(0,4).map(edge));
}
function _hzPreview(zones){
  if(!zones) return `<div style="color:var(--muted);font-size:.82rem">Max. HF fehlt – bitte oben unter „Athleten-Werte" eintragen und speichern.</div>`;
  const nm=["Z1 · Erholung","Z2 · Grundlage","Z3 · Tempo","Z4 · Schwelle","Z5 · VO2max"];
  const col=["#3aa3ff","#34d27b","#ffd24a","#ff8c42","#ff5d5d"];
  return `<div class="hz-prev">`+zones.map((z,i)=>
    `<div class="hz-row"><span class="hz-dot" style="background:${col[i]}"></span><span class="hz-nm">${nm[i]}</span><span class="hz-bpm">${z[0]}–${z[1]==null?"max":z[1]}<span style="color:var(--muted2)"> bpm</span></span></div>`).join("")+`</div>`;
}
function renderHrZones(){
  const el=document.getElementById("hrZoneBox"); if(!el) return;
  const modeSel=`<div class="set-field"><label>Quelle der Zonen</label>
    <select id="hz_mode" class="hz-sel" onchange="_hz.mode=this.value;renderHrZones()">
      <option value="fixed"${_hz.mode==="fixed"?" selected":""}>Fixe Eigenwerte (manuell)</option>
      <option value="percent"${_hz.mode==="percent"?" selected":""}>Prozentual berechnet (Vorschlag)</option>
    </select></div>`;
  let body="", zones;
  if(_hz.mode==="percent"){
    zones=_hzCompute(_hz.method,_hz.max_hr,_hz.rhr,_hz.pcts);
    const methodSel=`<div class="set-field"><label>Methode</label>
      <select id="hz_method" class="hz-sel" onchange="_hz.method=this.value;renderHrZones()">
        <option value="max"${_hz.method==="max"?" selected":""}>% der max. HF (HFmax ${_hz.max_hr||"?"})</option>
        <option value="hrr"${_hz.method==="hrr"?" selected":""}>Karvonen · % HF-Reserve (max ${_hz.max_hr||"?"} − Ruhe ${_hz.rhr||"?"})</option>
      </select></div>`;
    const lab=["Z1→Z2","Z2→Z3","Z3→Z4","Z4→Z5"];
    const pctIn=`<div class="set-field"><label>Grenzen (%)</label><div style="display:flex;gap:6px;flex-wrap:wrap">`+
      _hz.pcts.slice(0,4).map((p,i)=>`<input type="number" min="30" max="100" value="${p}" title="${lab[i]}" onchange="_hz.pcts[${i}]=parseFloat(this.value)||0;renderHrZones()" class="hz-num">`).join("")+
      `</div></div>`;
    body=methodSel+pctIn;
  } else {
    const z=(_hz.zones&&_hz.zones.length>=5)?_hz.zones:[[0,127],[128,159],[160,174],[175,190],[191,null]];
    _hzBounds=[ (z[0][1]||0)+1, (z[1][1]||0)+1, (z[2][1]||0)+1, (z[3][1]||0)+1 ];
    const lab=["Z2 ab","Z3 ab","Z4 ab","Z5 ab"];
    body=`<div class="set-field"><label>Zonen-Grenzen (bpm)</label><div style="display:flex;gap:6px;flex-wrap:wrap">`+
      _hzBounds.map((v,i)=>`<input type="number" min="60" max="230" value="${v}" title="${lab[i]}" onchange="_hzBounds[${i}]=parseInt(this.value)||0;document.getElementById('hzPreview').innerHTML=_hzPreview(_hzFromBounds(_hzBounds))" class="hz-num">`).join("")+
      `</div></div>`;
    zones=_hzFromBounds(_hzBounds);
  }
  el.innerHTML=`<div class="set-grid">${modeSel}${body}</div><div id="hzPreview" style="margin-top:10px">${_hzPreview(zones)}</div>`;
}
async function saveHrZones(){
  const msg=document.getElementById("hrZoneMsg");
  const body = _hz.mode==="percent"
    ? {hr_zone_mode:"percent", hr_zone_method:_hz.method, hr_zone_pcts:_hz.pcts.slice(0,4)}
    : {hr_zone_mode:"fixed", hr_zones:_hzFromBounds(_hzBounds)};
  const r=await postJSON("/api/settings","POST",body);
  if(r.hr_zones){ _hz.zones=r.hr_zones; const p=document.getElementById("hzPreview"); if(p) p.innerHTML=_hzPreview(r.hr_zones); }
  if(msg) msg.textContent="✓ gespeichert – wirkt nach Reload auf Auswertungen";
  toast("HF-Zonen gespeichert");
}
async function saveSettings(){
  const body={}; SET_FIELDS.forEach(([k])=>{ const v=document.getElementById("set_"+k).value; if(v!=="") body[k]=parseFloat(v); });
  await postJSON("/api/settings","POST",body);
  document.getElementById("setMsg").textContent="✓ gespeichert – wirkt nach Reload auf alle Berechnungen";
  toast("Einstellungen gespeichert");
}

// ── Trainingsplanung (planner_prefs) ──
const DOW_DE=["Mo","Di","Mi","Do","Fr","Sa","So"];
let _prefDefaults={};
async function loadPrefs(){
  const r=await get("/api/planner-prefs"); const c=r.current||{}; _prefDefaults=r.defaults||{};
  const dayOpts=(sel)=>DOW_DE.map((d,i)=>`<option value="${i}" ${sel===i?"selected":""}>${d}</option>`).join("");
  const qd=(c.quality_days||[]);
  document.getElementById("prefsGrid").innerHTML=`
    <div class="set-field"><label>Readiness-Politik</label>
      <select id="pf_readiness_mode">
        <option value="suggest" ${c.readiness_mode==="suggest"?"selected":""}>Nur vorschlagen</option>
        <option value="auto" ${c.readiness_mode==="auto"?"selected":""}>Automatisch abschwächen</option>
      </select></div>
    <div class="set-field"><label>Long-Run-Tag</label><select id="pf_long_run_day">${dayOpts(c.long_run_day)}</select></div>
    <div class="set-field"><label>Qualitätstag 1</label><select id="pf_q1">${dayOpts(qd[0])}</select></div>
    <div class="set-field"><label>Qualitätstag 2</label><select id="pf_q2">${dayOpts(qd[1])}</select></div>
    <div class="set-field"><label>Max. harte Tage/Woche</label><input id="pf_max_hard_per_week" type="number" min="0" max="5" value="${c.max_hard_per_week??2}"></div>
    <div class="set-field"><label>Re-Plan max. Verschiebung (Tage)</label><input id="pf_max_shift_days" type="number" min="1" max="10" value="${c.max_shift_days??5}"></div>
    <div class="set-field"><label>Nächste Std. nicht ändern</label><input id="pf_freeze_next_hours" type="number" min="0" max="72" value="${c.freeze_next_hours??24}"></div>
    <div class="set-field"><label>Erholungswoche jede n-te (Deload)</label><input id="pf_recovery_week_every" type="number" min="2" max="8" value="${c.recovery_week_every??4}"></div>
    <div class="set-field"><label>Volumen-Rampe/Woche (%)</label><input id="pf_weekly_ramp_pct" type="number" min="0" max="20" value="${c.weekly_ramp_pct??8}"></div>
    <div class="set-field"><label>Easy-Dauer Basis (min)</label><input id="pf_default_easy_min" type="number" min="20" max="120" value="${c.default_easy_min??50}"></div>
    <div class="set-field"><label>Long-Run Basis (min)</label><input id="pf_long_run_min" type="number" min="40" max="240" value="${c.long_run_min??85}"></div>
    <div class="set-field"><label>Paces aus Tests/Prognose</label>
      <select id="pf_paces_from_tests"><option value="1" ${c.paces_from_tests!==false?"selected":""}>Ja</option><option value="0" ${c.paces_from_tests===false?"selected":""}>Nein (fix)</option></select></div>`;
}
async function savePrefs(){
  const num=id=>{const v=document.getElementById(id).value; return v===""?null:parseInt(v);};
  const body={
    readiness_mode:document.getElementById("pf_readiness_mode").value,
    long_run_day:num("pf_long_run_day"),
    quality_days:[num("pf_q1"),num("pf_q2")].filter(x=>x!=null),
    max_hard_per_week:num("pf_max_hard_per_week"),
    max_shift_days:num("pf_max_shift_days"),
    freeze_next_hours:num("pf_freeze_next_hours"),
    recovery_week_every:num("pf_recovery_week_every"),
    weekly_ramp_pct:num("pf_weekly_ramp_pct"),
    default_easy_min:num("pf_default_easy_min"),
    long_run_min:num("pf_long_run_min"),
    paces_from_tests:document.getElementById("pf_paces_from_tests").value==="1",
  };
  await postJSON("/api/planner-prefs","POST",body);
  document.getElementById("prefMsg").textContent="✓ gespeichert – wirkt auf neue Vorschläge";
  toast("Planungs-Einstellungen gespeichert");
}

// ── Goals management ──
function _goalManageRow(g){
  const t={race:"Wettkampf",performance:"Individuell",habit:"Gewohnheit"}[g.goal_type]||"Wettkampf";
  return `<div class="goal"><div class="goal-head">
      ${g.priority?`<span class="prio prio-${g.priority}">${g.priority}</span>`:''}
      <strong>${g.title}</strong><span class="gtag">${t}</span>${g.code?`<span class="gtag">${g.code}</span>`:''}
      <span class="countdown">${g.days_left==null?"":(g.days_left<0?"vor "+(-g.days_left)+" T":"in "+g.days_left+" T")}</span>
    </div>
    <div class="goal-meta">🎯 ${g.target_value??"—"}${g.target_date?" · "+g.target_date:""}${g.sport_type?" · "+g.sport_type:""}</div>
    <div class="btnrow"><button class="btn btn-ghost" onclick='editGoal(${JSON.stringify(g)})'>Bearbeiten</button>
      <button class="btn btn-danger" onclick="delGoal(${g.id})">Löschen</button></div>
    </div>`;
}
async function loadGoalsManage(){
  const goals = await get("/api/goals");
  const up=goals.filter(g=>g.days_left==null||g.days_left>=0);
  const past=goals.filter(g=>g.days_left!=null&&g.days_left<0);
  let html = up.length ? up.map(_goalManageRow).join("") : "<p style='color:var(--muted)'>Keine kommenden Ziele.</p>";
  if(past.length){
    html += `<div class="kb-cat" style="margin-top:18px">Vergangene (${past.length})</div>` + past.map(_goalManageRow).join("");
  }
  document.getElementById("goalsManage").innerHTML = html;
}
function editGoal(g){
  g = g||{};
  const v=(k,d="")=>g[k]!=null?g[k]:d;
  const opt=(val,cur,t)=>`<option value="${val}" ${cur===val?"selected":""}>${t}</option>`;
  showModal(`<h3>${g.id?"Ziel bearbeiten":"Neues Ziel"}</h3>
    <label>Titel</label><input id="g_title" value="${v('title')}">
    <label>Art</label><select id="g_type">${opt('race',v('goal_type','race'),'Wettkampf')}${opt('performance',v('goal_type'),'Individuell (z.B. 5km-Zeit)')}${opt('habit',v('goal_type'),'Gewohnheit')}</select>
    <label>Priorität</label><select id="g_prio">${["A","B","C"].map(p=>`<option ${v('priority')===p?"selected":""}>${p}</option>`).join("")}</select>
    <label>Datum (bei Wettkampf)</label><input id="g_date" type="date" value="${(v('target_date')||'').slice(0,10)}">
    <label>Zielwert</label><input id="g_val" value="${v('target_value')}" placeholder="z.B. sub 4:00 / 5km sub 20">
    <label>Sportart</label><input id="g_sport" value="${v('sport_type')}" placeholder="Run / Hyrox / …">
    <label>Kurz-Code</label><input id="g_code" value="${v('code')}" placeholder="z.B. MARA">
    <label>Notizen</label><textarea id="g_notes" rows="2">${v('notes')}</textarea>
    <div class="btnrow"><button class="btn btn-primary" onclick="saveGoal(${g.id||'null'})">Speichern</button>
      <button class="btn btn-ghost" onclick="closeModal()">Abbrechen</button></div>`);
}
async function saveGoal(id){
  const body={ title:val("g_title"), goal_type:val("g_type"), priority:val("g_prio"), target_date:val("g_date"),
    target_value:val("g_val"), sport_type:val("g_sport"), code:val("g_code"), notes:val("g_notes") };
  if(id) await postJSON("/api/goals/"+id,"PATCH",body);
  else   await postJSON("/api/goals","POST",body);
  closeModal(); loadGoalsManage(); reloadAll(); toast("Ziel gespeichert");
}
async function delGoal(id){ if(confirm("Ziel löschen?")){ await postJSON("/api/goals/"+id,"DELETE"); loadGoalsManage(); reloadAll(); } }

// ── Import ──
let _lastImport={days:7,source:"all"};
let _impPoll=null;
async function runImport(days, source){
  days = days||7; source = source||"all"; _lastImport={days,source};
  const msgEl = document.getElementById("importMsg");
  // Proaktiv: fehlt der Garmin-Token, erst das Login-Fenster zeigen (statt ins Leere zu importieren)
  if(source==="garmin" || source==="all"){
    let st=null; try{ st=await get("/api/garmin/status"); }catch(e){}
    if(st && !st.has_token){ garminLoginDialog(); return; }   // nach Login ruft der Dialog runImport erneut
  }
  startImportProgress(days, source);          // Hyrox-Ladescreen mit Statustext
  toast("Import gestartet…");
  try { await postJSON("/api/trigger-import","POST",{days,source}); }   // kehrt sofort zurück
  catch(e){ stopImportProgress("⚠ Verbindungsfehler"); return; }
  _pollImport(msgEl);                          // echten Status pollen, statt zu blockieren
}
function _pollImport(msgEl){
  if(_impPoll){ clearInterval(_impPoll); }
  _impPoll=setInterval(async ()=>{
    let s; try{ s=await get("/api/import-status"); }catch(e){ return; }   // transient → weiter pollen
    if(!s || s.running || !s.done) return;
    clearInterval(_impPoll); _impPoll=null;
    const r=s.result||{}; const out=((r.output||"")+"\n"+(r.errors||"")).trim();
    if(r.garmin_login_required){
      if(_impTimer){ clearInterval(_impTimer); _impTimer=null; }
      bootDone();
      if(msgEl) msgEl.innerHTML = `Strava ${r.strava_ok?"✓":"⚠"} · Garmin: Login nötig`;
      if(r.strava_ok) reloadAll();
      garminLoginDialog();
      return;
    }
    const msg = r.success ? "✓ Import fertig" : "⚠ Import-Problem";
    stopImportProgress(msg);
    if(msgEl) msgEl.innerHTML = `${msg} <a class="lk" style="cursor:pointer" onclick='showImportLog(${JSON.stringify(out)})'>Details</a>`;
    toast(msg);
    if(r.success) reloadAll();
    else { console.warn("Import-Ausgabe:", r); showImportLog(out); }
  }, 1500);
}
function showImportLog(out){
  showModal(`<h3>Import-Protokoll</h3>
    <pre style="white-space:pre-wrap;font-size:.74rem;color:var(--muted);max-height:55vh;overflow:auto;background:var(--bg2);border:1px solid var(--border);border-radius:10px;padding:12px">${(out||"keine Ausgabe").replace(/</g,'&lt;')}</pre>
    <p style="font-size:.74rem;color:var(--muted2);margin-top:8px">Tipp: In der Konsole zeigt <code>python applog.py 2</code> die letzten Läufe.</p>
    <div class="btnrow"><button class="btn btn-ghost" onclick="closeModal()">Schließen</button></div>`);
}
async function garminLoginDialog(){
  let st={email:""}; try{ st=await get("/api/garmin/status"); }catch(e){}
  showModal(`<h3>Garmin-Login</h3>
    <p style="font-size:.82rem;color:var(--muted)">Einmalig nötig – danach merkt sich die App den Login (Token). Passwort wird nicht gespeichert.</p>
    <label>E-Mail</label><input id="gl_email" value="${st.email||''}" autocomplete="username">
    <label>Passwort</label><input id="gl_pw" type="password" autocomplete="current-password">
    <div id="gl_msg" style="font-size:.8rem;color:var(--muted);margin-top:8px"></div>
    <div class="btnrow"><button class="btn btn-primary" id="gl_btn" onclick="garminLoginSubmit()">Anmelden</button>
      <button class="btn btn-ghost" onclick="closeModal()">Abbrechen</button></div>`);
}
async function garminLoginSubmit(){
  const m=document.getElementById("gl_msg"); m.textContent="⏳ Anmelden…";
  document.getElementById("gl_btn").disabled=true;
  const r=await postJSON("/api/garmin/login","POST",{email:val("gl_email"),password:val("gl_pw")});
  document.getElementById("gl_btn").disabled=false;
  if(r.mfa_required){ garminMfaDialog(); return; }
  if(r.ok){ closeModal(); toast("Garmin verbunden"); runImport(_lastImport.days,_lastImport.source||"garmin"); return; }
  m.innerHTML=`⚠ ${r.error||"Login fehlgeschlagen"}`;
}
function garminMfaDialog(){
  showModal(`<h3>Garmin MFA-Code</h3>
    <p style="font-size:.82rem;color:var(--muted)">Gib den Code aus deiner Authenticator-App oder E-Mail ein.</p>
    <label>MFA-Code</label><input id="gl_mfa" inputmode="numeric" autocomplete="one-time-code">
    <div id="gl_msg2" style="font-size:.8rem;color:var(--muted);margin-top:8px"></div>
    <div class="btnrow"><button class="btn btn-primary" id="gl_mbtn" onclick="garminMfaSubmit()">Bestätigen</button>
      <button class="btn btn-ghost" onclick="closeModal()">Abbrechen</button></div>`);
}
async function garminMfaSubmit(){
  const m=document.getElementById("gl_msg2"); m.textContent="⏳ Prüfe Code…";
  document.getElementById("gl_mbtn").disabled=true;
  const r=await postJSON("/api/garmin/mfa","POST",{code:val("gl_mfa")});
  document.getElementById("gl_mbtn").disabled=false;
  if(r.ok){ closeModal(); toast("Garmin verbunden"); runImport(_lastImport.days,_lastImport.source||"garmin"); return; }
  m.innerHTML=`⚠ ${r.error||"Code abgelehnt"}`;
}

async function syncGoogle(){
  const el=document.getElementById("gcalMsg"); el.textContent="⏳ Synchronisiere…";
  const r=await postJSON("/api/sync-google","POST",{days:120});
  if(r.success){ el.textContent=`✓ ${r.created} neu, ${r.updated} aktualisiert, ${r.deleted} entfernt`; toast("Google-Kalender synchronisiert"); }
  else { el.innerHTML=`⚠ ${r.error||"Fehler"}`; toast("Sync fehlgeschlagen"); }
}

// ── Kalender ──
