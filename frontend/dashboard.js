async function loadLocations(){
  try{
    const locs = await get("/api/locations");
    const def = locs.find(l=>l.is_default) || locs[0];
    curLocation = curLocation || (def && def.name);
    document.getElementById("locSelect").innerHTML =
      locs.map(l=>`<option ${l.name===curLocation?"selected":""}>${l.name}</option>`).join("");
  }catch(e){}
}
document.addEventListener("change",e=>{ if(e.target.id==="locSelect") curLocation=e.target.value; });

// ── Charts (eigenes Design: Flächenverläufe, runde Balken, zarte Gitter) ──
function cgrad(id, hex){ const cv=document.getElementById(id); const ctx=cv.getContext("2d");
  const g=ctx.createLinearGradient(0,0,0,cv.clientHeight||240); g.addColorStop(0,hex+"59"); g.addColorStop(1,hex+"00"); return g; }
function chartBase(){ return {
  responsive:true, maintainAspectRatio:false, interaction:{intersect:false,mode:"index"},
  plugins:{legend:{position:"bottom",labels:{boxWidth:8,boxHeight:8,usePointStyle:true,pointStyle:"rectRounded",
    font:{size:10,family:"'JetBrains Mono',monospace"},color:"rgba(210,230,216,.6)",padding:14}},
    tooltip:{backgroundColor:"#11160f",borderColor:"rgba(120,210,150,.25)",borderWidth:1,titleFont:{family:"'JetBrains Mono',monospace"},bodyFont:{family:"'JetBrains Mono',monospace"},padding:10}},
  scales:{ x:{grid:{display:false},border:{display:false},ticks:{maxTicksLimit:10,font:{size:10}}},
           y:{grid:{color:"rgba(255,255,255,.04)"},border:{display:false},ticks:{font:{size:10}}} }
}; }
function setRange(d){ chartRange=d; document.querySelectorAll("#rangeSeg button").forEach(b=>b.classList.toggle("on", b.textContent===d+"T")); loadFitness(); }
async function loadFitness(){
  const fitness = await get(`/api/fitness?days=${chartRange}`);
  if(charts.fit) charts.fit.destroy();
  const o=chartBase(); o.scales.y1={position:"right",grid:{display:false},border:{display:false},ticks:{font:{size:10}}};
  charts.fit = new Chart(document.getElementById("fitnessChart"),{
    data:{ labels:fitness.map(d=>fmtDate(d.date)), datasets:[
      {type:"bar",label:"Tageslast",data:fitness.map(d=>d.load),backgroundColor:"rgba(124,196,255,.22)",borderRadius:3,borderSkipped:false,yAxisID:"y1",order:3,barPercentage:1,categoryPercentage:.9},
      {type:"line",label:"CTL · Fitness",data:fitness.map(d=>d.ctl),borderColor:"#5cf0a0",borderWidth:3,pointRadius:0,tension:.35,fill:true,backgroundColor:cgrad("fitnessChart","#34d27b"),order:1},
      {type:"line",label:"ATL · Ermüdung",data:fitness.map(d=>d.atl),borderColor:"#7cc4ff",borderWidth:1.5,pointRadius:0,tension:.35,borderDash:[4,3],order:1},
      {type:"line",label:"TSB · Form",data:fitness.map(d=>d.tsb),borderColor:"#eaf2ec",borderWidth:1.5,pointRadius:0,tension:.35,fill:{target:"origin",above:"rgba(48,209,88,.05)",below:"rgba(255,92,92,.06)"},order:2},
    ]},
    options:o
  });
}

