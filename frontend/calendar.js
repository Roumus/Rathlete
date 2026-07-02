let calState = { d:new Date() };
const DOW = ["Mo","Di","Mi","Do","Fr","Sa","So"];

// ── Glossar: Fachbegriffe erklären (ⓘ im Kalender/Drawer) ──
const GLOSS = {
  acwr:["ACWR (Acute:Chronic Workload Ratio)","Verhältnis aus akuter (letzte 7 Tage) zu chronischer (letzte 28 Tage) Trainingslast. 0,8–1,3 = ausgewogen, >1,5 = Lastspitze mit erhöhtem Verletzungsrisiko. Steuert, ob harte Einheiten abgeschwächt werden."],
  tsb:["TSB (Form / Training Stress Balance)","CTL − ATL. Positiv = frisch/erholt, negativ = ermüdet. Stark negativ (< −25) → harte Reize werden verschoben. Für Rennen strebt man leicht positiv an."],
  ctl:["CTL (Fitness)","Chronische Trainingslast – dein langfristiges Fitness-Niveau (exponentiell gewichteter 42-Tage-Schnitt der Tageslast). Steigt langsam, sinkt langsam."],
  atl:["ATL (Ermüdung)","Akute Trainingslast – kurzfristige Ermüdung (7-Tage-Schnitt). Steigt und fällt schnell."],
  decoupling:["HF-Decoupling","Wie stark die Herzfrequenz relativ zur Pace in der 2. Hälfte nach oben abweicht. Niedrig (unter 5 %) = gute aerobe Basis; hoch = Ermüdung/fehlende Grundlage. Bei Tempowechsel/Steigungen nur eingeschränkt aussagekräftig."],
  pace_decay:["Pace-Zerfall","Wie stark das Tempo von der 1. zur 2. Hälfte nachlässt. Klein = gleichmäßig gehalten; groß = eingebrochen (bewusst bei Progressionsläufen)."],
  hrr60:["HF-Erholung (hrr60)","Um wie viele Schläge die HF 60 s nach Belastungsende fällt. Höher = bessere Erholungsfähigkeit des Herz-Kreislauf-Systems."],
  phase:["Trainingsphase","Aktueller Block der Periodisierung (Base/Build/Peak/Taper). Bestimmt Fokus und Umfang der Vorschläge."],
  focus:["Fokus/Reiz","Trainingsziel der Einheit (z. B. Schwelle, VO2max, Compromised Running, Grundlage). Wird nach Phase und deinen Schwächen gewichtet."],
  planned:["Warum diese Einheit?","Die Begründung des Planers – abgeleitet aus Phase, Readiness, Form (TSB), ACWR, Hart-Locker-Abstand, Verletzungen und Verfügbarkeit."],
};
function gloss(term){ const g=GLOSS[term]; if(!g) return; showModal(`<h3>${g[0]}</h3><p style="font-size:.9rem;line-height:1.5;color:var(--muted)">${g[1]}</p><div class="btnrow"><button class="btn btn-ghost" onclick="closeModal()">Verstanden</button></div>`); }
function infoDot(term){ return `<button class="infoi" onclick="event.stopPropagation();gloss('${term}')" title="Erklärung">ⓘ</button>`; }

