"use strict";
const $=id=>document.getElementById(id);
let incidents=[],busy=false;
const historyLabels=Object.freeze({failure_observed:"Failure observed",newer_attempt_succeeded:"Newer attempt succeeded (not repair attribution)",superseded_attempt:"Superseded attempt",unverified:"Unverified"});
function historyText(item){
 const label=Object.hasOwn(historyLabels,item.historical_observation)?historyLabels[item.historical_observation]:"Not recorded";
 return label+(Number.isInteger(item.historical_attempt)?" (attempt "+item.historical_attempt+")":"");
}
function render(){
 const rows=$("rows");rows.replaceChildren();
 const selected=$("repo").value,state=$("state").value;
 for(const item of incidents){
  if(selected&&selected!==item.repository||state&&state!==item.r_state)continue;
  const tr=document.createElement("tr");
  const first=document.createElement("td"),link=document.createElement("a");
  link.href="https://github.com/"+item.repository+"/actions/runs/"+encodeURIComponent(item.run_id);
  link.textContent=item.repository+" #"+item.run_id;link.target="_blank";link.rel="noopener noreferrer";first.append(link);
  if(item.replacement_evidence){
   const replacement=document.createElement("a"),e=item.replacement_evidence;
   replacement.href="https://github.com/"+item.repository+"/actions/runs/"+encodeURIComponent(e.replacement_run_id);
   replacement.textContent="Recorded successful replacement #"+e.replacement_run_id+" / attempt "+e.replacement_attempt+" (not repair attribution)";
   replacement.target="_blank";replacement.rel="noopener noreferrer";
   first.append(document.createElement("br"),replacement);
  }
  tr.append(first);
  for(const value of [item.head_sha.slice(0,12)+" / "+item.attempt,item.conclusion+" · historical CI: "+historyText(item),(item.s_state||"not queued")+" ("+(item.s_tries??0)+")",(item.r_state||"not queued")+" ("+(item.r_tries??0)+") · review: "+(item.review_state||"not inspected")+" · regression: "+(item.regression_state||"not verified")+(["blocked","stale"].includes(item.r_state)?" · decision: "+(item.decision_reason||"not recorded / unverified")+" · failure: "+(item.failure_classification||"not recorded / unverified"):""),item.received_at]){
   const td=document.createElement("td");td.textContent=value;tr.append(td);
  }rows.append(tr);
 }
 if(!rows.children.length){const tr=document.createElement("tr"),td=document.createElement("td");td.colSpan=6;td.textContent="No matching incidents";tr.append(td);rows.append(tr);}
}
async function refresh(){
 if(busy)return;busy=true;
 try{const response=await fetch("/api/incidents",{cache:"no-store",signal:AbortSignal.timeout(5000)});if(!response.ok)throw Error("unavailable");
 const data=await response.json();incidents=data.incidents;
 const select=$("repo"),saved=select.value;select.replaceChildren(new Option("All repositories",""));
 for(const repo of [...new Set(incidents.map(i=>i.repository))].sort())select.add(new Option(repo,repo));
 if([...select.options].some(o=>o.value===saved))select.value=saved;
 $("summary").textContent=incidents.length+" recent incidents | "+incidents.filter(i=>i.r_state==="recovered").length+" recovered | "+incidents.filter(i=>i.r_state==="uncertain").length+" uncertain";
 $("status").textContent="Updated "+new Date().toLocaleTimeString()+(data.truncated?" · Showing latest 200 only":"")+" · Read only";render();
 }catch(e){$("status").textContent="Data unavailable; displayed results may be stale.";}finally{busy=false;}
}
$("refresh").onclick=refresh;$("repo").onchange=render;$("state").onchange=render;
refresh();setInterval(refresh,15000);