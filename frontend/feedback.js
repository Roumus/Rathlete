const LIMITERS = [["legs","Beine"],["lungs","Atmung"],["lactate","Laktat/Puls"],["pacing","zu schnell"],["prefatigue","Vorermüdung"],["heat","Hitze"],["fuel","Energie"],["sleep","Schlaf"],["motivation","Kopf"]];
let _fbsel = new Set();
async function openFeedback(aid, name){
  const fb = await get("/api/feedback/"+encodeURIComponent(aid));
  _fbsel = new Set((fb.limiters||"").split(",").filter(Boolean));
  const chips = LIMITERS.map(([k,l])=>`<span class="chip fbchip ${_fbsel.has(k)?'on':''}" data-k="${k}" onclick="toggleLim('${k}')">${l}</span>`).join("");
  const opt=(v,cur,t)=>`<option value="${v}" ${cur===v?'selected':''}>${t}</option>`;
  showModal(`<h3>Bewertung – ${name||aid}</h3>
    <label>Wie hart? (RPE 1–10)</label>
    <input id="fb_rpe" type="range" min="1" max="10" step="1" value="${fb.rpe||6}" oninput="document.getElementById('fb_rpeo').textContent=this.value" style="width:100%">
    <div style="text-align:right;font-size:.8rem;color:var(--muted)"><span id="fb_rpeo">${fb.rpe||6}</span>/10</div>
    <label>Ziel erreicht?</label>
    <select id="fb_goal">${opt('yes',fb.goal_met,'Ja, wie geplant')}${opt('partial',fb.goal_met,'Teilweise')}${opt('no',fb.goal_met,'Nein')}</select>
    <label>Durchführung</label>
    <select id="fb_cont">${opt('as_planned',fb.continuity,'Wie geplant durchgezogen')}${opt('extra_rest',fb.continuity,'Nur mit Extrapausen')}${opt('cut_short',fb.continuity,'Abgebrochen/verkürzt')}</select>
    <label>Was hat limitiert? (mehrfach)</label>
    <div style="margin-top:4px">${chips}</div>
    <label style="margin-top:10px">Notiz</label>
    <textarea id="fb_notes" rows="2" placeholder="z.B. Beine ab km 7 dicht, Puls blieb oben">${fb.notes||''}</textarea>
    <div class="btnrow">
      <button class="btn btn-primary" onclick="saveFeedback('${aid}','${(name||'').replace(/'/g,'')}')">Speichern</button>
      <button class="btn btn-ghost" onclick="closeModal()">Abbrechen</button>
    </div>`);
}
function toggleLim(k){ _fbsel.has(k)?_fbsel.delete(k):_fbsel.add(k); document.querySelectorAll('.fbchip').forEach(c=>c.classList.toggle('on', _fbsel.has(c.dataset.k))); }
async function saveFeedback(aid, name){
  await postJSON("/api/feedback","POST",{activity_id:aid, date:iso(new Date()),
    rpe:parseInt(val("fb_rpe")), goal_met:val("fb_goal"), continuity:val("fb_cont"),
    limiters:[..._fbsel].join(","), notes:val("fb_notes")});
  closeModal(); toast("Bewertung gespeichert");
  openActivity({id:aid, name});
}
async function showDiagnose(aid, name){
  const p=document.getElementById("analysisPanel"); p.style.display="block";
  p.innerHTML="⏳ Werte aus…";
  const d=await get("/api/activity/"+encodeURIComponent(aid)+"/diagnose");
  const o=d.objective||{};
  let html=`<div style="font-weight:600;margin-bottom:6px">${name||aid}</div>`;
  html+=`<div style="font-size:.8rem;color:var(--muted);margin-bottom:8px">`+
    [o.pace_decay_pct!=null?`Pace-Zerfall ${o.pace_decay_pct}%`:"",
     o.decoupling_pct!=null?`Decoupling ${o.decoupling_pct}%`:"",
     o.hrr60_best!=null?`HF-Erholung ${o.hrr60_best}bpm/60s`:"",
     o.sec_above_z4!=null?`${o.sec_above_z4}s über Z4`:""].filter(Boolean).join(" · ")+`</div>`;
  if(d.hypotheses && d.hypotheses.length){
    html+=`<div style="font-size:.78rem;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);margin:6px 0 4px">Limiter-Hypothesen</div>`;
    const col={hoch:"var(--red)",mittel:"var(--yellow)",niedrig:"var(--muted)"};
    html+=d.hypotheses.map(h=>`<div style="margin-bottom:6px"><span style="color:${col[h.confidence]};font-weight:600">${h.label}</span> <span style="font-size:.72rem;color:var(--muted)">(${h.confidence})</span><br><span style="font-size:.8rem;color:var(--muted)">${h.evidence}</span></div>`).join("");
  }
  if(d.questions && d.questions.length){
    html+=`<div style="font-size:.78rem;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);margin:8px 0 4px">Gegenfragen</div><ul class="flags">${d.questions.map(q=>`<li>${q}</li>`).join("")}</ul>`;
  }
  html+=`<div id="envStat" style="font-size:.8rem;color:var(--muted);margin:8px 0 2px"></div>`;
  html+=`<canvas id="ovChart" style="margin-top:6px;max-height:200px"></canvas>`;
  html+=`<canvas id="elevChart" style="margin-top:10px;max-height:150px;display:none"></canvas>`;
  html+=`<p style="font-size:.74rem;color:var(--muted2);margin-top:8px">Tiefer einsteigen? Schreib mir im Chat: „analysiere ${name||'diese Einheit'}".</p>`;
  p.innerHTML=html;
  // HF/Pace-Overlay + Höhenprofil + Temperatur
  try{
    const s=await get("/api/activity/"+encodeURIComponent(aid)+"/streams");
    if(!s.error && s.t){
      if(charts.ov) charts.ov.destroy();
      charts.ov=new Chart(document.getElementById("ovChart"),{data:{labels:s.t,datasets:[
        {label:"HF",data:s.hr,borderColor:"#ff5c5c",borderWidth:1.5,pointRadius:0,yAxisID:"y",tension:.2,spanGaps:true},
        {label:"Pace (s/km)",data:s.pace,borderColor:"#34d27b",borderWidth:1.5,pointRadius:0,yAxisID:"y1",tension:.2,spanGaps:true},
      ]},options:{plugins:{legend:{labels:{boxWidth:12,usePointStyle:true}}},scales:{
        y:{position:"left",title:{display:true,text:"HF"}},
        y1:{position:"right",reverse:true,grid:{display:false},title:{display:true,text:"Pace"}},
        x:{title:{display:true,text:"min"},ticks:{maxTicksLimit:8}}}}});
      // Umgebungs-Stat (Höhenmeter + Temperatur)
      const env=[];
      if(s.elev_gain!=null) env.push(`⛰ ${s.elev_gain} Höhenmeter`);
      if(s.avg_temp!=null)  env.push(`🌡 ${s.avg_temp}°C`);
      document.getElementById("envStat").textContent = env.join("  ·  ");
      // Höhenprofil über Distanz
      if(s.alt && s.km && s.alt.some(x=>x!=null)){
        const ec=document.getElementById("elevChart"); ec.style.display="block";
        if(charts.elev) charts.elev.destroy();
        charts.elev=new Chart(ec,{data:{labels:s.km,datasets:[
          {label:"Höhe (m)",data:s.alt,borderColor:"#7aa2ff",backgroundColor:"rgba(122,162,255,.18)",
           borderWidth:1.5,pointRadius:0,fill:true,tension:.3,spanGaps:true},
        ]},options:{plugins:{legend:{labels:{boxWidth:12,usePointStyle:true}}},scales:{
          y:{title:{display:true,text:"m"}},
          x:{title:{display:true,text:"km"},ticks:{maxTicksLimit:8}}}}});
      }
    }
  }catch(e){}
}