function calMove(n){ calState.d.setMonth(calState.d.getMonth()+n); renderCalendar(); }
function calToday(){ calState.d=new Date(); renderCalendar(); }
async function renderCalendar(){
  const y=calState.d.getFullYear(), m=calState.d.getMonth();
  document.getElementById("calTitle").textContent = calState.d.toLocaleDateString("de-DE",{month:"long",year:"numeric"});
  document.getElementById("calDow").innerHTML = DOW.map(d=>`<div class="cal-dow">${d}</div>`).join("")+`<div class="cal-dow">Last</div>`;
  const first=new Date(y,m,1); let off=(first.getDay()+6)%7; const gs=new Date(y,m,1-off);
  const cells=[]; for(let i=0;i<42;i++){ const dt=new Date(gs); dt.setDate(gs.getDate()+i); cells.push(dt); }
  const s0=iso(cells[0]), s41=iso(cells[41]);
  let evs=[]; try{ evs=await get(`/api/calendar?start=${s0}&end=${s41}`); }catch(e){}
  const showDoneEl=document.getElementById("calShowDone");
  const showDone=showDoneEl?showDoneEl.checked:true;
  if(!showDone) evs=evs.filter(e=>e.status!=="done");
  const byDay={}; evs.forEach(e=>(byDay[e.date]=byDay[e.date]||[]).push(e));
  // Ist (importierte Aktivitäten)
  const showIstEl=document.getElementById("calShowIst");
  const showIst=showIstEl?showIstEl.checked:true;
  const byAct={}; window._calActs={};
  if(showIst){
    let acts=[]; try{ acts=await get(`/api/activities-range?start=${s0}&end=${s41}`); }catch(e){}
    acts.forEach(a=>{ (byAct[a.date]=byAct[a.date]||[]).push(a); window._calActs[a.id]=a; });
  }
  let cons={}; try{ cons=await get("/api/day-constraint"); }catch(e){} window._dayCons=cons||{};
  const conLabel={run_only:"nur Laufen",gym_only:"nur Studio",rest:"frei"};
  const todayIso=iso(new Date());
  // Wochen-Last + ACWR
  let load={}; try{ load=await get("/api/calendar-load?start="+s0); }catch(e){}
  const wk=load.weeks||[]; const maxL=Math.max(1,...wk.map(w=>Math.max(w.ist||0,w.plan||0)));
  const acEl=document.getElementById("calAcwr");
  if(acEl){ const a=load.acwr; if(a==null){ acEl.innerHTML=""; acEl.className="cal-acwr"; }
    else { acEl.innerHTML="ACWR "+a+" "+infoDot('acwr'); acEl.className="cal-acwr "+(a>1.5?"hi":(a>1.3?"warn":(a>=0.8?"ok":""))); } }
  let _html="";
  cells.forEach((dt,idx)=>{
    const ds=iso(dt);
    const items=(byDay[ds]||[]).map(e=>{
      const cls=e.event_type==="blocked"?"ev-blocked":"ev-"+(e.intensity||"easy");
      const missed=e.event_type==="training" && e.status!=="done" && ds<todayIso;
      const mark=e.status==="done"?'✓ ':(missed?'⚠ ':'');
      const click=e.event_type==="training"?` onclick="event.stopPropagation();openWorkout(${e.id})" style="cursor:pointer"`:"";
      return `<div class="cal-ev ${cls}${e.status==="done"?" ev-done":""}${missed?" ev-missed":""}"${click}>${e.locked?'<span class="lock">🔒</span>':''}${mark}${e.title}</div>`;
    }).join("");
    const ist=(byAct[ds]||[]).map(a=>{
      const lbl=(a.sport_type||"")+(a.distance_km?(" "+a.distance_km+"km"):"");
      return `<div class="cal-ev ev-ist${a.matched?" ev-ist-m":""}" title="Importiert${a.matched?" · mit Plan verknüpft":" · nicht im Plan"}" onclick="event.stopPropagation();openActivity(window._calActs['${a.id}'])" style="cursor:pointer">▮ ${lbl||a.name||"Aktivität"}</div>`;
    }).join("");
    const c=cons[ds]; const cChip=(c&&(c.mode||c.location||c.minutes))?`<div class="cal-con">🧭 ${conLabel[c.mode]||(c.mode||"")}${c.location?" · "+c.location:""}${c.minutes?" · "+c.minutes+"m":""}</div>`:"";
    _html+=`<div class="cal-day ${dt.getMonth()!==m?"other":""} ${ds===todayIso?"today":""}" onclick="openDay('${ds}')"><div class="cal-daynum">${dt.getDate()}</div>${cChip}${items}${ist}</div>`;
    if((idx+1)%7===0){
      const w=wk[Math.floor(idx/7)]||{ist:0,plan:0};
      const hI=Math.round(46*Math.min(1,(w.ist||0)/maxL)), hP=Math.round(46*Math.min(1,(w.plan||0)/maxL));
      _html+=`<div class="cal-wk" title="Wochen-Last · Ist ${w.ist||0} · Plan(Schätzung) ${w.plan||0}"><div class="wk-bars"><div class="wk-bar" style="height:${Math.max(3,hI)}px"></div><div class="wk-bar plan" style="height:${Math.max(3,hP)}px"></div></div><div class="wk-num">${w.ist||0}</div><div class="wk-lbl">Last</div></div>`;
    }
  });
  document.getElementById("calGrid").innerHTML=_html;
  renderAutoPlanBanner();
}
async function renderAutoPlanBanner(){
  const el=document.getElementById("autoPlanBanner"); if(!el) return;
  let d={}; try{ d=await get("/api/auto-plan"); }catch(e){ el.innerHTML=""; return; }
  const p=d.pending;
  if(!p || (!p.generated && !p.realign)){ el.innerHTML=""; return; }
  const bits=[];
  if(p.generated) bits.push(`<b>${p.generated}</b> Einheit(en) geplant`);
  if(p.deload) bits.push(`<b>Deload-Woche</b>`);
  if(p.realign) bits.push(`<b>${p.realign}</b> Anpassungsvorschlag/-vorschläge`);
  el.innerHTML=`<div class="autoplan-banner">
    <span class="apb-txt">🪄 Woche automatisch aktualisiert: ${bits.join(" · ")}. ${infoDot('planned')}</span>
    <span class="apb-actions">
      ${p.realign?`<button class="btn btn-ghost" style="font-size:.78rem;padding:5px 10px" onclick="realignDialog()">♻ Anpassungen prüfen</button>`:""}
      ${(p.created_ids&&p.created_ids.length)?`<button class="btn btn-ghost" style="font-size:.78rem;padding:5px 10px" onclick="autoPlanUndo()">↩ Zurücknehmen</button>`:""}
      <button class="btn btn-primary" style="font-size:.78rem;padding:5px 10px" onclick="autoPlanDismiss()">✓ Verstanden</button>
    </span></div>`;
}
async function autoPlanUndo(){ const r=await postJSON("/api/auto-plan/undo","POST",{}); toast(`${r.removed||0} generierte Einheit(en) entfernt`); renderCalendar(); }
async function autoPlanDismiss(){ await postJSON("/api/auto-plan/dismiss","POST",{}); const el=document.getElementById("autoPlanBanner"); if(el) el.innerHTML=""; }
async function openDay(ds){
  const evs=await get(`/api/calendar?start=${ds}&end=${ds}`);
  window._dayEvs=evs;
  const rows=evs.map(e=>`<div class="day-ev-row"><span class="grow">${e.event_type==="blocked"?"🚫":""} <strong>${e.title}</strong>
    ${e.duration_min?`· ${e.duration_min}min`:""} ${e.status==="done"?"✅":""} ${e.actuals_json?'📋':''}
    ${(e.goal_codes||"").split(",").filter(Boolean).map(c=>`<span class="gtag">${c}</span>`).join("")}
    <br><span style="color:var(--muted);font-size:.76rem">${e.description||""} ${e.location?("@ "+e.location):""}</span>${stepsHtml(e.steps_json)}</span>
    ${e.steps_json?`<button class="btn btn-ghost" onclick="logActuals(${e.id})" title="Soll-Ist erfassen">📋</button>`:""}
    ${e.steps_json?`<a class="btn btn-ghost" href="/api/workout/${e.id}/fit" title="Als Garmin-Workout (.fit) herunterladen">⌚</a>`:""}
    ${e.steps_json?`<button class="btn btn-ghost" onclick="garminUpload(${e.id})" title="Direkt an Garmin Connect senden">⬆️</button>`:""}
    <button class="btn btn-ghost" onclick="editWorkout(${e.id},'${ds}')">✏️</button>
    <button class="btn btn-danger" onclick="delWorkout(${e.id},'${ds}')">🗑</button></div>`).join("") || "<p style='color:var(--muted)'>Nichts geplant.</p>";
  showModal(`<h3>${new Date(ds).toLocaleDateString("de-DE",{weekday:"long",day:"2-digit",month:"long"})}</h3>${rows}
    <div class="btnrow">
      <button class="btn btn-primary" onclick="suggestDay('${ds}')">💡 Tagesvorschlag</button>
      <button class="btn btn-ghost" onclick="editWorkout(null,'${ds}')">+ Einheit</button>
      <button class="btn btn-ghost" onclick="constraintDialog('${ds}')">🧭 Verfügbarkeit</button>
      <button class="btn btn-warn" onclick="blockDay('${ds}')">🚫 Blockieren</button>
    </div><div id="sugArea"></div>`);
}
function constraintDialog(ds){
  const cur=(window._dayCons&&window._dayCons[ds])||{};
  const opt=(v,t)=>`<option value="${v}" ${cur.mode===v?"selected":""}>${t}</option>`;
  showModal(`<h3>Verfügbarkeit – ${ds}</h3>
    <label>Modus</label><select id="dc_mode">${opt("","egal")}${opt("run_only","nur Laufen")}${opt("gym_only","nur Studio")}${opt("rest","frei / Ruhe")}</select>
    <label>Ort (optional)</label><input id="dc_loc" value="${(cur.location||'').replace(/"/g,'&quot;')}" placeholder="z.B. Hotel, Zuhause">
    <label>Zeitbudget (min, optional)</label><input id="dc_min" type="number" value="${cur.minutes||''}">
    <div class="btnrow"><button class="btn btn-primary" onclick="saveConstraint('${ds}')">Speichern</button>
      <button class="btn btn-ghost" onclick="clearConstraint('${ds}')">Entfernen</button>
      <button class="btn btn-ghost" onclick="closeModal()">Abbrechen</button></div>`);
}
async function saveConstraint(ds){
  await postJSON("/api/day-constraint","POST",{date:ds, mode:val("dc_mode")||null, location:val("dc_loc")||null, minutes:parseInt(val("dc_min"))||null});
  closeModal(); renderCalendar(); toast("Verfügbarkeit gespeichert");
}
async function clearConstraint(ds){ await postJSON("/api/day-constraint","POST",{date:ds,clear:true}); closeModal(); renderCalendar(); toast("Verfügbarkeit entfernt"); }

