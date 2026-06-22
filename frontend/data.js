const ENV_LABELS={STRAVA_CLIENT_ID:"Strava Client ID",STRAVA_CLIENT_SECRET:"Strava Client Secret",STRAVA_REFRESH_TOKEN:"Strava Refresh Token",GARMIN_EMAIL:"Garmin E-Mail",TELEGRAM_BOT_TOKEN:"Telegram Bot-Token",TELEGRAM_ALLOWED_CHAT:"Telegram Chat-ID"};
async function loadEnv(){
  const d=await get("/api/env"); const pe=document.getElementById("envPath"); if(pe) pe.textContent=d.path||"";
  const g=document.getElementById("envGrid"); if(!g) return;
  g.innerHTML=Object.entries(d.keys||{}).map(([k,info])=>{
    const ph = info.secret ? (info.set?"•••••• (gesetzt – leer lassen = unverändert)":"") : "";
    return `<div class="set-field"><label>${ENV_LABELS[k]||k}${info.secret?' 🔒':''}</label>
      <input id="env_${k}" type="${info.secret?'password':'text'}" value="${(info.value||'').replace(/"/g,'&quot;')}" placeholder="${ph}"></div>`;
  }).join("");
}
async function saveEnv(){
  const body={}; Object.keys(ENV_LABELS).forEach(k=>{ const el=document.getElementById("env_"+k); if(el) body[k]=el.value; });
  await postJSON("/api/env","POST",body);
  document.getElementById("envMsg").textContent="✓ gespeichert (wirkt nach Server-Neustart)"; toast("Zugangsdaten gespeichert"); loadEnv();
}
function importEnvDialog(){
  showModal(`<h3>Bestehende .env einfügen</h3>
    <p style="font-size:.82rem;color:var(--muted)">Inhalt deiner alten <code>.env</code> hier einfügen (KEY=WERT pro Zeile).</p>
    <textarea id="envText" rows="8" style="width:100%;font-family:var(--font-mono);font-size:.8rem"></textarea>
    <div class="btnrow"><button class="btn btn-primary" onclick="saveEnvImport()">Übernehmen</button>
      <button class="btn btn-ghost" onclick="closeModal()">Abbrechen</button></div>`);
}
async function saveEnvImport(){
  const r=await postJSON("/api/env/import","POST",{text:val("envText")});
  closeModal(); toast((r.imported||0)+" Werte übernommen"); loadEnv();
}

// ── Datenbank-Speicherort / Import-Export ──
async function loadDbInfo(){
  const d=await get("/api/db/info"); const el=document.getElementById("dbInfo"); if(!el) return;
  el.innerHTML=`Speicherort: <span style="font-family:var(--font-mono);font-size:.74rem">${d.data_dir}</span><br>Datei: training.db · ${d.exists?d.size_kb+" KB":"noch leer"}`;
}
async function importDb(input){
  const f=input.files[0]; if(!f) return;
  if(!confirm("Datenbank ersetzen? Die aktuelle wird vorher automatisch gesichert.")){ input.value=""; return; }
  const m=document.getElementById("dbMsg"); m.textContent="⏳ Übertrage…";
  const fd=new FormData(); fd.append("file",f);
  try{ const r=await fetch("/api/db/import",{method:"POST",body:fd}); const j=await r.json();
    if(j.status==="ok"){ m.textContent="✓ Datenbank übernommen (Backup angelegt)"; toast("Datenbank importiert"); reloadAll(); loadDbInfo(); }
    else { m.textContent="⚠ "+(j.error||"Fehler"); }
  }catch(e){ m.textContent="⚠ Upload fehlgeschlagen"; }
  input.value="";
}