// Sekunden → m:ss  und  enger Achsenbereich (min/max ± Rand statt 0..max)
const _mmss = s => { s=Math.round(s); return Math.floor(s/60)+":"+String(s%60).padStart(2,"0"); };
const _rng = (arr,pad) => { const v=(arr||[]).filter(x=>x!=null&&!isNaN(x)); if(!v.length) return {}; const lo=Math.min(...v),hi=Math.max(...v); const p=(pad!=null?pad:Math.max(1,(hi-lo)*0.1)); return {min:lo-p,max:hi+p}; };

// ── Aktivitäts-Drawer (vereinheitlicht mit der Sidebar) ──
async function openActivity(act){
  if(typeof act==="string") act={id:act};
  const id=act.id, name=act.name||id;
  const body=document.getElementById("drawerBody");
  body.innerHTML='<div class="dw-pad">⏳ Analysiere Einheit…</div>';
  document.getElementById("drawer").classList.add("open");
  document.getElementById("drawerScrim").classList.add("open");
  const esc=s=>(s==null?"":(""+s)).replace(/</g,"&lt;").replace(/>/g,"&gt;");
  const chip=v=>v?`<span class="chip">${esc(v)}</span>`:"";
  let d={}; try{ d=await get("/api/activity/"+encodeURIComponent(id)+"/diagnose"); }catch(e){}
  const o=(d&&d.objective)||{};
  const dateLbl=act.date?new Date(act.date).toLocaleDateString("de-DE",{weekday:"long",day:"2-digit",month:"long"}):"";
  let h=`<div class="dw-pad">
    <div class="dw-head"><div><div class="dw-title">${esc(name)||"Aktivität"}</div>
      <div style="font-size:.8rem;color:var(--muted)">${dateLbl}${act.source?" · "+esc(act.source):""}</div></div>
      <button class="dw-close" title="Breit/Schmal" onclick="dwToggleWide()" style="margin-left:auto">⤢</button>
      <button class="dw-close" onclick="closeDrawer()" style="margin-left:6px">✕</button></div>
    <div class="dw-meta">
      ${chip(act.sport_type)}${chip(act.distance_km?act.distance_km+" km":"")}${chip(act.duration||act.duration_formatted)}
      ${chip(act.pace||act.pace_formatted)}${chip(act.avg_hr?act.avg_hr+" bpm":"")}
      ${chip(act.elevation_m!=null?Math.round(act.elevation_m)+" hm":"")}${chip(act.avg_temp_c!=null?act.avg_temp_c+"°C":"")}
    </div>`;
  const obj=[o.pace_decay_pct!=null?`Pace-Zerfall ${o.pace_decay_pct}%`:"",o.decoupling_pct!=null?`HF-Decoupling ${o.decoupling_pct}%`:"",
    o.hrr60_best!=null?`HF-Erholung ${o.hrr60_best} bpm/60s`:"",o.sec_above_z4!=null?`${o.sec_above_z4}s über Z4`:""].filter(Boolean);
  if(obj.length) h+=`<div class="dw-sec"><h4>Objektiv</h4><div class="dw-card">${obj.join(" · ")}</div></div>`;
  if(d&&d.hypotheses&&d.hypotheses.length){ const col={hoch:"var(--red)",mittel:"var(--yellow)",niedrig:"var(--muted)"};
    h+=`<div class="dw-sec"><h4>Limiter-Hypothesen</h4>`+d.hypotheses.map(x=>`<div class="dw-card" style="margin-bottom:6px"><span style="color:${col[x.confidence]};font-weight:600">${esc(x.label)}</span> <span style="font-size:.72rem;color:var(--muted)">(${x.confidence})</span><br><span style="font-size:.82rem;color:var(--muted)">${esc(x.evidence)}</span></div>`).join("")+`</div>`; }
  if(d&&d.questions&&d.questions.length) h+=`<div class="dw-sec"><h4>Gegenfragen</h4><ul class="flags">${d.questions.map(q=>`<li>${esc(q)}</li>`).join("")}</ul></div>`;
  h+=`<div class="dw-sec"><h4>Strecke (GPS)</h4><div id="dwMap" style="height:230px;border-radius:12px;overflow:hidden;display:none"></div><div id="dwMapNote" style="font-size:.76rem;color:var(--muted2)"></div></div>`;
  h+=`<div class="dw-sec"><h4>HF-Verlauf <span style="font-weight:400;color:var(--muted2);font-size:.8rem">— Linie nach HF-Zone eingefärbt</span></h4>
    <div id="dwEnvStat" style="font-size:.8rem;color:var(--muted);margin-bottom:4px"></div>
    <div id="dwOvToggles" class="ov-toggles"></div>
    <canvas id="dwOv" style="max-height:260px"></canvas>
    <div id="dwZoneLegend" class="ov-legend"></div>
    <div style="font-size:.72rem;color:var(--muted2);margin-top:4px">Tipp: über die Buttons oben Pace/Höhe dazuschalten.</div>
    <div id="dwStreamNote" style="font-size:.76rem;color:var(--muted2);margin-top:6px"></div></div>`;
  h+=`<div class="dw-sec"><h4>Zeit in HF-Zonen</h4><canvas id="dwZones" style="max-height:150px"></canvas><div id="dwZonesNote" style="font-size:.76rem;color:var(--muted2)"></div></div>`;
  h+=`<div class="dw-sec"><h4>km-Splits</h4><canvas id="dwSplits" style="max-height:160px"></canvas><div id="dwSplitsNote" style="font-size:.76rem;color:var(--muted2)"></div></div>`;
  h+=`<div class="dw-sec"><div class="btnrow"><button class="btn btn-primary" onclick="closeDrawer();openFeedback('${(""+id).replace(/'/g,"")}','${esc(name).replace(/'/g,"")}')">★ Bewerten</button></div>
    <p style="font-size:.74rem;color:var(--muted2);margin-top:8px">Tiefer einsteigen? Schreib mir im Chat: „analysiere ${esc(name)||'diese Einheit'}".</p></div></div>`;
  body.innerHTML=h;
  // HF-Zonen + km-Splits aus der (gecachten) Analyse
  try{
    const an=await get("/api/activity/"+encodeURIComponent(id)+"/analysis");
    const zm=an&&an.zone_minutes;
    if(zm&&zm.some(x=>x>0)){
      const labels=zm.map((_,i)=>"Z"+(i+1)); const cols=["#34d27b","#5cf0a0","#ffd60a","#ff9f0a","#ff5c5c","#c850ff"];
      if(charts.dwz) charts.dwz.destroy();
      charts.dwz=new Chart(document.getElementById("dwZones"),{type:"bar",data:{labels,datasets:[{data:zm.map(m=>Math.round(m)),backgroundColor:labels.map((_,i)=>cols[i]||"#34d27b")}]},
        options:{plugins:{legend:{display:false},tooltip:{callbacks:{label:c=>c.parsed.y+" min"+(an.zone_pct?` · ${an.zone_pct[c.dataIndex]}%`:"")}}},scales:{y:{title:{display:true,text:"min"}}}}});
    } else { document.getElementById("dwZones").style.display="none"; document.getElementById("dwZonesNote").textContent="Keine HF-Zonendaten (Zonen in Einstellungen setzen / HF-Stream nötig)."; }
    const ks=an&&an.km_splits_sec;
    if(ks&&ks.length){
      if(charts.dws) charts.dws.destroy();
      const sr=_rng(ks, Math.max(5,(Math.max(...ks)-Math.min(...ks))*0.15));
      charts.dws=new Chart(document.getElementById("dwSplits"),{type:"bar",data:{labels:ks.map((_,i)=>i+1),datasets:[{data:ks,backgroundColor:"#7aa2ff"}]},
        options:{plugins:{legend:{display:false},tooltip:{callbacks:{label:c=>_mmss(c.parsed.y)+"/km"}}},
        scales:{y:{reverse:true,min:sr.min,max:sr.max,title:{display:true,text:"min/km (oben = schneller)"},ticks:{callback:v=>_mmss(v)}},x:{title:{display:true,text:"km"}}}}});
    } else { document.getElementById("dwSplits").style.display="none"; document.getElementById("dwSplitsNote").textContent="Keine km-Splits."; }
  }catch(e){}
  try{
    const s=await get("/api/activity/"+encodeURIComponent(id)+"/streams");
    if(s&&!s.error&&s.t){
      // GPS-Karte (Leaflet)
      if(typeof L!=="undefined" && s.route && s.route.length>1){
        const md=document.getElementById("dwMap"); md.style.display="block";
        try{ if(window._dwMap){ window._dwMap.remove(); window._dwMap=null; } }catch(_){}
        const map=L.map(md,{attributionControl:false});
        L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",{maxZoom:18}).addTo(map);
        const line=L.polyline(s.route,{color:"#34d27b",weight:4}).addTo(map);
        L.circleMarker(s.route[0],{radius:5,color:"#5cf0a0",fillOpacity:1}).addTo(map);
        L.circleMarker(s.route[s.route.length-1],{radius:5,color:"#ff5c5c",fillOpacity:1}).addTo(map);
        map.fitBounds(line.getBounds(),{padding:[18,18]});
        window._dwMap=map; setTimeout(()=>{try{map.invalidateSize();}catch(_){}}, 250);
      } else if(!s.route){ const mn=document.getElementById("dwMapNote"); if(mn) mn.textContent="Keine GPS-Daten (Indoor / kein Strava-GPS)."; }
      const env=[]; if(s.elev_gain!=null) env.push(`⛰ ${s.elev_gain} hm`); if(s.avg_temp!=null) env.push(`🌡 ${s.avg_temp}°C`);
      const es=document.getElementById("dwEnvStat"); if(es) es.textContent=env.join("  ·  ");
      const hasAlt=s.alt && s.alt.some(x=>x!=null);
      const hasPace=s.pace && s.pace.some(x=>x!=null);
      const hasHr=s.hr && s.hr.some(x=>x!=null);
      // Zeitachse absichern (falls der Stream keine Zeit liefert → Sample-Index als Minuten-Ersatz)
      const labels=(s.t && s.t.length)?s.t:(s.hr||s.pace||s.alt||[]).map((_,i)=>i);
      // HF-Zonen laden (für Einfärbung + Legende)
      let ZB=null; try{ const stg=await get("/api/settings"); ZB=stg&&stg.hr_zones; }catch(e){}
      const ZCOL=["#3aa3ff","#34d27b","#ffd24a","#ff8c42","#ff5d5d"];
      const hrZone=v=>{ if(v==null||!ZB||!ZB.length) return 0;
        for(let i=0;i<ZB.length;i++){ const lo=ZB[i][0],hi=ZB[i][1]; if(v>=lo && (hi==null||v<=hi)) return i; }
        return v<ZB[0][0]?0:ZB.length-1; };
      // Toggles + Legende ZUERST rendern (erscheinen auch, falls das Chart scheitert)
      const tg=document.getElementById("dwOvToggles");
      if(tg) tg.innerHTML=`${hasHr?`<button id="ovb_hf" class="ovbtn on" onclick="ovToggle('hf')">HF</button>`:""}${hasPace?`<button id="ovb_pace" class="ovbtn" onclick="ovToggle('pace')">Pace</button>`:""}${hasAlt?`<button id="ovb_elev" class="ovbtn" onclick="ovToggle('elev')">Höhe</button>`:""}`;
      const lg=document.getElementById("dwZoneLegend");
      if(lg) lg.innerHTML=hasHr?ZCOL.map((c,i)=>`<span class="zlg"><span class="zdot" style="background:${c}"></span>Z${i+1}</span>`).join(""):"";
      const note=document.getElementById("dwStreamNote");
      const hrR=_rng(s.hr,5), paceR=_rng(s.pace,8), elevR=_rng(s.alt,3);
      const ds=[];
      if(hasHr) ds.push({label:"HF",data:s.hr,borderColor:"#ff5c5c",borderWidth:2,pointRadius:0,yAxisID:"yhr",tension:.2,spanGaps:true,
         segment:{borderColor:ctx=>ZCOL[hrZone(ctx.p1.parsed.y)]||"#ff5c5c"}});
      if(hasPace) ds.push({label:"Pace",data:s.pace,borderColor:"#34d27b",borderWidth:1.5,pointRadius:0,yAxisID:"ypace",tension:.2,spanGaps:true,hidden:hasHr});
      if(hasAlt) ds.push({label:"Höhe",data:s.alt,borderColor:"#7aa2ff",backgroundColor:"rgba(122,162,255,.12)",borderWidth:1,pointRadius:0,yAxisID:"yelev",fill:true,tension:.3,spanGaps:true,hidden:true});
      if(!ds.length){ if(note) note.textContent="Kein HF-/Pace-Stream in dieser Einheit gefunden."; }
      else {
        try{
          if(charts.dwov) charts.dwov.destroy();
          charts.dwov=new Chart(document.getElementById("dwOv"),{type:"line",data:{labels,datasets:ds},
            options:{interaction:{mode:"index",intersect:false},plugins:{legend:{display:false},
              tooltip:{callbacks:{label:c=>{const v=c.parsed.y; if(c.dataset.label==="Pace")return "Pace "+_mmss(v)+"/km"; if(c.dataset.label==="HF")return "HF "+Math.round(v)+" bpm · Z"+(hrZone(v)+1); return "Höhe "+Math.round(v)+" m";}}}},
              scales:{
                yhr:{display:hasHr,position:"left",min:hrR.min,max:hrR.max,title:{display:true,text:"HF (bpm)"}},
                ypace:{display:hasPace,position:"right",reverse:true,min:paceR.min,max:paceR.max,grid:{display:false},title:{display:true,text:"Pace (min/km)"},ticks:{callback:v=>_mmss(v)}},
                yelev:{display:false,min:elevR.min,max:(elevR.max!=null?elevR.max+((elevR.max-elevR.min)||10)*1.6:undefined)},
                x:{title:{display:true,text:(s.t&&s.t.length)?"min":"Verlauf"},ticks:{maxTicksLimit:10}}}}});
          if(note) note.textContent="";
        }catch(err){ if(note) note.textContent="Diagramm konnte nicht gezeichnet werden: "+(err&&err.message||err); }
      }
    } else {
      const n=document.getElementById("dwStreamNote"); if(n) n.textContent="Keine Stream-Daten (reine Garmin-Einheit / kein Strava-Match).";
    }
  }catch(e){}
}