// ── Plan ab heute neu ausrichten ──
let _realignProps=[];
async function realignDialog(){
  showModal(`<h3>Plan ausrichten</h3><div id="ra_body">⏳ Prüfe kommende Einheiten…</div>`);
  const r=await postJSON("/api/realign","POST",{date:iso(new Date())});
  _realignProps=r.proposals||[];
  const acl=r.acwr?`<p style="font-size:.76rem;color:var(--muted2)">ACWR ${r.acwr}</p>`:"";
  if(!_realignProps.length){
    document.getElementById("ra_body").innerHTML=`${acl}<p style="color:var(--muted)">${r.note||"Keine Anpassung nötig."}</p><div class="btnrow"><button class="btn btn-ghost" onclick="closeModal()">OK</button></div>`;
    return;
  }
  const rows=_realignProps.map(p=>`<div class="day-ev-row"><span class="grow"><strong>${fmtMD(p.from)}</strong> · ${p.title}<br><span style="color:var(--muted);font-size:.78rem">${p.reason}</span></span><span class="gtag">${p.action==="downgrade"?"→ locker":(p.action==="move"?"→ verschieben":p.action)}</span></div>`).join("");
  document.getElementById("ra_body").innerHTML=`${acl}${rows}<div class="btnrow"><button class="btn btn-primary" onclick="realignApply()">Anpassungen übernehmen</button><button class="btn btn-ghost" onclick="closeModal()">Abbrechen</button></div>`;
}
async function realignApply(){ await postJSON("/api/replan/apply","POST",{proposals:_realignProps}); closeModal(); renderCalendar(); toast("Plan angepasst"); }

// ── Woche generieren (balanciert + Gewichtung) ──
let _genProps=[];
async function generateWeekDialog(){
  showModal(`<h3>Woche generieren</h3><div id="gw_body">⏳ Erstelle ausgewogene Woche…</div>`);
  const r=await postJSON("/api/generate-week","POST",{date:iso(new Date()),days:7});
  _genProps=r.proposals||[]; window._genReplaceable=r.replaceable||[];
  const fpct=r.factor!=null?Math.round((r.factor-1)*100):0;
  const vol=r.deload?"⚠ Deload −40%":(fpct>0?`Volumen +${fpct}%`:"Basisvolumen");
  const head=`<div style="font-size:.78rem;color:var(--muted2);margin-bottom:8px">
    Woche ${r.week_idx||"?"} · Zyklus ${r.cycle_pos||"?"}/${r.cycle_len||"?"} · <b>${vol}</b> · Easy ~${r.easy_min??"?"}min / Long ~${r.long_min??"?"}min<br>
    Phase: ${r.phase||"–"} · ACWR ${r.acwr??"–"}${r.aerobic_weak?" · aerobe Basis schwach → mehr Z2":""}<br>
    ${r.race_mode?`<b style="color:${r.race_mode==='taper'?'#ffc454':'#34d27b'}">${r.race_mode==='taper'?'🏁 Taper':'🌱 Erholung nach Wettkampf'}</b>${r.race?` — ${r.race.title} (${r.race.days>=0?'in '+r.race.days+' Tagen':Math.abs(r.race.days)+' Tage her'})`:''}<br>`:''}
    Fokus-Reize: ${(r.focuses||[]).join(", ")||"—"} · max. harte Tage ${r.max_hard}</div>`;
  if(!_genProps.length){ document.getElementById("gw_body").innerHTML=head+`<p style="color:var(--muted)">Keine freien Tage zu füllen (alles belegt/blockiert).</p><div class="btnrow"><button class="btn btn-ghost" onclick="closeModal()">OK</button></div>`; return; }
  const rows=_genProps.map((it,i)=>{ const w=it.suggestion; const dl=new Date(it.date).toLocaleDateString("de-DE",{weekday:"short",day:"2-digit",month:"2-digit"});
    return `<div class="day-ev-row"><label style="display:flex;gap:8px;align-items:flex-start;cursor:pointer">
      <input type="checkbox" class="gw_chk" data-i="${i}" checked style="width:auto;margin-top:3px">
      <span class="grow"><strong>${dl}</strong> · ${w.title} <span class="gtag">${w.intensity}</span><br>
      <span style="color:var(--muted);font-size:.76rem">${w.description||""} <em>(${it.reason})</em></span></span></label></div>`; }).join("");
  const repl=(window._genReplaceable.length)?`<label style="display:flex;gap:6px;align-items:center;font-size:.78rem;margin-top:8px;cursor:pointer"><input type="checkbox" id="gw_replace" checked style="width:auto"> ${window._genReplaceable.length} vorhandene Auto-Einheiten ersetzen</label>`:"";
  document.getElementById("gw_body").innerHTML=head+rows+repl+`<div class="btnrow"><button class="btn btn-primary" onclick="generateWeekApply()">Übernehmen</button><button class="btn btn-ghost" onclick="closeModal()">Abbrechen</button></div>`;
}
async function generateWeekApply(){
  const props=[...document.querySelectorAll(".gw_chk")].filter(c=>c.checked).map(c=>_genProps[parseInt(c.dataset.i)]).filter(Boolean);
  const replEl=document.getElementById("gw_replace"); const replace=replEl?replEl.checked:false;
  const r=await postJSON("/api/generate-week/apply","POST",{proposals:props,replace,replaceable:window._genReplaceable||[]});
  closeModal(); renderCalendar(); toast(`${r.added||0} Einheit(en) generiert`);
}
// ── Soll-Ist je Intervall ──
function logActuals(id){
  const e=(window._dayEvs||[]).find(x=>x.id===id); if(!e) return;
  let steps=[]; try{ steps=JSON.parse(e.steps_json||"[]"); }catch(x){}
  let prev=[]; try{ prev=JSON.parse(e.actuals_json||"[]"); }catch(x){}
  // flache Liste aller Soll-Schritte (mit Rundenangabe)
  const items=[];
  steps.forEach(b=>{ const r=b.rounds||1; (b.items||[]).forEach(it=> items.push((r>1?r+"× ":"")+it)); });
  const pv=i=>prev[i]||{};
  const rows=items.map((it,i)=>`
    <div style="border:1px solid var(--border);border-radius:8px;padding:8px;margin-bottom:6px">
      <div style="font-size:.82rem;margin-bottom:4px"><strong>Soll:</strong> ${it}</div>
      <div style="display:flex;gap:8px;flex-wrap:wrap">
        <select id="ac_r${i}" style="background:var(--bg2);border:1px solid var(--border);color:var(--text);border-radius:7px;padding:5px">
          ${[["ok","✓ wie geplant"],["partial","teilweise"],["miss","nicht geschafft"],["extra","mit Extrapause"]].map(([v,t])=>`<option value="${v}" ${pv(i).result===v?"selected":""}>${t}</option>`).join("")}
        </select>
        <input id="ac_v${i}" value="${(pv(i).actual||'').replace(/"/g,'&quot;')}" placeholder="Ist-Wert (z.B. 4:05/km, 12 Wdh)" style="flex:1;min-width:120px;background:var(--bg2);border:1px solid var(--border);color:var(--text);border-radius:7px;padding:5px">
      </div>
    </div>`).join("") || "<p style='color:var(--muted)'>Diese Einheit hat keine strukturierten Schritte. Über ✏️ Struktur anlegen.</p>";
  showModal(`<h3>Soll-Ist – ${e.title}</h3>
    <p style="font-size:.78rem;color:var(--muted)">Wie lief jeder Schritt? Hilft zu unterscheiden, ob Ziel zu hoch war oder Ermüdung limitiert hat.</p>
    ${rows}
    <div class="btnrow">${items.length?`<button class="btn btn-primary" onclick='saveActuals(${id},${items.length})'>Speichern</button>`:""}
      <button class="btn btn-ghost" onclick="closeModal()">Schließen</button></div>`);
}
async function saveActuals(id,n){
  const arr=[];
  for(let i=0;i<n;i++) arr.push({result:val("ac_r"+i),actual:val("ac_v"+i)});
  await postJSON("/api/workout/"+id,"PATCH",{actuals_json:JSON.stringify(arr),status:"done"});
  closeModal(); renderCalendar(); toast("Soll-Ist gespeichert");
}
async function suggestDay(ds){
  const area=document.getElementById("sugArea");
  area.innerHTML="<div class='sug-box'>⏳ Erstelle Vorschlag…</div>";
  const loc = curLocation?`&location=${encodeURIComponent(curLocation)}`:"";
  const s=await get(`/api/suggest?date=${ds}${loc}`);
  if(s.blocked){ area.innerHTML="<div class='sug-box'>🚫 Tag ist blockiert.</div>"; return; }
  const w=s.suggestion;
  area.innerHTML=`<div class="sug-box"><strong>💡 ${w.title}</strong> · ${w.duration_min}min · ${w.intensity}<br>
    <span style="font-size:.82rem">${w.description}</span><br>
    <span style="color:var(--muted);font-size:.76rem">Phase: ${s.phase||"–"} · Readiness: ${s.readiness} · Ort: ${s.location}</span>
    <ul class="flags">${s.reasons.map(r=>`<li>${r}</li>`).join("")}</ul>
    <div class="btnrow"><button class="btn btn-primary" onclick='acceptSug(${JSON.stringify(w)})'>✓ Übernehmen</button>
      <button class="btn btn-ghost" onclick="editWorkout(null,'${ds}',${JSON.stringify(w).replace(/'/g,"")})">Anpassen</button></div>
    <p style="font-size:.74rem;color:var(--muted);margin-top:8px">Feintuning lieber im Chat? Sag mir, was du ändern willst.</p></div>`;
}
async function acceptSug(w){ await postJSON("/api/workout","POST",w); closeModal(); renderCalendar(); toast("Einheit übernommen"); }

