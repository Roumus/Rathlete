async function loadKnowledge(){
  try{
    const kb=await get("/api/knowledge"); const cats={};
    kb.principles.forEach(p=>(cats[p.category]=cats[p.category]||[]).push(p));
    document.getElementById("kbPrinciples").innerHTML = Object.entries(cats).map(([cat,items])=>`
      <div class="kb-cat">${cat}</div>${items.map(p=>`<div class="kb-row">
        <div><span class="kb-feat">${p.feature}</span><span class="conf conf-${p.confidence}">${p.confidence}</span></div>
        <div style="font-size:.85rem;margin:5px 0">${p.principle}</div>
        <div style="font-size:.78rem;color:var(--muted)">⚙️ ${p.implementation}</div>
        <div class="kb-refs">${p.references.map(r=>`<span class="kb-grade grade-${r.evidence_grade}">${r.evidence_grade}</span>`+(r.url?`<a href="${r.url}" target="_blank">${r.authors} (${r.year})</a>`:`${r.authors} (${r.year})`)).join(" · ")}</div>
      </div>`).join("")}`).join("");
    document.getElementById("kbReferences").innerHTML = kb.references.map(r=>`<div class="ref-card">
      <span class="kb-grade grade-${r.evidence_grade}">${r.evidence_grade}</span>
      <strong>${r.authors} (${r.year})</strong> — ${r.title}<br>
      <span style="color:var(--muted)">${r.source}${r.ref_type?" · "+r.ref_type:""}</span>
      ${r.url?` · <a class="lk" href="${r.url}" target="_blank">Link</a>`:""}
      <div style="font-size:.8rem;color:var(--muted);margin-top:4px">${r.summary}</div></div>`).join("");
  }catch(e){ document.getElementById("kbPrinciples").innerHTML="⚠️ Wissensbasis nicht ladbar."; }
}

Chart.defaults.color="rgba(210,230,216,.45)";
Chart.defaults.borderColor="rgba(255,255,255,.05)";
Chart.defaults.font.family="'JetBrains Mono',ui-monospace,monospace";
Chart.defaults.font.size=11;

function reloadAll(){ main(); loadLocations(); }

// ── Ziele: Slot-Logik für die Hauptansicht ──
function _goalCard(g, badge){
  if(!g) return `<div class="goal" style="opacity:.45"><div class="goal-meta">${badge}: noch keins</div></div>`;
  const dl=g.days_left, cd=dl==null?"":(dl<0?"vorbei":`in ${dl} Tagen`);
  return `<div class="goal"><div class="goal-head"><span class="gtag">${badge}</span>${g.priority?`<span class="prio prio-${g.priority}">${g.priority}</span>`:''}
    <strong>${g.title}</strong><span class="countdown">${cd}</span></div>
    <div class="goal-meta">🎯 ${g.target_value??"—"}${g.sport_type?" · "+g.sport_type:""}${g.week_sessions!=null?" · diese Woche "+g.week_sessions+" Einheit(en)":""}</div></div>`;
}
function goalSlots(goals){
  const up=(goals||[]).filter(g=>g.days_left==null||g.days_left>=0);
  const byDate=a=>[...a].sort((x,y)=>((x.days_left==null?1e9:x.days_left)-(y.days_left==null?1e9:y.days_left)));
  const indiv=up.filter(g=>g.goal_type==="performance");
  const races=up.filter(g=>g.goal_type!=="performance");
  const haupt = byDate(races.filter(g=>g.priority==="A"))[0] || byDate(races)[0] || null;
  const next  = byDate(races.filter(g=>g!==haupt))[0] || null;
  const ind   = byDate(indiv)[0] || null;
  let h=_goalCard(haupt,"Hauptziel")+_goalCard(next,"Nächster Wettkampf")+_goalCard(ind,"Individualziel");
  const past=(goals||[]).filter(g=>g.days_left!=null&&g.days_left<0).length;
  if(past) h+=`<div style="font-size:.7rem;color:var(--muted2);margin-top:8px">${past} vergangene · Verwaltung im Reiter „Einstellungen"</div>`;
  return h;
}