// Overlay-Datenreihen im HF-Verlauf zu-/abschalten
function ovToggle(key){
  const ch=charts.dwov; if(!ch) return;
  const idx={hf:0,pace:1,elev:2}[key]; if(idx==null) return;
  const vis=ch.isDatasetVisible(idx);
  ch.setDatasetVisibility(idx,!vis); ch.update();
  const b=document.getElementById("ovb_"+key); if(b) b.classList.toggle("on",!vis);
}

// ── Erkenntnisse ──
async function loadInsights(){
  const items=await get("/api/insights");
  document.getElementById("insightList").innerHTML = items.map(i=>`
    <div class="goal"><div class="goal-head">
      <span class="prio ${i.status==='open'?'prio-A':'prio-C'}">${i.status==='open'?'!':'✓'}</span>
      <strong>${i.title}</strong>
      <span class="gtag">${i.context||''}</span>
      <span class="countdown">${(i.date||'').slice(0,10)}</span>
    </div>
    <div class="goal-meta">${i.observation||''}${i.suspected_cause?` · Vermutung: ${i.suspected_cause}`:''}</div>
    ${i.interpretation?`<div style="font-size:.82rem;color:var(--green);margin-top:6px">→ ${i.interpretation}</div>`:''}
    <div class="btnrow">
      <button class="btn btn-ghost" onclick='editInsight(${JSON.stringify(i)})'>Bearbeiten</button>
      ${i.status==='open'?`<button class="btn btn-ghost" onclick="markAnalyzed(${i.id})">Als analysiert markieren</button>`:''}
    </div></div>`).join("") || "<p style='color:var(--muted)'>Noch keine Erkenntnisse erfasst.</p>";
}
function editInsight(i){
  i=i||{}; const v=(k,d="")=>i[k]!=null?i[k]:d;
  const opt=(val,cur,t)=>`<option value="${val}" ${cur===val?'selected':''}>${t}</option>`;
  showModal(`<h3>${i.id?'Erkenntnis bearbeiten':'Neue Erkenntnis'}</h3>
    <label>Titel</label><input id="in_title" value="${v('title')}" placeholder="z.B. Burpees nach Vorbelastung">
    <label>Kontext</label><select id="in_ctx">${opt('training',v('context'),'Training')}${opt('race',v('context'),'Wettkampf')}${opt('general',v('context'),'Allgemein')}</select>
    <label>Datum</label><input id="in_date" type="date" value="${v('date').slice(0,10)}">
    <label>Beobachtung</label><textarea id="in_obs" rows="2" placeholder="Was ist passiert?">${v('observation')}</textarea>
    <label>Deine Vermutung</label><input id="in_cause" value="${v('suspected_cause')}" placeholder="z.B. Laktat/Vorermüdung">
    <div class="btnrow"><button class="btn btn-primary" onclick="saveInsight(${i.id||'null'})">Speichern</button>
      <button class="btn btn-ghost" onclick="closeModal()">Abbrechen</button></div>`);
}
async function saveInsight(id){
  const body={title:val("in_title"),context:val("in_ctx"),date:val("in_date"),observation:val("in_obs"),suspected_cause:val("in_cause")};
  if(id) await postJSON("/api/insights/"+id,"PATCH",body); else await postJSON("/api/insights","POST",body);
  closeModal(); loadInsights(); toast("Erkenntnis gespeichert");
}
async function markAnalyzed(id){ await postJSON("/api/insights/"+id,"PATCH",{status:"analyzed"}); loadInsights(); }