// ── Woche planen (Sammelvorschlag) ──
let _weekSug=[];
async function planWeekDialog(){
  showModal(`<h3>Woche planen</h3><div id="pw_body">⏳ Erstelle Vorschläge…</div>`);
  const loc=curLocation?`&location=${encodeURIComponent(curLocation)}`:"";
  const r=await get(`/api/suggest-week?days=7${loc}`);
  _weekSug=(r.items||[]).filter(it=>it.suggestion);
  const skipped=(r.items||[]).filter(it=>it.skip);
  const rows=(r.items||[]).map((it,idx)=>{
    const dl=new Date(it.date).toLocaleDateString("de-DE",{weekday:"short",day:"2-digit",month:"2-digit"});
    if(it.skip){ return `<div class="day-ev-row"><span class="grow" style="opacity:.6">${dl} — ${it.skip==="blocked"?"🚫 blockiert":"✓ schon geplant"+(it.title?": "+it.title:"")}</span></div>`; }
    const w=it.suggestion; const si=_weekSug.indexOf(it);
    return `<div class="day-ev-row"><label style="display:flex;gap:8px;align-items:flex-start;cursor:pointer">
      <input type="checkbox" class="pw_chk" data-i="${si}" checked style="width:auto;margin-top:3px">
      <span class="grow"><strong>${dl}</strong> · ${w.title} <span class="gtag">${w.intensity}</span> ${it.readiness?`<span class="gtag">R:${it.readiness}</span>`:""}<br>
      <span style="color:var(--muted);font-size:.76rem">${w.description||""}</span></span></label></div>`;
  }).join("");
  document.getElementById("pw_body").innerHTML=`
    <p style="font-size:.78rem;color:var(--muted)">Freeze-Fenster: nächste ${r.freeze_next_hours}h werden nicht angetastet. Nur freie Tage werden vorgeschlagen.</p>
    ${rows||"<p style='color:var(--muted)'>Nichts vorzuschlagen.</p>"}
    <div class="btnrow"><button class="btn btn-primary" onclick="planWeekApply()">✓ Ausgewählte übernehmen</button>
      <button class="btn btn-ghost" onclick="closeModal()">Abbrechen</button></div>`;
}
async function matchNow(){
  toast("Gleiche Plan mit Aktivitäten ab…");
  const r=await postJSON("/api/match","POST",{days:21});
  renderCalendar();
  toast(r.matched?`${r.matched} Einheit(en) als erledigt verknüpft`:"Keine neuen Treffer");
}
async function planWeekApply(){
  const chks=[...document.querySelectorAll(".pw_chk")].filter(c=>c.checked);
  let n=0;
  for(const c of chks){ const it=_weekSug[parseInt(c.dataset.i)]; if(it&&it.suggestion){ await postJSON("/api/workout","POST",it.suggestion); n++; } }
  closeModal(); renderCalendar(); toast(`${n} Einheit(en) übernommen`);
}
function editWorkout(id,ds,preset){
  preset=preset||{}; const v=(k,d="")=>preset[k]!=null?preset[k]:d;
  showModal(`<h3>${id?"Einheit bearbeiten":"Neue Einheit"} – ${ds}</h3>
    <label>Titel</label><input id="f_title" value="${v('title')}">
    <label>Sportart</label><select id="f_sport">${["Run","Strength","Hyrox","Ride","Mobility","Rest","Blocked"].map(s=>`<option ${v('sport_type')===s?"selected":""}>${s}</option>`).join("")}</select>
    <label>Intensität</label><select id="f_int">${["easy","moderate","hard","race","rest"].map(s=>`<option ${v('intensity')===s?"selected":""}>${s}</option>`).join("")}</select>
    <label>Dauer (min)</label><input id="f_dur" type="number" value="${v('duration_min',"")}">
    <label>Ziel-Codes (Komma)</label><input id="f_goals" value="${v('goal_codes')}">
    <label>Ort</label><input id="f_loc" value="${v('location')}" placeholder="z.B. Hauptstudio">
    <label>Beschreibung</label><textarea id="f_desc" rows="2">${v('description')}</textarea>
    <label>Struktur – Runden & Intervalle (optional)</label>
    <div id="stepsWrap"></div>
    <button class="btn btn-ghost" style="margin-top:6px" onclick="addStepBlock()">+ Block</button>
    <span style="font-size:.72rem;color:var(--muted2);display:block;margin-top:4px">Beispiel-Block: Runden = 4, Schritte = „800m @ 5:15/km", „15 Wall Balls", „20 Lunges".</span>
    <label style="margin-top:10px"><input type="checkbox" id="f_lock" style="width:auto" ${v('locked')?"checked":""}> 🔒 Fix (nicht automatisch verschieben)</label>
    <div class="btnrow"><button class="btn btn-primary" onclick="saveWorkout(${id},'${ds}')">Speichern</button>
      <button class="btn btn-ghost" onclick="closeModal()">Abbrechen</button></div>`);
  let init=[]; try{ init=JSON.parse(preset.steps_json||"[]"); }catch(e){}
  _steps = Array.isArray(init)?init:[]; renderSteps();
}
function stepsHtml(sj){
  if(!sj) return "";
  let s=[]; try{ s=JSON.parse(sj); }catch(e){ return ""; }
  if(!s.length) return "";
  return "<br>"+s.map(b=>`<span style="font-size:.75rem;color:var(--green-bright)">${b.rounds>1?b.rounds+'× ':''}(${(b.items||[]).join(' · ')})${b.rest?' / '+b.rest:''}</span>`).join("<br>");
}
let _steps=[];
// Voll-Bearbeiten nutzt jetzt denselben Segment-Editor wie der Drawer.
function renderSteps(){ segEdMount("wk","stepsWrap",_steps); }
function addStepBlock(){ segEdAdd("wk"); }
async function saveWorkout(id,ds){
  // _steps wird vom gemeinsamen Editor live mutiert – kein Textarea-Sync mehr nötig.
  const clean=_steps.map(b=>({rounds:b.rounds||1,rest:b.rest||"",items:(b.items||[]).map(x=>(x||"").trim()).filter(Boolean),...((b.note||"").trim()?{note:b.note.trim()}:{})})).filter(b=>(b.items||[]).length);
  const body={ date:ds, title:val("f_title"), sport_type:val("f_sport"), intensity:val("f_int"),
    duration_min:parseInt(val("f_dur"))||null, goal_codes:val("f_goals"), location:val("f_loc"),
    description:val("f_desc"), locked:document.getElementById("f_lock").checked?1:0,
    steps_json: clean.length?JSON.stringify(clean):null };
  if(id) await postJSON(`/api/workout/${id}`,"PATCH",body); else await postJSON("/api/workout","POST",body);
  closeModal(); renderCalendar(); toast("Gespeichert");
}
async function delWorkout(id,ds){ await postJSON(`/api/workout/${id}`,"DELETE"); openDay(ds); renderCalendar(); }
async function garminUpload(id){
  toast("Sende an Garmin Connect…");
  const r=await postJSON(`/api/workout/${id}/garmin-upload`,"POST",{});
  if(r.login_required){ toast("Garmin-Login nötig"); garminLoginDialog(); return; }
  if(r.ok){ toast("✓ An Garmin gesendet – auf der Uhr synchronisieren"); return; }
  toast("⚠ "+(r.error||"Upload fehlgeschlagen"));
}