// ── Kraft ──
let _exById={};
function sparkline(data, trend){
  data=(data||[]).filter(v=>v!=null);
  if(data.length<2) return `<span style="width:84px"></span>`;
  const W=84,H=30,p=3, mn=Math.min(...data), mx=Math.max(...data), rng=(mx-mn)||1;
  const xs=i=>p+i/(data.length-1)*(W-2*p), ys=v=>H-p-(v-mn)/rng*(H-2*p);
  const pts=data.map((v,i)=>`${xs(i).toFixed(1)},${ys(v).toFixed(1)}`).join(" ");
  const col=trend==null?"#7cc4ff":(trend>=0?"#34d27b":"#ff5c5c");
  const lx=xs(data.length-1).toFixed(1), ly=ys(data[data.length-1]).toFixed(1);
  return `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" style="flex:0 0 auto" aria-hidden="true">
    <polyline points="${pts}" fill="none" stroke="${col}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>
    <circle cx="${lx}" cy="${ly}" r="2.5" fill="${col}"/></svg>`;
}
async function loadStrength(){
  const exs=await get("/api/exercises"); _exById={};
  document.getElementById("kr_exlist").innerHTML=exs.map(e=>{_exById[e.name]=e; return `<option value="${e.name}">`;}).join("");
  const d=await get("/api/strength");
  document.getElementById("kr_summary").innerHTML = (d.summary||[]).map(r=>`
    <div class="day-ev-row"><span class="grow"><strong>${r.exercise}</strong> <span class="src">${r.category||''}</span><br>
      <span style="color:var(--muted);font-size:.78rem">best ${r.best_text} · zuletzt ${r.last_top}${r.trend_e1rm!=null?` · Trend ${r.trend_e1rm>=0?'+':''}${r.trend_e1rm}kg`:''}</span></span>
      ${sparkline(r.spark, r.trend_e1rm)}
      <span style="font-family:var(--font-mono);color:var(--green-bright);font-weight:600;min-width:64px;text-align:right">${r.best_e1rm}kg</span></div>`).join("") || "<p style='color:var(--muted)'>Noch keine Sätze.</p>";
  document.getElementById("kr_recent").innerHTML = (d.recent||[]).map(s=>`
    <div class="day-ev-row"><span class="grow">${fmtMD(s.date)} · <strong>${s.exercise}</strong> ${s.weight_kg}kg × ${s.reps}${s.rpe?` @RPE${s.rpe}`:''}${s.is_warmup?' (WU)':''}</span>
      <button class="btn btn-danger" onclick="delSet(${s.id})">🗑</button></div>`).join("") || "<p style='color:var(--muted)'>—</p>";
}
async function addSet(){
  const ex=val("kr_ex").trim(); if(!ex){toast("Übung angeben");return;}
  const cat=_exById[ex]?_exById[ex].category:"accessory";
  await postJSON("/api/strength","POST",{exercise:ex,category:cat,date:iso(new Date()),
    weight_kg:parseFloat(val("kr_w"))||null,reps:parseInt(val("kr_r"))||null,rpe:parseFloat(val("kr_rpe"))||null});
  document.getElementById("kr_w").value="";document.getElementById("kr_r").value="";document.getElementById("kr_rpe").value="";
  document.getElementById("kr_msg").textContent="✓ gespeichert"; loadStrength(); toast("Satz gespeichert");
}
async function delSet(id){ await postJSON("/api/strength/"+id,"DELETE"); loadStrength(); }

// ── Morgen-Check ──
const MC_FIELDS=[["soreness_legs","Beine wund",false],["soreness_upper","Oberkörper wund",false],["sleep_quality","Schlafqualität",true],["motivation","Motivation",true],["stress","Stress",false]];
async function loadMorning(){
  let m={}; try{ m=await get("/api/morning"); }catch(e){}
  const filled = m && (m.soreness_legs||m.sleep_quality||m.motivation||m.stress);
  const st=document.getElementById("mcState"); if(st) st.textContent = filled? "✓ heute erfasst" : "— heute noch offen";
  const sel=(k,good)=>`<select id="mc_${k}" style="background:var(--bg2);border:1px solid var(--border);color:var(--text);border-radius:8px;padding:6px">
    <option value="" ${!m[k]?'selected':''}>–</option>${[1,2,3,4,5].map(n=>`<option value="${n}" ${m[k]==n?'selected':''}>${n}</option>`).join("")}</select>`;
  const hint=good=>good?'<span style="font-size:.62rem;color:var(--muted2)">1 schlecht · 5 top</span>':'<span style="font-size:.62rem;color:var(--muted2)">1 frisch · 5 stark</span>';
  document.getElementById("mcForm").innerHTML=`
    <div style="display:flex;gap:16px;flex-wrap:wrap;align-items:flex-end">
      ${MC_FIELDS.map(([k,l,good])=>`<div><div style="font-size:.74rem;color:var(--muted)">${l}</div>${sel(k,good)}<br>${hint(good)}</div>`).join("")}
      <input id="mc_note" value="${(m.note||'').replace(/"/g,'&quot;')}" placeholder="Notiz" style="flex:1;min-width:140px;background:var(--bg2);border:1px solid var(--border);color:var(--text);border-radius:8px;padding:8px">
      <button class="btn btn-primary" onclick="saveMorning()">Speichern</button>
    </div>`;
}
async function saveMorning(){
  const b={note:val("mc_note")};
  MC_FIELDS.forEach(([k])=>{ const v=val("mc_"+k); b[k]=v?parseInt(v):null; });
  await postJSON("/api/morning","POST",b);
  toast("Morgen-Check gespeichert"); reloadAll();
}

