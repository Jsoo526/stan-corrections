"use strict";
const base = "https://raw.githubusercontent.com/Jsoo526/stan-corrections/data/";
const $ = id => document.getElementById(id);
const el = name => document.createElement(name);
const enc = new TextEncoder(), dec = new TextDecoder();
const digest = async bytes => Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",bytes)),b=>b.toString(16).padStart(2,"0")).join("");
const pathAt = slot => {
  const d = new Date(slot).toISOString();
  return "utc/"+d.slice(0,10).replaceAll("-","")+"/"+d.slice(11,13)+"/"+d.slice(14,16)+(d.slice(17,19)==="30"?"-30":"");
};
const validAge = utc => Date.now() >= utc && Date.now()-utc < 120000;
const interval = 30000;
let latest = -1, pending, timer, lastError="", current, saved, groups=[], rawTle, rawJson;
function note(msg) {
  $("note").hidden=!msg;
  $("note").textContent=msg;
}
function status(label,level) {
  $("led").className=level;
  $("state").textContent=label;
}
function refreshStatus(){
  const expired = current && !validAge(Date.parse(current.utc));
  $("json").disabled=!current||expired;
  $("orbit").disabled=!rawTle;
  if(expired){
    status("갱신 지연","warn");
    note("마지막 게시 후 120초가 지났습니다. 아래 보정값은 사용하지 마세요.");
  }else if(lastError){
    status("확인 지연","warn");
    note(lastError);
  }else if(!pending && current){
    status("최신","good");
    note("");
  }
}
function parseCorrection(bytes,slot) {
  const p=JSON.parse(dec.decode(bytes));
  const stamp=Date.parse(p.utc);
  const bounded=(x,lim)=>Number.isFinite(x)&&Math.abs(x)<=lim;
  if(!(stamp>=slot && stamp<slot+interval && validAge(stamp))||!bounded(p.phase_s,.5)||
     !p.sat||!Object.keys(p.sat).length||!Object.entries(p.sat).every(([id,v])=>
     /^[1-9]\d*$/.test(id)&&Array.isArray(v)&&v.length===4&&v.every(n=>bounded(n,5000))))
    throw Error("보정값 또는 게시 시각을 확인할 수 없습니다.");
  return p;
}
function showCorrections(p,bytes) {
  rawJson=bytes;
  current=p;
  $("when").textContent=p.utc.slice(0,19).replace("T"," ")+" UTC";
  $("when").dateTime=p.utc;
  $("json").disabled=false;
  const rows=[];
  for(const [id,v] of Object.entries(p.sat)){
    const tr=el("tr"),th=el("th");
    th.scope="row";
    th.innerHTML='<svg aria-hidden="true"><use href="#sat"/></svg>';
    th.append(id);
    tr.append(th);
    [p.phase_s,...v].forEach((n,i)=>{
      const td=el("td");
      td.textContent=n.toFixed(i===0?10:4);
      td.title=String(n);
      tr.append(td);
    });
    rows.push(tr);
  }
  $("rows").replaceChildren(...rows);
  $("catalog").setAttribute("aria-busy","true");
  $("orbit").disabled=true;
}
function drawCatalog(){
  const q=$("find").value.trim().toUpperCase();
  const chosen=groups.filter(g=>g.name.toUpperCase().includes(q)||g.id.includes(q));
  $("total").textContent=q?chosen.length+" / "+groups.length+"기":groups.length+"기";
  const nodes=chosen.map(g=>{
    const row=el("article"),name=el("b");
    name.textContent=g.name;
    row.append(name,g.one+"\n"+g.two);
    return row;
  });
  if(!nodes.length){
    const msg=el("div");
    msg.className="empty";
    msg.textContent="일치하는 위성이 없습니다.";
    nodes.push(msg);
  }
  $("catalog").replaceChildren(...nodes);
}
function showCatalog(bytes,hash) {
  if(saved!==hash||!groups.length){
    const lines=dec.decode(bytes).trimEnd().split(/\r?\n/);
    if(lines.length%3!==0) throw Error("TLE");
    const next=[];
    for(let i=0;i<lines.length;i+=3){
      const [name,one,two]=lines.slice(i,i+3);
      if(!one.startsWith("1 ")||!two.startsWith("2 ")||one.slice(2,7)!==two.slice(2,7)) throw Error("TLE");
      next.push({name:name.trim(),one,two,id:one.slice(2,7)});
    }
    groups=next;
    saved=hash;
    rawTle=bytes;
    drawCatalog();
  }
  $("catalog").removeAttribute("aria-busy");
  $("orbit").disabled=false;
}
async function get(path,range){
  const response=await fetch(base+path,{
    headers:range?{Range:"bytes="+range}:{},
    credentials:"omit",signal:AbortSignal.timeout(8500)
  });
  if(response.status===404) return null;
  if(!response.ok) throw Error("HTTP "+response.status);
  return {bytes:new Uint8Array(await response.arrayBuffer()),full:response.status===200};
}
async function updateTle(path){
  const first=await get(path,"0-66");
  if(!first) throw Error("TLE");
  const head=dec.decode(first.bytes.slice(0,67));
  if(!/^# [0-9a-f]{64}\n$/.test(head)) throw Error("TLE");
  const hash=head.slice(2,66);
  if(saved===hash&&rawTle) return showCatalog(rawTle,hash);
  rawTle=null;
  groups=[];
  $("total").textContent="";
  $("catalog").textContent="새 TLE를 받고 있습니다.";
  let bytes;
  try{
    const cached=localStorage.getItem("stan.tle");
    if(cached && cached.startsWith(head)){
      const data=enc.encode(cached.slice(67));
      if(await digest(data)===hash) bytes=data;
    }
  }catch{}
  if(!bytes){
    const full=first.full?first:await get(path,"67-");
    if(!full) throw Error("TLE");
    bytes=full.bytes.slice(full.full?67:0);
    if(await digest(bytes)!==hash) throw Error("TLE");
    try{localStorage.setItem("stan.tle",head+dec.decode(bytes));}catch{}
  }
  showCatalog(bytes,hash);
}
function schedule(again){
  clearTimeout(timer);
  const pos=Date.now()%interval;
  const delay=pos<20000?20000-pos:interval+20000-pos;
  timer=setTimeout(check,Math.max(delay,1000));
}
async function check(){
  if(pending) return;
  pending=true;
  $("sync").disabled=true;
  let candidate,miss=false;
  try{
    const now=Date.now();
    const minute=now-now%interval;
    const slot=now-minute<15000?minute-interval:minute;
    for(const t of [slot,slot-interval,slot-2*interval,slot-3*interval]){
      if(latest>=t) break;
      const name=pathAt(t);
      const file=await get(name+".json");
      if(!file){miss=true;continue;}
      const next=parseCorrection(file.bytes,t);
      if(latest>=Date.parse(next.utc)) break;
      candidate=next;
      showCorrections(next,file.bytes);
      await updateTle(name+".tle");
      latest=Date.parse(next.utc);
      if(!validAge(latest)) throw Error("Expired");
      lastError="";
      try{localStorage.setItem("stan.last",JSON.stringify({json:dec.decode(file.bytes),hash:saved}));}catch{}
      break;
    }
    if(!current) throw Error("No recent correction");
    if(latest>=slot) lastError="";
  }catch(e){
    miss=true;
    if(candidate){
      rawTle=null;
      groups=[];
      $("catalog").removeAttribute("aria-busy");
      $("catalog").textContent="일치하는 TLE를 확인하지 못했습니다.";
      $("total").textContent="";
      lastError="이번 보정값과 짝을 이루는 TLE를 확인할 때까지 적용을 보류하세요.";
    }else{
      lastError="최신 보정정보를 확인하지 못했습니다. 다음 갱신 때 다시 시도합니다.";
      if(!current){
        $("rows").querySelector("td").textContent="수신 대기 중";
        $("catalog").textContent="새 보정정보를 기다리고 있습니다.";
      }
    }
  }finally{
    pending=false;
    $("sync").disabled=false;
    refreshStatus();
    schedule(miss);
  }
}
function download(bytes,name){
  const link=el("a");
  link.download=name;
  link.href=URL.createObjectURL(new Blob([bytes],{type:"application/octet-stream"}));
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),3000);
}
$("sync").onclick=check;
$("find").oninput=()=>{if(groups.length) drawCatalog();};
$("json").onclick=()=>{
  if(current&&validAge(Date.parse(current.utc))) download(rawJson,"STAN_"+current.utc.replace(/[:-]/g,"")+".json");
  else refreshStatus();
};
$("orbit").onclick=()=>{if(rawTle) download(rawTle,"Iridium_"+saved.slice(0,12)+".tle");};
document.addEventListener("visibilitychange",()=>{if(!document.hidden) check();});
setInterval(refreshStatus,1000);
(async()=>{
  try{
    const savedPair=JSON.parse(localStorage.getItem("stan.last"));
    const stored=localStorage.getItem("stan.tle");
    const text=savedPair.json;
    const stamp=Date.parse(JSON.parse(text).utc);
    const bytes=enc.encode(text);
    const packet=parseCorrection(bytes,stamp-stamp%interval);
    const tle=enc.encode(stored.slice(67));
    if(await digest(tle)===savedPair.hash){
      showCorrections(packet,bytes);
      showCatalog(tle,savedPair.hash);
      latest=stamp;
    }
  }catch{}
  await check();
})();