// ── Saison-Bogen: Fitness-Verlauf + Weg zum Wettkampf ──
async function loadSeasonArc(){
  const box=document.getElementById("seasonArc"); if(!box) return;
  let fit=[], goals=[];
  try{ fit=await get("/api/fitness?days=180"); }catch(e){}
  try{ goals=await get("/api/goals"); }catch(e){}
  fit=(fit||[]).filter(d=>d.ctl!=null);
  if(fit.length<2){ box.innerHTML="<p style='color:var(--muted)'>Noch zu wenig Daten für den Saison-Bogen — importiere ein paar Wochen.</p>"; return; }
  const W=1000,H=150,padL=12,padB=28,padT=14;
  const ms=s=>new Date(s).getTime();
  const t0=ms(fit[0].date), tNow=ms(fit[fit.length-1].date);
  const races=(goals||[]).filter(g=>g.priority==="A"&&g.target_date&&g.days_left!=null&&g.days_left>=0)
                         .sort((a,b)=>a.days_left-b.days_left).slice(0,2);
  const tEnd=Math.max(tNow, ...races.map(g=>ms(g.target_date)), tNow);
  const padR=races.length?150:14;
  const xs=t=>padL+(tEnd>t0?(t-t0)/(tEnd-t0):0)*(W-padL-padR);
  const maxC=Math.max(...fit.map(d=>d.ctl),1)*1.15;
  const ys=v=>H-padB-(v/maxC)*(H-padB-padT);
  const pts=fit.map(d=>`${xs(ms(d.date)).toFixed(1)},${ys(d.ctl).toFixed(1)}`);
  const line=pts.join(" ");
  const area=`${padL},${H-padB} ${line} ${xs(tNow).toFixed(1)},${H-padB}`;
  const nowX=xs(tNow), nowY=ys(fit[fit.length-1].ctl);
  let proj="", flags="";
  races.forEach((g,i)=>{
    const rx=xs(ms(g.target_date)), ry=padT+10+i*8;
    proj+=`<path d="M${nowX.toFixed(1)},${nowY.toFixed(1)} C ${(nowX+(rx-nowX)*0.5).toFixed(1)},${nowY.toFixed(1)} ${(nowX+(rx-nowX)*0.5).toFixed(1)},${ry.toFixed(1)} ${rx.toFixed(1)},${ry.toFixed(1)}" fill="none" stroke="#7cc4ff" stroke-width="1.5" stroke-dasharray="4 4" opacity=".7"/>`;
    flags+=`<line x1="${rx.toFixed(1)}" y1="${ry.toFixed(1)}" x2="${rx.toFixed(1)}" y2="${H-padB}" stroke="rgba(255,255,255,.12)" stroke-width="1"/>
      <circle cx="${rx.toFixed(1)}" cy="${ry.toFixed(1)}" r="4" fill="#5cf0a0"/>
      <text x="${(rx+8).toFixed(1)}" y="${(ry+4).toFixed(1)}" fill="var(--text)" style="font:600 .72rem var(--font-sans)">${g.title}</text>
      <text x="${(rx+8).toFixed(1)}" y="${(ry+18).toFixed(1)}" fill="var(--muted)" style="font:.66rem var(--font-mono)">in ${g.days_left} Tagen</text>`;
  });
  box.innerHTML=`<svg viewBox="0 0 ${W} ${H}" width="100%" preserveAspectRatio="none" style="display:block">
    <defs><linearGradient id="arcg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#34d27b" stop-opacity=".35"/><stop offset="1" stop-color="#34d27b" stop-opacity="0"/></linearGradient></defs>
    <polygon points="${area}" fill="url(#arcg)"/>
    <polyline points="${line}" fill="none" stroke="#5cf0a0" stroke-width="2.5" stroke-linejoin="round"/>
    ${proj}${flags}
    <circle cx="${nowX.toFixed(1)}" cy="${nowY.toFixed(1)}" r="4.5" fill="#eaf2ec"/>
    <text x="${nowX.toFixed(1)}" y="${(H-10)}" text-anchor="middle" fill="var(--muted)" style="font:.62rem var(--font-mono)">HEUTE · CTL ${Math.round(fit[fit.length-1].ctl)}</text>
  </svg>`;
}

async function loadWeekly(offset){
  document.getElementById("wr0").classList.toggle("on",offset===0);
  document.getElementById("wr1").classList.toggle("on",offset===1);
  const r = await get(`/api/weekly-report?offset=${offset}`);
  const t = r.totals, p = r.prev_totals;
  const delta=(a,b)=>{ if(!b) return ""; const d=Math.round((a/b-1)*100); return `<span class="wr-delta ${d>=0?'up':'down'}">${d>=0?'+':''}${d}%</span>`; };
  let html = `<div class="kpis">
    ${kpi(t.sessions,"Einheiten")}${kpi(t.hours+" h","Dauer")}${kpi(t.km+" km","Distanz")}${kpi(Math.round(t.load),"Last")}</div>
    <div style="font-size:.78rem;color:var(--muted);margin-top:8px">vs. Vorwoche: Dauer ${delta(t.hours,p.hours)} · km ${delta(t.km,p.km)} · Last ${delta(t.load,p.load)}</div>`;
  const sports = Object.entries(r.by_sport||{});
  if(sports.length) html += `<div style="margin-top:12px;font-size:.84rem">` +
    sports.map(([s,v])=>`<div class="plan-item"><span class="grow"><strong>${s}</strong></span><span style="color:var(--muted)">${v.n}× · ${v.hours}h · ${v.km}km · Last ${Math.round(v.load)}</span></div>`).join("") + `</div>`;
  if(r.run_analyses && r.run_analyses.length) html += `<div style="margin-top:10px;font-size:.8rem;color:var(--muted)">Lauf-Decoupling: ` +
    r.run_analyses.map(a=>`${fmtDate(a.date)}: ${a.decoupling_pct}%`).join(" · ") + `</div>`;
  document.getElementById("weeklyReport").innerHTML = html;
}

// ── Settings ──