// ── Best-Efforts ──
async function scanBestEfforts(){
  const m=document.getElementById("beMsg"); if(m) m.textContent="⏱ Scanne Läufe nach schnellsten Abschnitten…";
  const r=await postJSON("/api/best-efforts","POST",{days:90});
  if(r.error){ if(m) m.textContent="⚠ "+r.error; return; }
  const upd=(r.updated||[]).map(u=>`${u.metric.replace('race_','')}: ${fmtPred(u.sec)}`).join(", ");
  if(m) m.textContent=`✓ ${r.scanned} Läufe gescannt` + (upd?` · neue Bestwerte: ${upd}`:" · keine neuen Bestwerte");
  loadPredict(); toast("Best-Efforts aktualisiert");
}

// ── Interferenz (Belastung nach Disziplin) ──
async function loadInterference(){
  const d=await get("/api/interference");
  const dist=d.distribution_4w||{};
  const dEl=document.getElementById("interfDist");
  if(dEl) dEl.textContent=`4 Wo: Lauf ${d.run_share||0}% · Kraft+Hyrox ${d.strength_hyrox_share||0}%`;
  const wk=d.weekly||[];
  const col={run:"#34d27b",strength:"#bf5af3",hyrox:"#ffd60a",bike:"#7cc4ff",other:"#8b91a3"};
  const lbl={run:"Lauf",strength:"Kraft",hyrox:"Hyrox",bike:"Rad"};
  const ds=["run","strength","hyrox","bike"].map((g,i,arr)=>({label:lbl[g],data:wk.map(w=>w[g]||0),backgroundColor:col[g],stack:"s",
    borderRadius:i===arr.length-1?4:0,borderSkipped:false,barPercentage:.92,categoryPercentage:.9}));
  if(charts.interf) charts.interf.destroy();
  const io=chartBase(); io.scales.x.stacked=true; io.scales.y.stacked=true;
  charts.interf=new Chart(document.getElementById("interfChart"),{type:"bar",
    data:{labels:wk.map(w=>fmtMD(w.week)),datasets:ds}, options:io});
}

