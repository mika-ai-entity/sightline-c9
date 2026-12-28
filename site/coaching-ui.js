let syncMap=false;
let mapCallouts = {};
let coaching = {cards:[],rounds:0};
let coachingKey = "";
let selectedCard = -1;
let selfScout = false;
let previousOpponent = null;
let coachingLoading = false;

function setSelfMode(on) {
  selfScout = on;
  const el = document.getElementById("scoutMode");
  if (el) {
    const team = index && index.teams.find(t => t.team_id === state.team);
    el.value = on && team ? team.name : "opponent";
  }
}
function setCoachingLoading(on) {
  coachingLoading = on;
  document.getElementById("exportBrief").disabled = on || !coaching.cards.length;
  document.getElementById("copyBrief").disabled = on || !coaching.cards.length;
  if(on){
    document.getElementById("coachTitle").textContent="Loading coaching brief…";
    document.getElementById("coachCards").replaceChildren();
    document.getElementById("coachContext").textContent="";
  }
}
function initCoaching(){
  $("scoutMode").onchange=async()=>{
    const mode=$("scoutMode").value;
    if(mode==="opponent"){
      selfScout=false;
      if(previousOpponent) state.team=previousOpponent;
      previousOpponent=null;
    }else{
      const target=index.teams.find(t=>t.name===mode);
      if(!target){setSelfMode(selfScout);return;}
      if(!selfScout) previousOpponent=state.team;
      state.team=target.team_id;
      selfScout=true;
    }
    $("team").value=state.team;
    await onTeamChange();
  };
  for(const option of [...$("scoutMode").options]){
    if(option.value!=="opponent" && !index.teams.some(t=>t.name===option.value)) option.disabled=true;
  }
  $("exportBrief").onclick=()=>exportCoaching().catch(err=>{
    console.error(err);$("exportStatus").textContent="Could not download the brief. Try copying it as text.";
  });
  $("copyBrief").onclick=async()=>{
    try{
      await navigator.clipboard.writeText(coachingText());
      $("exportStatus").textContent="Brief copied.";
    }catch(err){
      const area=document.createElement("textarea");
      area.value=coachingText();area.setAttribute("readonly","");
      area.style.position="fixed";area.style.opacity="0";
      document.body.appendChild(area);area.select();
      const ok=document.execCommand("copy");area.remove();
      if(ok){$("exportStatus").textContent="Brief copied.";}
      else{
        $("exportStatus").textContent="Select and copy the text below.";
        const manual=document.createElement("textarea");
        manual.value=coachingText();manual.readOnly=true;manual.rows=10;
        manual.setAttribute("aria-label","Coaching brief text");
        manual.style.width="100%";
        $("exportStatus").appendChild(manual);manual.focus();manual.select();
      }
    }
  };
}
function coachingTitle(){
  const team=teamCache[state.team];
  return (selfScout?"Self-scout: ":"Scouting brief: ")+(team?team.name:"Team")+" · "+title(state.map)+" · "+(state.side==="attacker"?"Attack":"Defense");
}
function coachingContext(){
  const time=state.bucket==="all"?"All moments":bucketLabel(state.bucket);
  return coaching.rounds+" rounds observed · "+time+(selfScout?" · Review your own habits before opponents exploit them.":" · Repeated patterns across all abilities and Operator kills.");
}
function element(tag,cls,text){
  const e=document.createElement(tag);
  if(cls)e.className=cls;
  if(text!=null)e.textContent=text;
  return e;
}
function renderCoaching(){
  const g=group();
  const key=JSON.stringify([state.team,state.map,state.side,state.bucket,selfScout]);
  if(key!==coachingKey){
    coaching=SightlineBrief.build({group:g,transform:transforms[state.map],callouts:mapCallouts[state.map]||[],side:state.side,bucket:state.bucket,self:selfScout});
    coachingKey=key;selectedCard=-1;
    $("exportStatus").textContent="";
  }
  if(syncMap){
    syncMap=false;
    const first=coaching.cards[0];
    if(first){
      state.layer=first.kind;
      if(first.kind==="utility")state.ability=first.name;
      selectedCard=0;
      document.querySelectorAll("[data-layer]").forEach(x=>x.classList.toggle("on",x.dataset.layer===state.layer));
      refreshAbilities();
      queueMicrotask(()=>{if(!coachingLoading)draw();});
    }
  }
  $("coachTitle").textContent=coachingTitle();
  $("coachContext").textContent=coachingContext();
  const container=$("coachCards");container.replaceChildren();
  if(!coaching.cards.length){
    container.appendChild(element("p","sample",g?"Not enough mapped activity to create a brief for these filters. Try another round time or side.":"No data for this team, map and side. Choose another map or side."));
  }
  coaching.cards.forEach((c,i)=>{
    const card=element("article","coach-card"+(selectedCard===i?" selected":""));
    const h=element("h3");h.append(element("span","number",String(i+1)),document.createTextNode(c.title+" · "+c.location));
    card.append(h,element("p","",c.evidence),element("p","details",c.details));
    if(c.limited)card.append(element("p","details limited","Limited data"));
    card.append(element("p","suggestion",(selfScout?"Practice: ":"Consider: ")+c.action));
    const b=element("button","show","Show on map");b.type="button";
    b.onclick=()=>{
      selectedCard=i;state.layer=c.kind;
      if(c.kind==="utility")state.ability=c.name;
      document.querySelectorAll("[data-layer]").forEach(x=>x.classList.toggle("on",x.dataset.layer===state.layer));
      refreshAbilities();draw();
      document.querySelector(".stage").scrollIntoView({behavior:"smooth",block:"start"});
    };
    card.append(b);container.appendChild(card);
  });
  setCoachingLoading(coachingLoading);
  if(selectedCard>=0 && coaching.cards[selectedCard] && g){
    const c=coaching.cards[selectedCard];
    if(state.layer===c.kind && (c.kind==="operator" || state.ability===c.name)){
      const ctx=$("mapCanvas").getContext("2d");
      marker(ctx,c,selectedCard,0,0,900);
    }
  }
}
function marker(ctx,c,i,ox,oy,size){
  const x=ox+c.u*size,y=oy+c.v*size;
  ctx.save();
  ctx.strokeStyle="#f6c453";ctx.fillStyle="rgba(246,196,83,0.12)";ctx.lineWidth=3;
  ctx.beginPath();ctx.arc(x,y,c.radius*size,0,Math.PI*2);ctx.fill();ctx.stroke();
  ctx.fillStyle="#f6c453";ctx.strokeStyle="#090b0e";ctx.lineWidth=2;
  ctx.beginPath();ctx.arc(x,y,15,0,Math.PI*2);ctx.fill();ctx.stroke();
  ctx.fillStyle="#090b0e";ctx.font="bold 17px system-ui, sans-serif";ctx.textAlign="center";ctx.textBaseline="middle";
  ctx.fillText(String(i+1),x,y+1);ctx.restore();
}
function coachingText(){
  const out=[coachingTitle(),coachingContext(),""];
  coaching.cards.forEach((c,i)=>{
    out.push((i+1)+". "+c.title+" — "+c.location+(c.limited?" (limited data)":""),c.evidence,c.details,(selfScout?"Practice: ":"Consider: ")+c.action,"");
  });
  out.push("Historical GRID match data. Utility locations show where players cast abilities, not where abilities landed. Location names are approximate. Operator data includes successful kills only.");
  return out.join("\n");
}
async function exportCoaching(){
  if(coachingLoading || !coaching.cards.length)return;
  const snapshot={title:coachingTitle(),context:coachingContext(),cards:coaching.cards.slice(),group:group(),transform:transforms[state.map],map:state.map,bucket:state.bucket,self:selfScout};
  const img=loadImage(snapshot.map);
  if(!img.complete || !img.naturalWidth){
    await new Promise(resolve=>{img.addEventListener("load",resolve,{once:true});img.addEventListener("error",resolve,{once:true});});
  }
  const canvas=document.createElement("canvas");canvas.width=1600;canvas.height=1120;
  const ctx=canvas.getContext("2d");
  ctx.fillStyle="#0e1116";ctx.fillRect(0,0,1600,1120);
  ctx.fillStyle="#eef2f6";ctx.font="bold 36px system-ui,sans-serif";ctx.fillText(snapshot.title,40,60);
  ctx.fillStyle="#9aa7b5";ctx.font="20px system-ui,sans-serif";ctx.fillText(snapshot.context,40,96);
  const ox=30,oy=135,size=900;
  ctx.fillStyle="#090b0e";ctx.fillRect(ox,oy,size,size);
  if(img.complete&&img.naturalWidth)ctx.drawImage(img,ox,oy,size,size);
  const colors=["#4ea1ff","#ff8a70","#d6a5ff"];
  const match=p=>snapshot.bucket==="all"||p[4]===snapshot.bucket;
  snapshot.cards.forEach((c,i)=>{
    const pts=c.kind==="operator"?(snapshot.group.weapon_kills.operator?.lines||[]):(snapshot.group.abilities[c.name]?.points||[]);
    for(const p of pts.filter(match)){
      const [u,v]=uv(p[0],p[1],snapshot.transform);
      ctx.fillStyle=colors[i];ctx.strokeStyle=colors[i];
      if(c.kind==="operator"){
        const [u2,v2]=uv(p[2],p[3],snapshot.transform);
        ctx.globalAlpha=.65;ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(ox+u*size,oy+v*size);ctx.lineTo(ox+u2*size,oy+v2*size);ctx.stroke();ctx.globalAlpha=1;
      }
      ctx.beginPath();ctx.arc(ox+u*size,oy+v*size,3.5,0,Math.PI*2);ctx.fill();
    }
  });
  snapshot.cards.forEach((c,i)=>marker(ctx,c,i,ox,oy,size));
  function wrap(text,x,y,width,lineHeight){
    let line="";
    for(const word of String(text).split(/\s+/)){
      const next=line?line+" "+word:word;
      if(ctx.measureText(next).width>width && line){ctx.fillText(line,x,y);line=word;y+=lineHeight;}
      else line=next;
    }
    if(line){ctx.fillText(line,x,y);y+=lineHeight;}
    return y;
  }
  snapshot.cards.forEach((c,i)=>{
    const x=970,y=140+i*300,w=590;
    ctx.fillStyle="#171c24";ctx.fillRect(x-15,y,w+30,285);
    ctx.fillStyle=colors[i];ctx.font="bold 25px system-ui,sans-serif";
    let yy=wrap((i+1)+". "+c.title+" · "+c.location+(c.limited?" (limited data)":""),x,y+36,w,30);
    ctx.fillStyle="#eef2f6";ctx.font="20px system-ui,sans-serif";
    yy=wrap(c.evidence,x,yy+10,w,26);
    ctx.fillStyle="#9aa7b5";ctx.font="17px system-ui,sans-serif";
    yy=wrap(c.details,x,yy+5,w,22);
    ctx.fillStyle="#eef2f6";ctx.font="19px system-ui,sans-serif";
    wrap((snapshot.self?"Practice: ":"Consider: ")+c.action,x,yy+10,w,24);
  });
  ctx.fillStyle="#9aa7b5";ctx.font="17px system-ui,sans-serif";
  ctx.fillText("SightlineC9 · Historical GRID match data. Utility dots show caster positions, not landing positions. Location names are approximate.",40,1070);
  ctx.fillText("Operator lines show successful kills only. Suggestions are starting points for coaching review.",40,1096);
  const blob=await new Promise((resolve,reject)=>canvas.toBlob(b=>b?resolve(b):reject(new Error("Image export failed")),"image/png"));
  const url=URL.createObjectURL(blob);
  const link=document.createElement("a");link.href=url;
  link.download="sightline-"+snapshot.title.toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/^-|-$/g,"")+".png";
  document.body.appendChild(link);link.click();link.remove();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
  $("exportStatus").textContent="Brief downloaded as an image.";
}