function kpi(val,lbl,color){ const st = color?`style="color:${color};-webkit-text-fill-color:${color};background:none"`:""; return `<div class="kpi"><div class="val" ${st}>${val??"–"}</div><div class="lbl">${lbl}</div></div>`; }

// ── Kontext-Erklärungen (ⓘ) ──
let _explain = null;
async function openInfo(topics){
  if(!_explain){ try{ _explain = await get("/api/explain"); }catch(e){ _explain={}; } }
  const list = topics.split(",").map(t=>t.trim()).filter(Boolean);
  const html = list.map(t=>{
    const e=_explain[t]; if(!e) return "";
    return `<div style="margin-bottom:14px"><div style="font-weight:600;margin-bottom:4px">${e.title}</div>
      <div style="font-size:.88rem;color:var(--muted);line-height:1.5">${e.text}</div></div>`;
  }).join("");
  showModal(`<h3>Was bedeutet das?</h3>${html||"<p style='color:var(--muted)'>Keine Erklärung verfügbar.</p>"}
    <div style="font-size:.74rem;color:var(--muted2);margin-top:6px">Details &amp; Quellen im Reiter „Wissen".</div>
    <div class="btnrow"><button class="btn btn-ghost" onclick="closeModal()">Schließen</button></div>`);
}
const infoBtn = topics => `<button class="infoi" onclick="openInfo('${topics}')" title="Erklärung">ⓘ</button>`;

// ── Locations dropdown (header) ──