// ── Verletzungen ──
async function loadInjuries(){
  const items=await get("/api/injuries");
  const sevCol=s=>s>=4?"var(--red)":s>=3?"var(--yellow)":"var(--muted)";
  document.getElementById("injuryList").innerHTML = items.map(i=>`
    <div class="goal" style="${i.status==='resolved'?'opacity:.55':''}">
      <div class="goal-head">
        <span class="prio" style="background:rgba(255,69,58,.15);color:${sevCol(i.severity)}">${i.severity||'?'}</span>
        <strong>${i.area||''}${i.side&&i.side!=='-'?' ('+i.side+')':''}</strong>
        <span class="gtag">${i.kind||''}</span>
        <span class="countdown">${(i.date||'').slice(0,10)} · ${i.status}</span>
      </div>
      <div class="goal-meta">${i.load_note?'Auslöser: '+i.load_note+' · ':''}${i.notes||''}</div>
      <div class="btnrow">
        <button class="btn btn-ghost" onclick='editInjury(${JSON.stringify(i)})'>Bearbeiten</button>
        ${i.status!=='resolved'?`<button class="btn btn-ghost" onclick="resolveInjury(${i.id})">Als verheilt markieren</button>`:''}
      </div></div>`).join("") || "<p style='color:var(--muted)'>Keine Einträge – gut so.</p>";
}
function editInjury(i){
  i=i||{}; const v=(k,d="")=>i[k]!=null?i[k]:d;
  const opt=(val,cur,t)=>`<option value="${val}" ${cur===val?'selected':''}>${t}</option>`;
  showModal(`<h3>${i.id?'Verletzung bearbeiten':'Neue Verletzung / Niggle'}</h3>
    <label>Körperregion</label><input id="in_area" value="${v('area')}" placeholder="z.B. Wade, Knie, Achillessehne, ISG">
    <label>Seite</label><select id="in_side">${opt('-',v('side','-'),'–')}${opt('links',v('side'),'links')}${opt('rechts',v('side'),'rechts')}${opt('beidseitig',v('side'),'beidseitig')}</select>
    <label>Schwere (1 leicht – 5 stark)</label><input id="in_sev" type="number" min="1" max="5" value="${v('severity',2)}">
    <label>Art</label><select id="in_kind">${["Muskel","Sehne","Gelenk","Knochen","sonstiges"].map(k=>opt(k,v('kind'),k)).join("")}</select>
    <label>Datum</label><input id="in_date" type="date" value="${v('date',iso(new Date())).slice(0,10)}">
    <label>Auslöser / Belastungsbezug</label><input id="in_load" value="${v('load_note')}" placeholder="z.B. nach Long Run / Sled">
    <label>Notiz</label><textarea id="in_notes" rows="2">${v('notes')}</textarea>
    <div class="btnrow"><button class="btn btn-primary" onclick="saveInjury(${i.id||'null'})">Speichern</button>
      <button class="btn btn-ghost" onclick="closeModal()">Abbrechen</button></div>`);
}
async function saveInjury(id){
  const body={area:val("in_area"),side:val("in_side"),severity:parseInt(val("in_sev"))||null,kind:val("in_kind"),
    date:val("in_date"),load_note:val("in_load"),notes:val("in_notes")};
  if(id) await postJSON("/api/injuries/"+id,"PATCH",body); else await postJSON("/api/injuries","POST",body);
  closeModal(); loadInjuries(); toast("Gespeichert");
}
async function resolveInjury(id){ await postJSON("/api/injuries/"+id,"PATCH",{status:"resolved"}); loadInjuries(); toast("Als verheilt markiert"); }

// ── Renn-Prognose ──
async function loadPredict(){
  const box=document.getElementById("predictBox"); if(!box) return;
  const d=await get("/api/predict");
  const p=d.races;
  if(!p || !p.have_data){ box.innerHTML="<p style='color:var(--muted)'>Noch keine Wettkampfzeit erfasst – sobald ein Rennen (oder Test) vorliegt, erscheint hier die Prognose.</p>"; return; }
  let html=`<div style="font-size:.78rem;color:var(--muted);margin-bottom:8px">Basis: ${p.basis.label} ${p.basis.time}</div><div class="kpis">`;
  for(const m of ["race_5k","race_10k","race_hm","race_marathon"]){
    const v=p.predictions[m]; if(!v) continue;
    html+=`<div class="kpi"><div class="val" style="${v.actual?'':'color:var(--muted)'}">${fmtPred(v.sec)}</div><div class="lbl">${v.label}${v.actual?' (real)':' (Prog.)'}</div></div>`;
  }
  html+="</div>";
  if(d.goals && d.goals.length){
    html+=`<div style="margin-top:14px;display:flex;flex-wrap:wrap;gap:18px">`+d.goals.map(g=>{
      const col=g.on_track?"#34d27b":"#ffaf4a";
      const gapMin=g.gap_sec!=null?Math.round(g.gap_sec/60):null;
      const center=g.on_track?"✓":(gapMin!=null?"+"+gapMin+"m":"–");
      const pct=g.on_track?100:65;
      return `<div style="display:flex;align-items:center;gap:12px">${miniRing(pct,col,center,"")}
        <div><div style="font-size:.86rem">🎯 ${g.goal}</div>
        <div style="font-size:.76rem;color:var(--muted)">Ziel ${g.target} · Prognose ${g.predicted} · <span style="color:${col}">${g.on_track?'auf Kurs':'noch nicht'}</span></div></div></div>`;
    }).join("")+`</div>`;
  }
  if(d.hyrox && d.hyrox.have_data){
    html+=`<div style="margin-top:10px;font-size:.84rem;color:var(--muted)">Hyrox Best-Case (Summe deiner Stations-Bestwerte): <strong style="color:var(--green-bright)">${d.hyrox.best_case}</strong>${d.hyrox.potential_sec?` · Potenzial ${Math.round(d.hyrox.potential_sec/60)} min ggü. letztem Lauf`:''}</div>`;
  }
  box.innerHTML=html;
}
function fmtPred(s){ if(s==null)return"–"; s=Math.round(s); const h=Math.floor(s/3600),m=Math.floor(s%3600/60),x=s%60; return h?`${h}:${String(m).padStart(2,'0')}:${String(x).padStart(2,'0')}`:`${m}:${String(x).padStart(2,'0')}`; }