async function main(){
  try{
    bootStatus("Lade Trainingsdaten…");
    const _r = await Promise.allSettled([
      get("/api/readiness"), get("/api/wellness?days=30"),
      get("/api/activities?days=14&limit=15"), get("/api/plan?days=10"), get("/api/goals"),
    ]);
    const _v=(i,d)=>_r[i].status==="fulfilled"?_r[i].value:d;
    const ready  = _v(0,{level:"",advice:"",flags:[],form:{},wellness:{}});
    const wellness = _v(1,[]);
    const acts   = _v(2,[]);
    const plan   = _v(3,{workouts:[],phase:{}});
    const goals  = _v(4,[]);
    const NAMES=["Readiness","Wellness","Aktivitäten","Plan","Ziele"];
    const failed=_r.map((x,i)=>x.status==="rejected"?NAMES[i]:null).filter(Boolean);
    for(let i=1;i<=5;i++) bootPip(i);
    document.getElementById("updated").textContent = "Stand "+new Date().toLocaleString("de-DE",{day:"2-digit",month:"2-digit",hour:"2-digit",minute:"2-digit"});
    const errEl=document.getElementById("err");
    if(failed.length){ errEl.style.display="block"; errEl.textContent="Konnte nicht laden: "+failed.join(", ")+". Läuft api_server.py? Konsole (F12) zeigt Details."; }
    else { errEl.style.display="none"; }

    const labels={green:"Bereit",yellow:"Vorsicht",red:"Erholung"};
    const rcol={green:"#34d27b",yellow:"#ffd60a",red:"#ff5c5c"}[ready.level]||"#34d27b";
    const pct=Math.max(8,Math.min(100,100-(ready.score||0)*15));   // Readiness-Score → Ring-Füllung
    const R=52, C=2*Math.PI*R, off=C*(1-pct/100);
    document.getElementById("readiness").innerHTML =
      `<div style="display:flex;gap:24px;align-items:center;flex-wrap:wrap">
        <svg width="134" height="134" viewBox="0 0 134 134" style="flex:0 0 auto">
          <circle cx="67" cy="67" r="${R}" fill="none" stroke="rgba(255,255,255,.07)" stroke-width="10"/>
          <circle cx="67" cy="67" r="${R}" fill="none" stroke="${rcol}" stroke-width="10" stroke-linecap="round"
            stroke-dasharray="${C.toFixed(1)}" stroke-dashoffset="${off.toFixed(1)}"
            transform="rotate(-90 67 67)" style="filter:drop-shadow(0 0 6px ${rcol}66);transition:stroke-dashoffset 1s ease"/>
          <text x="67" y="62" text-anchor="middle" fill="${rcol}" style="font:700 1.6rem var(--font-mono)">${Math.round(pct)}</text>
          <text x="67" y="84" text-anchor="middle" fill="var(--muted)" style="font:.6rem var(--font-mono);letter-spacing:.15em">READINESS</text>
        </svg>
        <div style="flex:1;min-width:180px">
          <span class="badge ${ready.level}">${labels[ready.level]}</span>
          <p style="margin-top:12px;font-size:1rem">${ready.advice}</p>
          <ul class="flags">${ready.flags.map(f=>`<li>${f}</li>`).join("")}</ul>
        </div>
      </div>`;

    const f=ready.form||{};
    const tsbColor=f.tsb<-25?"var(--red)":f.tsb<-10?"var(--yellow)":"var(--green)";
    document.getElementById("formKpis").innerHTML = kpi(f.ctl,"CTL · Fitness")+kpi(f.atl,"ATL · Ermüdung")+kpi(f.tsb,"TSB · Form",tsbColor);

    const w=ready.wellness||{};
    document.getElementById("wellnessKpis").innerHTML =
      kpi(w.hrv_rmssd?w.hrv_rmssd+" ms":null,"HRV")+kpi(w.resting_hr,"Ruhepuls")+
      kpi(w.sleep_hours?w.sleep_hours+" h":null,"Schlaf")+kpi(w.body_battery,"Body Battery");

    loadSeasonArc();
    loadFitness();
    loadWeekly(0);
    loadInterference();
    loadMorning();

    const wd=wellness.slice().reverse();
    if(charts.hrv) charts.hrv.destroy();
    charts.hrv = new Chart(document.getElementById("hrvChart"),{ type:"line",
      data:{ labels:wd.map(d=>fmtDate(d.date)), datasets:[
        {label:"HRV (ms)",data:wd.map(d=>d.hrv_rmssd),borderColor:"#5cf0a0",borderWidth:2.5,pointRadius:0,tension:.35,spanGaps:true,fill:true,backgroundColor:cgrad("hrvChart","#34d27b")},
        {label:"Ruhepuls",data:wd.map(d=>d.resting_hr),borderColor:"#7cc4ff",borderWidth:1.5,pointRadius:0,tension:.35,spanGaps:true},
      ]}, options:chartBase() });
    if(charts.sleep) charts.sleep.destroy();
    const so=chartBase(); so.scales.y1={position:"right",min:0,max:100,grid:{display:false},border:{display:false},ticks:{font:{size:10}}};
    charts.sleep = new Chart(document.getElementById("sleepChart"),{
      data:{ labels:wd.map(d=>fmtDate(d.date)), datasets:[
        {type:"bar",label:"Schlaf (h)",data:wd.map(d=>d.sleep_hours),backgroundColor:"rgba(124,196,255,.35)",borderRadius:3,borderSkipped:false},
        {type:"line",label:"Body Battery",data:wd.map(d=>d.body_battery),borderColor:"#5cf0a0",borderWidth:2,pointRadius:0,tension:.35,spanGaps:true,yAxisID:"y1"},
      ]}, options:so });

    document.getElementById("goalsPanel").innerHTML = goalSlots(goals);

    document.getElementById("phasePill").textContent = plan.phase?.name ?? "";
    const todayIso=iso(new Date()); const statusIcon={done:"✅",skipped:"⏭️",planned:""};
    document.getElementById("planList").innerHTML = plan.workouts.map(w=>`
      <div class="plan-item ${w.date===todayIso?"today":""}" ${w.event_type!=="blocked"?`onclick="openWorkout(${w.id})" style="cursor:pointer"`:""}>
        <span class="plan-date">${new Date(w.date).toLocaleDateString("de-DE",{weekday:"short",day:"2-digit",month:"2-digit"})}</span>
        <span><span class="dot ${w.intensity}"></span><strong>${w.title}</strong>${w.duration_min?` · ${w.duration_min}min`:""}<br>
        <span style="color:var(--muted);font-size:.78rem">${w.description??""}</span></span>
        <span class="plan-status">${(w.goal_codes||"").split(",").filter(Boolean).map(c=>`<span class="gtag">${c}</span>`).join("")} ${statusIcon[w.status]??""}</span>
      </div>`).join("") || "<p style='color:var(--muted)'>Keine geplanten Einheiten.</p>";

    window._actById = {}; acts.forEach(a=>window._actById[a.id]=a);
    document.getElementById("actTable").innerHTML =
      `<tr><th>Datum</th><th>Sport</th><th>Name</th><th>Dauer</th><th>Distanz</th><th>Ø HF</th><th>Pace</th><th>↑m</th><th>°C</th><th></th></tr>` +
      acts.map(a=>{ const nm=(a.name||"").replace(/'/g,""); return `<tr style="cursor:pointer" onclick="openActivity(window._actById['${a.id}'])">
        <td>${a.date_short}</td><td>${a.sport_type??""}</td><td>${a.name??""} <span class="src">${a.source}</span></td>
        <td>${a.duration_formatted}</td><td>${a.distance_km?a.distance_km+" km":"–"}</td><td>${a.avg_hr??"–"}</td><td>${a.pace_formatted}</td>
        <td>${a.elevation_m!=null?Math.round(a.elevation_m):"–"}</td><td>${a.avg_temp_c!=null?a.avg_temp_c+"°":"–"}</td>
        <td style="white-space:nowrap;text-align:right" onclick="event.stopPropagation()"><button class="infoi" title="Bewerten" onclick="openFeedback('${a.id}','${nm}')">★</button> <button class="infoi" title="Diagnose" onclick="openActivity(window._actById['${a.id}'])">⌕</button></td>
      </tr>`; }).join("");

    window.showAnalysis = async (id,name)=>{
      const p=document.getElementById("analysisPanel"); p.style.display="block"; p.innerHTML="⏳ Analysiere "+name+"…";
      try{
        const a=await get("/api/activity/"+id+"/analysis");
        if(a.error){ p.innerHTML="⚠️ "+a.error; return; }
        let html=`<strong>${name}</strong> · Last: ${a.load??"–"}`;
        if(a.decoupling_pct!=null){ const c=a.decoupling_pct>5?"var(--red)":"var(--green)";
          html+=` · HF-Decoupling: <span style="color:${c}">${a.decoupling_pct}%</span> ${a.decoupling_pct>5?"(aerobe Ermüdung)":"(stabil)"}`; }
        if(a.pace_decay_pct!=null) html+=` · Pace-Zerfall 2. Hälfte: ${a.pace_decay_pct>0?"+":""}${a.pace_decay_pct}%`;
        if(a.km_splits_sec){ const fmt=s=>Math.floor(s/60)+":"+String(s%60).padStart(2,"0");
          html+=`<br>Splits: ${a.km_splits_sec.map((s,i)=>`<span style="margin-right:8px">km${i+1} ${fmt(s)}</span>`).join("")}`; }
        if(a.zone_pct) html+=`<br>Zonen: ${a.zone_pct.map((z,i)=>`Z${i+1} ${z}%`).join(" · ")}`;
        if(a.note) html+=`<br>${a.note}`;
        p.innerHTML=html;
      }catch(e){ p.innerHTML="⚠️ Analyse fehlgeschlagen – Server mit Internetzugang?"; }
    };
    bootPip(6); bootPip(7); bootPip(8);
  }catch(e){
    const errEl=document.getElementById("err"); errEl.style.display="block";
    errEl.textContent="Fehler beim Laden: "+(e&&e.message?e.message:e)+" – läuft api_server.py?";
    console.error(e);
  } finally {
    bootDone();
  }
}

// ── Lade-Anzeige (Hyrox-Stationen füllen sich) ──
const BOOT_PIPS=["SkiErg","Sled Push","Sled Pull","Burpees","Row","Farmers","Lunges","Wall Balls"];
// Schlichte Inline-SVG-Piktogramme (monochrom, currentColor → grau/grün umfärbbar)
const _svg=p=>`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${p}</svg>`;
const HX_ICONS=[
  _svg('<path d="M7 5l5 4 5-4"/><path d="M7 11l5 4 5-4"/>'),                                  /* SkiErg: Doppel-Zug */
  _svg('<rect x="4" y="7" width="11" height="6" rx="1"/><path d="M3 17h15"/><path d="M18 10h3"/><path d="M19 8l2 2-2 2"/>'),  /* Sled Push */
  _svg('<rect x="9" y="7" width="11" height="6" rx="1"/><path d="M6 17h15"/><path d="M9 10H3"/><path d="M5 8L3 10l2 2"/>'),   /* Sled Pull */
  _svg('<circle cx="6" cy="6" r="1.8"/><path d="M3 19q7 -13 17 -1"/><path d="M20 18l1 -3"/>'),  /* Burpee Broad Jump */
  _svg('<circle cx="17" cy="8" r="3"/><path d="M14 9L4 7"/><path d="M3 16q3 2 6 0t6 0t6 0"/>'),  /* Rowing */
  _svg('<path d="M7 4v16"/><path d="M5 7h4M5 17h4"/><path d="M17 4v16"/><path d="M15 7h4M15 17h4"/>'),  /* Farmers Carry */
  _svg('<path d="M8 4h8l1.2 6a5.2 5.2 0 0 1-10.4 0z"/><path d="M9 21l2-4M15 21l-2-4"/>'),       /* Sandbag Lunges */
  _svg('<circle cx="8" cy="16" r="3"/><path d="M8 13V4"/><path d="M6 6l2-2 2 2"/><path d="M14 4h7"/>'),  /* Wall Balls */
];
function bootInit(){
  const el=document.getElementById("bootPips"); if(!el) return;
  el.innerHTML=BOOT_PIPS.map((n,i)=>`<div class="bpip" id="bpip${i+1}"><span class="bpip-dot">${HX_ICONS[i]||''}</span><span class="bpip-lbl">${n}</span></div>`).join("");
}
function bootPip(n){ const p=document.getElementById("bpip"+n); if(p) p.classList.add("on");
  const pct=Math.round(n/8*100); const bar=document.getElementById("bootBar"); if(bar) bar.style.width=pct+"%";
  const st=document.getElementById("bootPct"); if(st) st.textContent=pct+"%"; }
function bootStatus(t){ const s=document.getElementById("bootStatus"); if(s) s.textContent=t; }
function bootDone(){ const b=document.getElementById("boot"); if(b){ b.classList.add("hide"); setTimeout(()=>b.style.display="none",450); } }

// ── Lade-Overlay auch für den Import nutzen ──
let _impTimer=null;
function bootReset(title){
  const b=document.getElementById("boot"); if(!b) return;
  b.style.display="flex"; b.classList.remove("hide");
  const t=document.getElementById("bootTitle"); if(t) t.textContent=title||"Lädt…";
  document.querySelectorAll(".bpip").forEach(p=>p.classList.remove("on"));
  const bar=document.getElementById("bootBar"); if(bar) bar.style.width="0%";
  const pct=document.getElementById("bootPct"); if(pct) pct.textContent="0%";
}
function bootBackground(){ const b=document.getElementById("bootBgBtn"); if(b) b.style.display="none"; bootDone(); toast("Import läuft im Hintergrund – Daten erscheinen automatisch"); }
function startImportProgress(days, source){
  bootReset("Importiere Daten…");
  const bg=document.getElementById("bootBgBtn"); if(bg) bg.style.display="inline-flex";
  const all=["Verbinde mit Strava…","Lade Aktivitäten…","Verarbeite Läufe…","Verbinde mit Garmin…","Lade Wellness & HRV…","Erkenne Wettkämpfe…","Aktualisiere Bestwerte…","Berechne Form…"];
  const gar=["Verbinde mit Garmin…","Lade Aktivitäten…","Lade Wellness & HRV…","Lese VO2max…","Erkenne Wettkämpfe…","Dedupliziere…","Berechne Form…","Schließe ab…"];
  const str=["Verbinde mit Strava…","Lade Aktivitäten…","Verarbeite Läufe…","Dedupliziere…","Erkenne Wettkämpfe…","Aktualisiere Bestwerte…","Berechne Form…","Schließe ab…"];
  const steps = source==="all"?all:(source==="garmin"?gar:str);
  let i=0; bootStatus(steps[0]+"  ·  "+days+" Tage"); bootPip(1);
  if(_impTimer) clearInterval(_impTimer);
  _impTimer=setInterval(()=>{
    i++;
    if(i<steps.length){ bootStatus(steps[i]); bootPip(i+1); }
    else { bootStatus("Läuft… (Garmin kann etwas dauern)"); }
  }, 1300);
}
function stopImportProgress(msg){
  if(_impTimer){ clearInterval(_impTimer); _impTimer=null; }
  const bg=document.getElementById("bootBgBtn"); if(bg) bg.style.display="none";
  for(let n=1;n<=8;n++) bootPip(n);
  bootStatus(msg||"Fertig");
  setTimeout(bootDone, 1000);}

// Auto-Regelkreis: einmal pro Woche die kommende Woche selbst planen (serverseitig wochen-gated)
async function autoPlanBoot(){
  try{
    const r=await postJSON("/api/auto-plan","POST",{});
    if(r && r.ran){
      toast(`🪄 Woche automatisch geplant: ${r.generated} Einheit(en)`+(r.realign?` · ${r.realign} Anpassung(en) via ♻`:"")+(r.deload?" · Deload":""));
      if(typeof renderCalendar==="function") renderCalendar();
    }
  }catch(e){}
}
// ── Erst-Start-Onboarding (für neue Nutzer / Test-Freunde) ──
async function checkOnboarding(){
  let s={}, goals=[];
  try{ s=await get("/api/settings"); }catch(e){ return; }
  try{ goals=await get("/api/goals?status=active"); }catch(e){}
  if(s.onboarding_done==="1" || s.onboarding_done===1) return;
  if(goals && goals.length && s.max_hr) return;   // bereits eingerichtet
  showOnboarding(s);
}
function showOnboarding(s){
  showModal(`<h3>Willkommen bei Athlete.AI 👋</h3>
    <p style="font-size:.85rem;color:var(--muted)">Drei kurze Angaben, dann kann's losgehen – alles später in den Einstellungen änderbar.</p>
    <label>Max. Herzfrequenz (bpm)</label><input id="ob_max" type="number" value="${s.max_hr||190}">
    <label>Ruhepuls (bpm)</label><input id="ob_rhr" type="number" value="${s.resting_hr||55}">
    <hr style="border-color:var(--border);margin:12px 0">
    <label>Dein Hauptziel (z.B. „Marathon Berlin")</label><input id="ob_goal" placeholder="Wettkampf oder Ziel">
    <label>Zieldatum</label><input id="ob_date" type="date">
    <label>Art</label><select id="ob_type"><option value="race">Wettkampf</option><option value="fitness">Fitness / Allgemein</option></select>
    <div class="btnrow"><button class="btn btn-primary" onclick="finishOnboarding()">Los geht's</button>
      <button class="btn btn-ghost" onclick="skipOnboarding()">Überspringen</button></div>`);
}
async function finishOnboarding(){
  const max=parseInt(val("ob_max"))||null, rhr=parseInt(val("ob_rhr"))||null;
  await postJSON("/api/settings","POST",{...(max?{max_hr:max}:{}),...(rhr?{resting_hr:rhr}:{}),onboarding_done:"1"});
  const title=(val("ob_goal")||"").trim();
  if(title){ await postJSON("/api/goals","POST",{title,goal_type:val("ob_type"),target_date:val("ob_date")||null,priority:"A"}); }
  closeModal(); toast("Willkommen! Verbinde als Nächstes Garmin/Strava in den Einstellungen.");
  if(typeof reloadAll==="function") reloadAll();
}
async function skipOnboarding(){ try{ await postJSON("/api/settings","POST",{onboarding_done:"1"}); }catch(e){} closeModal(); }

// Update-Hinweis (nur wenn update_check_url gesetzt ist)
async function checkUpdate(){
  try{
    const v=await get("/api/version");
    if(v && v.update_available){
      toast(`🔄 Update verfügbar (${v.remote}) – update.bat ausführen, dann neu starten`);
    }
  }catch(e){}
}
bootInit();
loadLocations();
main();
autoPlanBoot();
checkOnboarding();
checkUpdate();