// ── Detail-Drawer (Sidebar) ──
let _dwId=null, _dwSteps=[], _dwW=null;
function closeDrawer(){ try{ if(window._dwMap){ window._dwMap.remove(); window._dwMap=null; } }catch(_){} document.getElementById("drawer").classList.remove("open"); document.getElementById("drawerScrim").classList.remove("open"); }
function _esc(s){ return (s==null?"":(""+s)).replace(/</g,"&lt;").replace(/>/g,"&gt;"); }
async function openWorkout(id){
  _dwId=id;
  const d=await get(`/api/workout/${id}/detail`);
  if(d.error){ toast(d.error); return; }
  const w=d.workout, info=d.info||{}; _dwW=w;
  const dateLbl=new Date(w.date).toLocaleDateString("de-DE",{weekday:"long",day:"2-digit",month:"long"});
  let h=`<div class="dw-pad">
    <div class="dw-head"><div><div class="dw-title">${_esc(w.title)||"Einheit"}</div>
      <div style="font-size:.8rem;color:var(--muted)">${dateLbl}</div></div>
      <button class="dw-close" title="Breit/Schmal" onclick="dwToggleWide()" style="margin-left:auto">⤢</button>
      <button class="dw-close" onclick="closeDrawer()" style="margin-left:6px">✕</button></div>
    <div class="dw-meta">
      ${w.sport_type?`<span class="chip">${_esc(w.sport_type)}</span>`:""}
      ${w.intensity?`<span class="chip">${_esc(w.intensity)}</span>`:""}
      ${w.duration_min?`<span class="chip">${w.duration_min} min</span>`:""}
      ${w.location?`<span class="chip">📍 ${_esc(w.location)}</span>`:""}
      ${w.status==="done"?`<span class="chip" style="color:var(--green-bright)">✓ erledigt</span>`:""}
      ${(w.goal_codes||"").split(",").filter(Boolean).map(c=>`<span class="gtag">${_esc(c)}</span>`).join("")}
    </div>
    <div class="dw-sec"><h4>Ziel &amp; Nutzen</h4><div class="dw-card">
      <strong>${_esc(info.purpose)}</strong><br>${_esc(info.benefit)}
      ${info.watch?`<div style="margin-top:8px;color:var(--muted)">⚠ ${_esc(info.watch)}</div>`:""}</div></div>
    ${w.plan_reason?`<div class="dw-sec"><h4>Warum diese Einheit? ${infoDot('planned')}</h4><div class="dw-card dw-why">${_esc(w.plan_reason)}</div></div>`:""}`;
  // Ablauf: Lese-Blöcke (Standard) + Editor auf Knopfdruck; Beschreibung nur ohne Struktur
  _dwSteps=(info.segments||[]).map(s=>({rounds:s.rounds,rest:s.rest,note:s.note||"",items:(s.items||[]).map(i=>i.text)}));
  const _editor=`<div id="dwSegEdit" style="display:none;margin-top:8px">
     ${info.from_description?`<div style="font-size:.74rem;color:var(--muted2);margin-bottom:8px">ℹ Aus der Beschreibung erkannt – „Speichern" strukturiert dauerhaft (für Soll-Ist &amp; Export).</div>`:""}
     <div id="dwSegs"></div>
     <div class="btnrow"><button class="btn btn-ghost" onclick="dwAddSeg()">+ Block</button>
       <button class="btn btn-primary" onclick="dwSaveSegs()">Speichern</button>
       <button class="btn btn-ghost" onclick="dwToggleSegEdit()">Abbrechen</button></div></div>`;
  if((info.segments||[]).length){
    h+=`<div class="dw-sec"><h4>Ablauf <button class="dw-mini" title="Bearbeiten" onclick="dwToggleSegEdit()">✏️</button></h4>
      <div id="dwSegView">${dwSegViewHtml(info.segments)}</div>${_editor}</div>`;
  } else {
    if(w.description) h+=`<div class="dw-sec"><h4>Beschreibung</h4><div class="dw-card">${_esc(w.description)}</div></div>`;
    h+=`<div class="dw-sec"><button class="btn btn-ghost" onclick="dwToggleSegEdit()">✏️ Struktur anlegen</button>${_editor}</div>`;
  }
  // Ist-Werte (Soll-Ist) falls vorhanden
  if(d.actuals && d.actuals.length){
    const flat=[]; (info.segments||[]).forEach(b=>{const r=b.rounds||1;(b.items||[]).forEach(it=>flat.push((r>1?r+"× ":"")+it.text));});
    h+=`<div class="dw-sec"><h4>Soll-Ist</h4>`+d.actuals.map((a,i)=>`<div class="dw-actual"><span style="color:var(--muted)">${_esc(flat[i]||("#"+(i+1)))}</span><span>${_esc(a.actual||a.result||"–")}</span></div>`).join("")+`</div>`;
  }
  // Absolviert (Ist vs. Soll) – verknüpfte Aktivität
  if(d.activity){
    const a=d.activity;
    window._dwActivity={id:a.id,name:a.name,sport_type:w.sport_type,distance_km:a.distance_km,avg_hr:a.avg_hr,
      elevation_m:a.elevation_m,avg_temp_c:a.avg_temp_c,pace:a.avg_pace,duration:(a.duration_min?a.duration_min+" min":null),date:w.date};
    const row=(label,ist,plan)=>`<div class="dw-actual"><span style="color:var(--muted)">${label}</span><span>${ist??"–"}${plan?` <span style="color:var(--muted2)">(Plan ${plan})</span>`:""}</span></div>`;
    h+=`<div class="dw-sec"><h4>Absolviert (Ist)</h4><div class="dw-card" style="padding:6px 12px">
      ${row("Dauer", a.duration_min?a.duration_min+" min":null, w.duration_min?w.duration_min+" min":"")}
      ${a.distance_km!=null?row("Distanz", a.distance_km+" km", ""):""}
      ${a.avg_pace?row("Ø Pace", a.avg_pace+"/km", ""):""}
      ${a.avg_hr?row("Ø HF", a.avg_hr+" bpm", ""):""}
      ${a.elevation_m!=null?row("Höhenmeter", a.elevation_m+" m", ""):""}
      ${a.avg_temp_c!=null?row("Temperatur", a.avg_temp_c+"°C", ""):""}
      ${a.decoupling_pct!=null?row("HF-Decoupling "+infoDot('decoupling'), a.decoupling_pct+"%", ""):""}
      ${a.pace_decay_pct!=null?row("Pace-Zerfall "+infoDot('pace_decay'), a.pace_decay_pct+"%", ""):""}
    </div>
    <div class="btnrow"><button class="btn btn-ghost" onclick="openActivity(window._dwActivity)">⌕ Tiefen-Diagnose</button></div></div>`;
  }
  // Export
  h+=`<div class="dw-sec"><h4>Export</h4><div class="btnrow">
    ${d.has_steps?`<button class="btn btn-primary" onclick="garminUpload(${id})">⬆️ An Garmin</button>`:""}
    ${d.has_steps?`<a class="btn btn-ghost" href="/api/workout/${id}/fit">⌚ .fit</a>`:""}
    <button class="btn btn-ghost" onclick="copyStravaNote(${id})">📋 Strava-Notiz</button>
  </div><div id="dwNote"></div></div>`;
  // Aktionen
  h+=`<div class="dw-sec"><div class="btnrow">
    <button class="btn btn-ghost" onclick="dwEdit()">✏️ Voll bearbeiten</button>
    ${w.status!=="done"?`<button class="btn btn-ghost" onclick="markWorkoutDone(${id})">✓ Erledigt</button>`:""}
    <button class="btn btn-ghost" onclick="logActualsDrawer(${id})">📋 Soll-Ist erfassen</button>
    <button class="btn btn-danger" onclick="delWorkoutDrawer(${id},'${w.date}')">🗑 Löschen</button></div></div></div>`;
  document.getElementById("drawerBody").innerHTML=h;
  dwRenderSegs();
  document.getElementById("drawer").classList.add("open");
  document.getElementById("drawerScrim").classList.add("open");
}
function parseSeg(t){
  t=(t||"").toLowerCase().replace(",","."); let dur=null,tgt=null,m;
  m=t.match(/(\d+(?:\.\d+)?)\s*(km|m)\b/);
  if(m){ const v=parseFloat(m[1]), meters=m[2]==="km"?v*1000:v; if(meters>=50) dur=meters>=1000?(+(meters/1000).toFixed(2))+" km":Math.round(meters)+" m"; }
  if(!dur){ m=t.match(/(\d+)\s*min(?:\s*(\d+)\s*s?)?/); if(m) dur=m[2]?m[1]+":"+String(m[2]).padStart(2,"0")+" min":m[1]+" min";
    else { m=t.match(/(\d+)\s*s(?:ec)?\b/); if(m) dur=m[1]+" s";
      else { const at=t.indexOf("@"); m=t.match(/\b(\d+):(\d{2})\b/); if(m && (at<0 || m.index<at)) dur=m[1]+":"+m[2]+" min"; } } }
  m=t.match(/@\s*(\d+:\d{2})\s*(?:-\s*(\d+:\d{2}))?/);
  if(m) tgt=m[2]?m[1]+"–"+m[2]+"/km":m[1]+"/km";
  else { m=t.match(/z(?:one)?\s*([1-5])/); if(m) tgt="Z"+m[1]; else { m=t.match(/(\d{2,3})\s*-\s*(\d{2,3})\s*bpm/); if(m) tgt=m[1]+"–"+m[2]+" bpm"; } }
  return {dur,tgt};
}
function _segType(text){
  const t=(text||"").toLowerCase();
  if(/einlauf|aufwärm|aufwaerm|warm.?up|einroll|mobil|aktivier/.test(t)) return {l:"Aufwärmen",c:"wu"};
  if(/auslauf|auslock|cool.?down|ausroll/.test(t)) return {l:"Auslaufen",c:"cd"};
  if(/steigerung|stride|sprint/.test(t)) return {l:"Steigerung",c:"surge"};
  if(/wall ?ball|sled|carry|burpee|lunge|\brow\b|\bski\b|kniebeuge|kreuzheben|farmer|sandbag|kettlebell/.test(t)) return {l:"Station",c:"sta"};
  if(/trab|\bgeh\b|erholung|\bpause\b|recovery/.test(t)) return {l:"Erholung",c:"rec"};
  return {l:"Lauf",c:"work"};
}
function _segStepHtml(it,force){
  const ty=force||_segType(it.text);
  const d=it.duration?`<span class="segv-chip d">${_esc(it.duration)}</span>`:"";
  const t=it.target?`<span class="segv-chip t">${_esc(it.target)}</span>`:"";
  return `<div class="segv-step"><span class="segv-tag tag-${ty.c}">${ty.l}</span><span class="segv-name">${_esc(it.text)}</span>${d}${t}</div>`;
}
function dwSegViewHtml(segs){
  if(!segs||!segs.length) return `<div style="color:var(--muted);font-size:.84rem">Keine Struktur hinterlegt.</div>`;
  return segs.map(b=>{
    const items=b.items||[];
    const steps=items.map(it=>_segStepHtml(it)).join("");
    const rec=b.rest?_segStepHtml({text:b.rest,duration:null,target:null},{l:"Erholung",c:"rec"}):"";
    const note=b.note?`<details class="segv-info"><summary>ℹ Info</summary><div class="segv-info-txt">${_esc(b.note)}</div></details>`:"";
    if((b.rounds||1)>1){
      const sub=items.length>1?` · ${items.length} Schritte/Runde`:"";
      return `<div class="segv-round"><div class="segv-round-head"><span class="segv-round-badge">${b.rounds}×</span><span>Wiederholung${sub}</span></div>${steps}${rec}${note}</div>`;
    }
    return `<div class="segv-block">${steps}${rec}${note}</div>`;
  }).join("");
}
function dwToggleSegEdit(){
  const v=document.getElementById("dwSegView"), e=document.getElementById("dwSegEdit"); if(!e) return;
  const show=!e.style.display || e.style.display==="none";
  e.style.display=show?"block":"none"; if(v) v.style.display=show?"none":"block";
  if(show) dwRenderSegs();
}
function dwToggleWide(){ const dr=document.getElementById("drawer"); if(!dr) return; dr.classList.toggle("wide"); setTimeout(()=>{try{ if(window._dwMap) window._dwMap.invalidateSize(); }catch(_){}}, 260); }
// ── Gemeinsamer Segment-Editor (Drawer + Voll-Bearbeiten teilen dieselbe Komponente) ──
window._segEd = window._segEd || {};
function _segBlockHtml(key,b,i){
  const dchip='font-family:var(--font-mono);color:var(--green-bright);font-size:.76rem;background:rgba(52,210,123,.12);border-radius:6px;padding:2px 8px';
  const tchip='font-family:var(--font-mono);color:#7aa2ff;font-size:.76rem;background:rgba(122,162,255,.12);border-radius:6px;padding:2px 8px';
  const S=`window._segEd['${key}'].steps`;
  const items=(b.items||[]).map((it,j)=>{ const p=parseSeg(it);
    return `<div style="display:flex;flex-direction:column;gap:3px;margin-bottom:6px">
      <div style="display:flex;gap:6px;align-items:center">
        <input class="dw-input" style="flex:1" value="${(it||'').replace(/"/g,'&quot;')}" placeholder="z.B. 800m @ 4:15/km" onchange="${S}[${i}].items[${j}]=this.value;segEdRender('${key}')">
        <button class="dw-close" style="width:26px;height:26px;font-size:.75rem" onclick="${S}[${i}].items.splice(${j},1);segEdRender('${key}')">✕</button>
      </div>
      ${(p.dur||p.tgt)?`<div style="display:flex;gap:6px;padding-left:2px">${p.dur?`<span style="${dchip}">${p.dur}</span>`:""}${p.tgt?`<span style="${tchip}">${p.tgt}</span>`:""}</div>`:""}
    </div>`;
  }).join("");
  return `<div class="seg">
    <div class="seg-head">
      <span class="seg-rounds">${(b.rounds||1)}×</span>
      <label style="font-size:.7rem;color:var(--muted);display:flex;align-items:center;gap:5px">Runden
        <input type="number" min="1" value="${b.rounds||1}" onchange="${S}[${i}].rounds=parseInt(this.value)||1;segEdRender('${key}')" style="width:50px;background:var(--bg2);border:1px solid var(--border);color:var(--text);border-radius:7px;padding:3px 6px"></label>
      <input class="dw-input" style="flex:1" placeholder="Pause (z.B. 2min Trab)" value="${(b.rest||'').replace(/"/g,'&quot;')}" onchange="${S}[${i}].rest=this.value">
      <button class="dw-close" style="width:28px;height:28px" onclick="${S}.splice(${i},1);segEdRender('${key}')">✕</button>
    </div>
    ${items||'<div style="font-size:.74rem;color:var(--muted2);margin-bottom:6px">Noch keine Schritte.</div>'}
    <input class="dw-input" style="width:100%;margin:2px 0 6px" placeholder="ℹ Info/Hinweis zu diesem Block (optional)" value="${(b.note||'').replace(/"/g,'&quot;')}" onchange="${S}[${i}].note=this.value">
    <button class="btn btn-ghost" style="font-size:.74rem;padding:4px 12px" onclick="${S}[${i}].items.push('');segEdRender('${key}')">+ Schritt</button>
  </div>`;
}
function segEdRender(key){
  const reg=window._segEd[key]; if(!reg) return;
  const el=document.getElementById(reg.containerId); if(!el) return;
  el.innerHTML=(reg.steps||[]).map((b,i)=>_segBlockHtml(key,b,i)).join("")
    || "<p style='color:var(--muted);font-size:.82rem'>Keine Segmente – mit + Block anlegen.</p>";
}
function segEdMount(key,containerId,steps){ window._segEd[key]={containerId,steps}; segEdRender(key); }
function segEdAdd(key){ const reg=window._segEd[key]; if(!reg) return; reg.steps.push({rounds:1,items:[],rest:"",note:""}); segEdRender(key); }
// Drawer-Wrapper (gleiche Komponente)
function dwRenderSegs(){ segEdMount("dw","dwSegs",_dwSteps); }
function dwAddSeg(){ segEdAdd("dw"); }
async function dwSaveSegs(){
  const clean=_dwSteps.map(b=>{const o={rounds:b.rounds||1,rest:b.rest||"",items:(b.items||[]).map(x=>(x||"").trim()).filter(Boolean)};if((b.note||"").trim())o.note=b.note.trim();return o;}).filter(b=>b.items.length);
  await postJSON(`/api/workout/${_dwId}`,"PATCH",{steps_json: clean.length?JSON.stringify(clean):null});
  toast("Segmente gespeichert"); renderCalendar(); openWorkout(_dwId);
}
async function copyStravaNote(id){
  const r=await get(`/api/workout/${id}/strava-note`); const txt=r.note||"";
  try{ await navigator.clipboard.writeText(txt); toast("Strava-Notiz kopiert"); }catch(e){ toast("Notiz unten – manuell kopieren"); }
  const n=document.getElementById("dwNote"); if(n) n.innerHTML=`<textarea class="dw-input" rows="6" readonly style="margin-top:8px">${_esc(txt)}</textarea>`;
}
function dwEdit(){ const w=_dwW; closeDrawer(); editWorkout(_dwId, w.date, w); }
async function markWorkoutDone(id){ await postJSON(`/api/workout/${id}`,"PATCH",{status:"done"}); toast("Als erledigt markiert"); renderCalendar(); openWorkout(id); }
async function delWorkoutDrawer(id,ds){ await postJSON(`/api/workout/${id}`,"DELETE"); closeDrawer(); renderCalendar(); toast("Gelöscht"); }
function logActualsDrawer(id){ window._dayEvs=window._dayEvs||[]; if(!window._dayEvs.find(x=>x.id===id)&&_dwW) window._dayEvs.push(_dwW); closeDrawer(); logActuals(id); }
async function blockDay(ds){
  const title=prompt("Grund der Blockade (z.B. Arbeit, Dienstreise):","Arbeit"); if(title===null) return;
  await postJSON("/api/block-day","POST",{date:ds,title});
  const rp=await postJSON("/api/replan","POST",{date:ds});
  if(rp.proposals && rp.proposals.length){
    const list=rp.proposals.map(p=>`<li>${p.title}: ${p.action==="move"?("→ verschieben auf "+new Date(p.to).toLocaleDateString("de-DE")):"streichen"}<br><span style="color:var(--muted);font-size:.76rem">${p.reason}</span></li>`).join("");
    showModal(`<h3>Tag blockiert – Re-Planung</h3><ul class="flags">${list}</ul>
      <div class="btnrow"><button class="btn btn-primary" onclick='applyReplan(${JSON.stringify(rp.proposals)})'>✓ Übernehmen</button>
        <button class="btn btn-ghost" onclick="closeModal();renderCalendar()">Nur blockieren</button></div>`);
  } else { closeModal(); renderCalendar(); }
}
async function applyReplan(proposals){ await postJSON("/api/replan/apply","POST",{proposals}); closeModal(); renderCalendar(); toast("Plan angepasst"); }

// ── Equipment ──
async function loadEquipment(){
  const locs=await get("/api/locations");
  document.getElementById("locList").innerHTML = locs.map(l=>`
    <div class="loc-card"><div style="display:flex;align-items:center;gap:8px">
      <strong>${l.name}</strong> <span style="color:var(--muted);font-size:.76rem">${l.kind}${l.is_default?" · Standard":""}</span>
      <button class="btn btn-danger" style="margin-left:auto" onclick="delLocation(${l.id})">Löschen</button></div>
      ${l.notes?`<div style="color:var(--muted);font-size:.76rem;margin-top:4px">${l.notes}</div>`:""}
      <div style="margin-top:10px">${l.equipment.map((e,i)=>`<span class="chip">${e.name}<button onclick="rmEquip(${l.id},${i})">×</button></span>`).join("")}</div>
      <div style="margin-top:10px;display:flex;gap:6px">
        <input id="eq_${l.id}" placeholder="Equipment hinzufügen…" style="flex:1;background:var(--bg2);border:1px solid var(--border);color:var(--text);border-radius:10px;padding:8px">
        <button class="btn btn-ghost" onclick="addEquip(${l.id})">+</button></div></div>`).join("");
  window._locs=locs;
}
async function addEquip(lid){ const inp=document.getElementById("eq_"+lid); const name=inp.value.trim(); if(!name) return;
  const loc=window._locs.find(l=>l.id===lid); const items=loc.equipment.map(e=>({name:e.name,category:e.category})); items.push({name,category:"other"});
  await postJSON(`/api/locations/${lid}`,"PATCH",{equipment:items}); loadEquipment(); loadLocations(); }
async function rmEquip(lid,idx){ const loc=window._locs.find(l=>l.id===lid);
  const items=loc.equipment.filter((_,i)=>i!==idx).map(e=>({name:e.name,category:e.category}));
  await postJSON(`/api/locations/${lid}`,"PATCH",{equipment:items}); loadEquipment(); }
async function addLocation(){ const name=prompt("Name des Orts:"); if(!name) return;
  const kind=prompt("Typ (home/gym/outdoor/other):","gym")||"gym";
  await postJSON("/api/locations","POST",{name,kind}); loadEquipment(); loadLocations(); }
async function delLocation(lid){ if(confirm("Ort wirklich löschen?")){ await postJSON(`/api/locations/${lid}`,"DELETE"); loadEquipment(); loadLocations(); } }

// ── Modal & helpers ──
function showModal(html){ document.getElementById("modalContent").innerHTML=html; document.getElementById("modalBg").classList.add("open"); }
function closeModal(){ document.getElementById("modalBg").classList.remove("open"); }
function val(id){ return document.getElementById(id).value; }

// ── Knowledge ──