// ── Aerobe Effizienz ──
async function loadEfficiency(){
  const d=await get("/api/trends/efficiency?days=120");
  const tEl=document.getElementById("efTrend");
  if(d.trend && tEl){ const c=d.trend.change_pct; tEl.innerHTML=`Trend: <span style="color:${c>=0?'var(--green)':'var(--red)'}">${c>=0?'+':''}${c}%</span>`; }
  else if(tEl){ tEl.textContent=""; }
  const wk=d.weekly||[];
  if(charts.ef) charts.ef.destroy();
  const eo=chartBase(); eo.plugins.legend.display=false;
  charts.ef=new Chart(document.getElementById("efChart"),{type:"line",
    data:{labels:wk.map(w=>fmtMD(w.week)),datasets:[{label:"Effizienz-Faktor",data:wk.map(w=>w.ef),borderColor:"#5cf0a0",borderWidth:3,pointRadius:0,tension:.35,spanGaps:true,fill:true,backgroundColor:cgrad("efChart","#34d27b")}]},
    options:eo});
}

// ── Tests ──
async function loadTests(){
  const ts=await get("/api/tests");
  document.getElementById("testList").innerHTML = ts.map(t=>{
    let d={}; try{d=JSON.parse(t.derived||"{}")}catch(e){}
    const det=Object.entries(d).filter(([k])=>k!=="applied_to").map(([k,v])=>`${k}: ${v}`).join(" · ");
    return `<div class="day-ev-row"><span class="grow">${(t.date||'').slice(0,10)} · <strong>${t.test_type}</strong> = ${t.result_text}${t.avg_hr?` (Ø-HF ${t.avg_hr})`:''}
      <br><span style="color:var(--muted);font-size:.78rem">${det}${d.applied_to&&d.applied_to.length?` → ${d.applied_to.join(', ')}`:''}</span></span></div>`;
  }).join("") || "<p style='color:var(--muted)'>Noch keine Tests.</p>";
}
function addTest(){
  showModal(`<h3>Leistungstest erfassen</h3>
    <label>Testtyp</label><select id="t_type" onchange="testHint()">
      <option value="5k_tt">5 km Time-Trial</option>
      <option value="ftp_20">FTP 20-min (Watt)</option>
      <option value="lthr_field">Feld-LTHR (Ø-HF)</option>
      <option value="cooper">Cooper 12-min (Meter)</option></select>
    <label>Datum</label><input id="t_date" type="date" value="${iso(new Date())}">
    <label>Ergebnis <span id="t_hint" style="color:var(--muted)">z.B. 20:30</span></label><input id="t_res" placeholder="">
    <label>Ø-HF (optional, für LTHR aus 5k)</label><input id="t_hr" type="number">
    <div class="btnrow"><button class="btn btn-primary" onclick="saveTest()">Speichern &amp; anwenden</button>
      <button class="btn btn-ghost" onclick="closeModal()">Abbrechen</button></div>`);
}
function testHint(){ const h={"5k_tt":"z.B. 20:30","ftp_20":"Watt, z.B. 250","lthr_field":"bpm, z.B. 172","cooper":"Meter, z.B. 3000"}; document.getElementById("t_hint").textContent=h[val("t_type")]||""; }
async function saveTest(){
  const r=await postJSON("/api/tests","POST",{test_type:val("t_type"),date:val("t_date"),result_text:val("t_res"),avg_hr:parseInt(val("t_hr"))||null});
  closeModal(); loadTests(); toast("Test angewandt: "+((r.derived&&r.derived.applied_to)||[]).join(", "));
}

