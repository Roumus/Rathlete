const API = "";
const fmtDate = d => new Date(d).toLocaleDateString("de-DE",{day:"2-digit",month:"2-digit"});
const fmtMD = s => { const m=String(s).match(/(\d{4})-(\d{2})-(\d{2})/); return m?`${m[3]}.${m[2]}`:s; };  // ISO → TT.MM
const iso = dt => `${dt.getFullYear()}-${String(dt.getMonth()+1).padStart(2,"0")}-${String(dt.getDate()).padStart(2,"0")}`;  // LOKALES Datum (kein UTC-Shift)
let chartRange = 90, charts = {}, kbLoaded = false, curLocation = null;

async function get(path){
  const ctrl=new AbortController(); const to=setTimeout(()=>ctrl.abort(), 15000);
  try{ const r = await fetch(API+path,{signal:ctrl.signal}); if(!r.ok) throw new Error(path+" ("+r.status+")"); return r.json(); }
  finally{ clearTimeout(to); }
}
async function postJSON(path, method, body){
  const r = await fetch(API+path,{method,headers:{"Content-Type":"application/json"},body:body?JSON.stringify(body):undefined});
  return r.json().catch(()=>({}));
}
function toast(msg){ const t=document.getElementById("toast"); t.textContent=msg; t.classList.add("show"); setTimeout(()=>t.classList.remove("show"),2200); }

window.showTab = (name) => {
  document.querySelectorAll(".tabpane").forEach(p=>p.classList.remove("active"));
  document.getElementById("tab-"+name).classList.add("active");
  document.querySelectorAll(".rail a").forEach(a=>a.classList.toggle("on", a.dataset.tab===name));
  try{ document.querySelector(".wrap").scrollTo?.(0,0); window.scrollTo(0,0); }catch(e){}
  if(name==="knowledge" && !kbLoaded){ kbLoaded=true; loadKnowledge(); }
  if(name==="calendar") renderCalendar();
  if(name==="equipment") loadEquipment();
  if(name==="insights"){ loadInsights(); loadInjuries(); }
  if(name==="performance"){ loadPerformance(); loadPredict(); loadEfficiency(); loadTests(); loadHyrox(); }
  if(name==="strength") loadStrength();
  if(name==="settings"){ loadSettings(); loadPrefs(); loadGoalsManage(); loadEnv(); loadDbInfo(); }
};

// ── Zugangsdaten (.env) ──