// ── Hyrox ──
function fmtS(s){ if(s==null)return"–"; s=Math.round(s); const m=Math.floor(s/60),x=s%60; return `${m}:${String(x).padStart(2,'0')}`; }
function miniRing(pct, color, center, label){
  const R=22, C=2*Math.PI*R, off=C*(1-Math.max(0,Math.min(100,pct))/100);
  return `<div style="display:flex;flex-direction:column;align-items:center;gap:5px;width:66px">
    <svg width="58" height="58" viewBox="0 0 58 58">
      <circle cx="29" cy="29" r="${R}" fill="none" stroke="rgba(255,255,255,.07)" stroke-width="5"/>
      <circle cx="29" cy="29" r="${R}" fill="none" stroke="${color}" stroke-width="5" stroke-linecap="round"
        stroke-dasharray="${C.toFixed(1)}" stroke-dashoffset="${off.toFixed(1)}" transform="rotate(-90 29 29)"/>
      <text x="29" y="33" text-anchor="middle" fill="${color}" style="font:700 .64rem var(--font-mono)">${center}</text>
    </svg>
    <span style="font-size:.58rem;color:var(--muted);text-align:center;line-height:1.15">${label}</span>
  </div>`;
}
async function loadHyrox(){
  const d=await get("/api/hyrox"); const box=document.getElementById("hyroxBox");
  if(!d.sims||!d.sims.length){ box.innerHTML="<p style='color:var(--muted)'>Keine Hyrox-Einträge.</p>"; return; }
  const a=d.latest, sim=a.sim;
  let html=`<div style="margin-bottom:12px"><strong>${sim.division||''} · ${(sim.date||'').slice(0,10)} · Gesamt ${fmtS(sim.total_sec)}</strong><br>
    <span style="color:var(--muted);font-size:.8rem">Läufe ${fmtS(a.run_total)} (${a.run_vs_target>=0?'+':''}${a.run_vs_target}s vs Ziel) · Stationen ${fmtS(a.station_total)} (${a.station_vs_target>=0?'+':''}${a.station_vs_target}s)</span></div>`;
  const st=(a.rows||[]).filter(r=>r.kind==="station");
  if(st.length){
    html+=`<div style="font-size:.7rem;text-transform:uppercase;letter-spacing:.1em;color:var(--muted);margin:4px 0 8px">Stationen vs. Ziel</div>`;
    html+=`<div style="display:flex;flex-wrap:wrap;gap:10px">`+st.map(r=>{
      const t=r.target_sec||0, s=r.split_sec||0, dl=r.delta_sec;
      const pct = t&&s ? Math.min(100, t/s*100) : 0;
      const col = !t ? "#8b91a3" : (dl<=0 ? "#34d27b" : (dl>15 ? "#ff5c5c" : "#ffd60a"));
      const center = !t||s===0 ? "—" : (dl<=0 ? "✓" : "+"+dl);
      return miniRing(pct, col, center, r.name);
    }).join("")+`</div>`;
  }
  html+=`<div style="margin-top:14px">${d.sims.map(s=>`<button class="infoi" style="width:auto;border-radius:980px;padding:4px 10px" onclick="delHyrox(${s.id})">🗑 ${(s.date||'').slice(0,10)}</button>`).join(" ")}</div>`;
  box.innerHTML=html;
}
async function delHyrox(id){ if(confirm("Hyrox-Eintrag löschen?")){ await postJSON("/api/hyrox/"+id,"DELETE"); loadHyrox(); } }
async function addHyrox(){
  const div="Open";
  const seq=(await get("/api/hyrox/sequence?division="+div)).sequence;
  const rows=seq.map((s,i)=>`<tr><td style="font-size:.8rem">${s.name}</td>
    <td><input id="hx_${i}" type="text" placeholder="${fmtS(s.target_sec)}" style="width:80px;background:var(--bg2);border:1px solid var(--border);color:var(--text);border-radius:8px;padding:5px"></td>
    <td style="color:var(--muted);font-size:.74rem">Ziel ${fmtS(s.target_sec)}</td></tr>`).join("");
  showModal(`<h3>Hyrox erfassen</h3>
    <label>Division</label><select id="hx_div">${["Open","Pro","Doubles"].map(x=>`<option ${x===div?'selected':''}>${x}</option>`).join("")}</select>
    <label>Datum</label><input id="hx_date" type="date" value="${iso(new Date())}">
    <p style="font-size:.76rem;color:var(--muted);margin-top:8px">Splits als mm:ss (leer lassen wenn unbekannt):</p>
    <table style="width:100%">${rows}</table>
    <div class="btnrow"><button class="btn btn-primary" onclick='saveHyrox(${JSON.stringify(seq)})'>Speichern</button>
      <button class="btn btn-ghost" onclick="closeModal()">Abbrechen</button></div>`);
}
async function saveHyrox(seq){
  const toSec=v=>{ v=(v||"").trim(); if(!v)return 0; const p=v.split(":").map(Number); return p.length===2?p[0]*60+p[1]:(p.length===3?p[0]*3600+p[1]*60+p[2]:Number(v)); };
  const splits=seq.map((s,i)=>({kind:s.kind,name:s.name,split_sec:toSec(val("hx_"+i))}));
  await postJSON("/api/hyrox","POST",{date:val("hx_date"),division:val("hx_div"),splits});
  closeModal(); loadHyrox(); toast("Hyrox gespeichert");
}

// ── Leistung ──
const PERF_METRICS = [["vo2max","VO2max"],["weight","Gewicht (kg)"],["race_5k","5 km"],["race_10k","10 km"],["race_hm","Halbmarathon"],["race_marathon","Marathon"],["hyrox","Hyrox"]];
const TIME_METRICS = ["race_5k","race_10k","race_hm","race_marathon","hyrox"];
function fmtSec(s){ if(s==null) return "–"; s=Math.round(s); const h=Math.floor(s/3600),m=Math.floor(s%3600/60),x=s%60; return h?`${h}:${String(m).padStart(2,'0')}:${String(x).padStart(2,'0')}`:`${m}:${String(x).padStart(2,'0')}`; }
async function loadPerformance(){
  const s=await get("/api/performance");
  // Bestwert-Kacheln
  const cards=[];
  for(const [m,lbl] of PERF_METRICS){
    if(!s[m]) continue;
    const v=s[m], t=v.is_time;
    const bestVal=t?fmtSec(v.best.value_num):v.best.value_num;
    const curVal=t?fmtSec(v.current.value_num):v.current.value_num;
    cards.push(`<div class="kpi"><div class="val">${t?bestVal:curVal}</div><div class="lbl">${lbl}${t?` · best`:''}<br>zuletzt ${curVal}</div></div>`);
  }
  document.getElementById("perfCards").innerHTML = cards.join("") || "<span style='color:var(--muted)'>Noch keine Werte. Importiere Aktivitäten oder füge manuell hinzu.</span>";

  // VO2max-Chart
  if(s.vo2max){
    const h=s.vo2max.history.slice().reverse();
    if(charts.vo2) charts.vo2.destroy();
    const vo=chartBase(); vo.plugins.legend.display=false;
    charts.vo2=new Chart(document.getElementById("vo2Chart"),{type:"line",
      data:{labels:h.map(r=>fmtMD(r.date)),datasets:[{label:"VO2max",data:h.map(r=>r.value_num),borderColor:"#5cf0a0",borderWidth:3,pointRadius:0,tension:.35,fill:true,backgroundColor:cgrad("vo2Chart","#34d27b")}]},
      options:vo});
  } else { const c=document.getElementById("vo2Chart"); if(charts.vo2)charts.vo2.destroy(); c.getContext&&c.getContext('2d').clearRect(0,0,c.width,c.height); }

  // Verwaltungs-Liste (inkl. gelöschter zum Wiederherstellen) je Metrik mit Einträgen
  let html="";
  for(const [m,lbl] of PERF_METRICS){
    if(!s[m]) continue;
    const hist=await get("/api/performance/history/"+m);
    html+=`<div class="kb-cat">${lbl}</div>`;
    html+=hist.map(r=>{
      const val=TIME_METRICS.includes(m)?fmtSec(r.value_num):r.value_num;
      const del=r.deleted==1;
      return `<div class="day-ev-row" style="${del?'opacity:.5':''}">
        <span class="grow">${(r.date||'').slice(0,10)} · <strong>${val}</strong>${r.value_text&&r.value_text!=='?'?` [${r.value_text}]`:''}
          <span class="src">${r.source}</span>${r.note?` · ${r.note}`:''}</span>
        ${del?`<button class="btn btn-ghost" onclick="restorePerf(${r.id})">Wiederherstellen</button>`
              :`<button class="btn btn-ghost" onclick="editPerf(${r.id},'${m}',${r.value_num},'${(r.value_text||'')}')">✏️</button>
                <button class="btn btn-danger" onclick="delPerf(${r.id})">🗑</button>`}
      </div>`;
    }).join("");
  }
  document.getElementById("perfList").innerHTML = html || "<p style='color:var(--muted)'>Keine Einträge.</p>";
}
function addPerf(){
  const opt=PERF_METRICS.map(([m,l])=>`<option value="${m}">${l}</option>`).join("");
  showModal(`<h3>Leistungswert hinzufügen</h3>
    <label>Kennwert</label><select id="p_metric" onchange="document.getElementById('p_hint').textContent=['race_5k','race_10k','race_hm','race_marathon','hyrox'].includes(this.value)?'Zeit als mm:ss oder h:mm:ss':'Zahl (z.B. 54 oder 83.5)'">${opt}</select>
    <label>Datum</label><input id="p_date" type="date" value="${iso(new Date())}">
    <label>Wert <span id="p_hint" style="color:var(--muted)">Zahl (z.B. 54)</span></label><input id="p_val" placeholder="z.B. 1:50:00 oder 54">
    <label>Zusatz (z.B. Hyrox-Division Pro/Open)</label><input id="p_txt" placeholder="optional">
    <label>Notiz</label><input id="p_note" placeholder="optional">
    <div class="btnrow"><button class="btn btn-primary" onclick="savePerf()">Speichern</button>
      <button class="btn btn-ghost" onclick="closeModal()">Abbrechen</button></div>`);
}
async function savePerf(){
  await postJSON("/api/performance","POST",{metric:val("p_metric"),date:val("p_date"),value:val("p_val"),value_text:val("p_txt"),note:val("p_note")});
  closeModal(); loadPerformance(); toast("Wert gespeichert");
}
function editPerf(id,m,num,txt){
  const isT=TIME_METRICS.includes(m);
  showModal(`<h3>Wert bearbeiten</h3>
    <label>Wert ${isT?'(mm:ss / h:mm:ss)':'(Zahl)'}</label><input id="e_val" value="${isT?fmtSec(num):num}">
    <label>Zusatz</label><input id="e_txt" value="${txt||''}">
    <div class="btnrow"><button class="btn btn-primary" onclick="savePerfEdit(${id},${isT})">Speichern</button>
      <button class="btn btn-ghost" onclick="closeModal()">Abbrechen</button></div>`);
}
async function savePerfEdit(id,isT){
  let v=val("e_val"); if(isT && v.includes(":")){ const p=v.split(":").map(Number); v=p.length===3?p[0]*3600+p[1]*60+p[2]:p[0]*60+p[1]; } else { v=parseFloat(v); }
  await postJSON("/api/performance/"+id,"PATCH",{value_num:v,value_text:val("e_txt")});
  closeModal(); loadPerformance(); toast("Aktualisiert");
}
async function delPerf(id){ await postJSON("/api/performance/"+id,"DELETE"); loadPerformance(); toast("Gelöscht (wiederherstellbar)"); }
async function restorePerf(id){ await postJSON("/api/performance/"+id,"PATCH",{restore:true}); loadPerformance(); toast("Wiederhergestellt"); }

// ── Session-Feedback + Diagnose ──
