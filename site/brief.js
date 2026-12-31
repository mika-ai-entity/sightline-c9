/* Deterministic coaching brief. Utility positions are caster positions, not ability landing positions. */
(function (root) {
  "use strict";
  const SETUPS = new Set(["trapwire","alarmbot","turret","nanoswarm","trademark","arc-rose","shear","spycam","cyber-cage","razorvine","poison-cloud","toxic-screen","slow-orb"]);
  const FLASHES = new Set(["blindside","curveball","flashpoint","leer","guiding-light","dazzle","flash","paranoia","nearsight","fakeout","flashbang"]);
  const SMOKES = new Set(["dark-cover","sky-smoke","high-tide","nebula","cloudburst","cove","smoke-screen"]);
  const RECON = new Set(["prowler","recon-bolt","owl-drone","haunt","zero-point","seekers","hunter-fury","spycam","haunt"]);
  const TIMING = {buy:"before barrier drop","0-20":"in the first 20 seconds","20-40":"20–40 seconds into the round","40-60":"40–60 seconds into the round","60+":"after 60 seconds","post-plant":"after the spike is planted"};

  function pct(n, d) { return d ? Math.round(100 * n / d) : 0; }
  function top(values) {
    const c = new Map();
    for (const v of values) if (v != null && v !== "") c.set(v, (c.get(v) || 0) + 1);
    return [...c.entries()].sort((a,b) => b[1]-a[1] || String(a[0]).localeCompare(String(b[0])))[0] || null;
  }
  function label(s) { return s ? s.split("-").map(x => x ? x[0].toUpperCase()+x.slice(1) : x).join(" ") : ""; }
  function project(x,y,t) { return [y*t.xMultiplier+t.xScalarToAdd, x*t.yMultiplier+t.yScalarToAdd]; }
  function nearest(u,v,callouts) {
    let best=null, dist=Infinity;
    for (const c of callouts || []) {
      const d=Math.hypot(u-c.u,v-c.v);
      if(d<dist){dist=d;best=c;}
    }
    return best && dist <= 0.16 ? best.name : null;
  }
  // Find the densest fixed-radius neighbourhood. Grid hashing keeps this fast.
  function cluster(points, radius) {
    const valid=points.filter(p=>Number.isFinite(p.u)&&Number.isFinite(p.v)&&p.u>=0&&p.u<=1&&p.v>=0&&p.v<=1);
    const grid=new Map();
    for(const p of valid){
      const k=Math.floor(p.u/radius)+","+Math.floor(p.v/radius);
      if(!grid.has(k)) grid.set(k,[]);
      grid.get(k).push(p);
    }
    let best=[];
    // Sample candidate centres deterministically for very large groups.
    const stride=Math.max(1,Math.ceil(valid.length/180));
    for(let i=0;i<valid.length;i+=stride){
      const p=valid[i], gx=Math.floor(p.u/radius), gy=Math.floor(p.v/radius), found=[];
      for(let dx=-1;dx<=1;dx++) for(let dy=-1;dy<=1;dy++){
        for(const q of grid.get((gx+dx)+","+(gy+dy)) || []){
          if(Math.hypot(p.u-q.u,p.v-q.v)<=radius) found.push(q);
        }
      }
      if(found.length>best.length) best=found;
    }
    if(!best.length) return null;
    const u=best.reduce((s,p)=>s+p.u,0)/best.length;
    const v=best.reduce((s,p)=>s+p.v,0)/best.length;
    return {members:best,u,v,valid:valid.length};
  }
  function advice(kind, name, side, self, place, timing) {
    const where=place ? " near "+place : " in the marked area";
    if(kind==="operator"){
      if(self) return "Review these Operator angles in your next practice. Change the starting position or delay the peek so opponents cannot pre-aim the same line.";
      if(side==="defender") return "Before taking this area, consider using a flash or smoke and check the marked Operator angle from a second direction. Trade immediately if the first player falls.";
      return "Avoid giving this player an isolated early duel. Use utility to clear the marked angle and keep a teammate ready to trade.";
    }
    if(self){
      if(SETUPS.has(name)) return "Review whether opponents have learned this setup. In practice, try a different setup position and compare how often it still gets information.";
      return "Check whether this timing is too predictable. Practise an alternative cast position or delay this utility on some rounds.";
    }
    if(SETUPS.has(name)) return "Expect "+label(name)+" from a player"+where+". Check the routes out of this area for traps or utility, and use a safe clear or an alternate route.";
    if(FLASHES.has(name)) return "Watch for "+label(name)+" "+timing+". Keep players spaced and avoid swinging together into the same angle.";
    if(SMOKES.has(name)) return "Use this repeated smoke timing as a cue to prepare utility. Confirm the site before rotating, because a smoke can also be a fake.";
    if(RECON.has(name)) return "Expect "+label(name)+" "+timing+". Be ready to clear this utility or move off the angle before it reveals you.";
    return "Watch for "+label(name)+" "+timing+" from a player"+ (place ? " near "+place : " in the marked area") + ". Review a recent round before choosing a counter.";
  }
  function makeCard(kind,name,points,total,radius,ctx){
    const c=cluster(points,radius);
    if(!c) return null;
    const place=nearest(c.u,c.v,ctx.callouts);
    const time=top(c.members.map(p=>p.bucket));
    const player=top(c.members.map(p=>p.player));
    const timing=time ? (TIMING[time[0]] || time[0]) : "";
    const noun=kind==="operator" ? "mapped Operator kills" : "mapped casts";
    const limited=c.members.length<5 || ctx.rounds<20;
    const location=place ? "near "+place : "in the marked area";
    let evidence;
    if(kind==="operator"){
      const openings=c.members.filter(p=>p.opening).length;
      evidence=c.members.length+" of "+c.valid+" "+noun+" ("+pct(c.members.length,c.valid)+"%) came from "+(place ? "near "+place : "the marked area")+".";
      if(openings) evidence+=" "+openings+" of these "+(openings===1?"was an opening kill.":"were opening kills.");
    }else{
      evidence=c.members.length+" of "+c.valid+" "+noun+" ("+pct(c.members.length,c.valid)+"%) were cast "+(place ? "near "+place : "in the marked area")+".";
    }
    const details=[];
    if(time) details.push(time[1]+" of "+c.members.length+" occurred "+timing);
    if(player) details.push(player[0]+": "+player[1]+" of "+c.members.length);
    return {
      kind,name,title:kind==="operator"?"Operator position":label(name),
      location:place || "Marked area",u:c.u,v:c.v,radius,
      count:c.members.length,mapped:c.valid,total,dominantTime:time?time[0]:null,
      share:c.members.length/c.valid,
      evidence,details:details.join(" · "),limited,
      action:limited ? "Treat this as a lead only. There are too few observations to recommend a specific counter; review individual rounds first." :
        advice(kind,name,ctx.side,ctx.self,place,timing)
    };
  }
  function build(ctx){
    const g=ctx.group;
    if(!g || !ctx.transform) return {cards:[],rounds:g?g.rounds_observed:0};
    ctx = {...ctx, rounds: g.rounds_observed};
    const match=p=>!ctx.bucket || ctx.bucket==="all" || p[4]===ctx.bucket;
    const utility=[];
    for(const [name,a] of Object.entries(g.abilities || {})){
      const pts=a.points.filter(match).map(p=>{
        const [u,v]=project(p[0],p[1],ctx.transform);
        return {u,v,bucket:p[4],player:null};
      });
      if(pts.length<2) continue;
      const card=makeCard("utility",name,pts,ctx.bucket && ctx.bucket!=="all" ? (a.buckets[ctx.bucket]||0) : a.casts,0.065,ctx);
      if(!card) continue;
      // Player names are not stored on individual utility points. Only name a player
      // when that player accounts for every recorded cast of this ability.
      const players=Object.entries(a.players || {});
      if(players.length===1) card.details += (card.details?" · ":"")+"All recorded casts by "+players[0][0];
      card.preRound=card.dominantTime==="buy";
      const priority=SETUPS.has(name)?1.35:FLASHES.has(name)||RECON.has(name)?1.15:1;
      card.score=Math.log1p(card.count)*card.share*priority*(card.limited?0.35:1);
      utility.push(card);
    }
    utility.sort((a,b)=>b.score-a.score || a.name.localeCompare(b.name));
    const cards=utility.slice(0,2);

    // Prefer a mix of pre-round setups and utility used after the barrier drops.
    if(cards.length===2 && cards[0].preRound===cards[1].preRound){
      const other=utility.find(c=>c.preRound!==cards[0].preRound && !c.limited && c.location!==cards[0].location)
        || utility.find(c=>c.preRound!==cards[0].preRound && !c.limited);
      if(other){cards[1]=other;}
    }
    if(cards.length===2 && cards[0].location===cards[1].location){
      const other=utility.find(c=>c.location!==cards[0].location && !c.limited);
      if(other)cards[1]=other;
    }
    const op=(g.weapon_kills||{}).operator;
    if(op){
      const pts=op.lines.filter(match).map(l=>{
        const [u,v]=project(l[0],l[1],ctx.transform);
        return {u,v,bucket:l[4],opening:!!l[5],player:l[6]};
      });
      const card=makeCard("operator","operator",pts,ctx.bucket && ctx.bucket!=="all"?((op.buckets||{})[ctx.bucket]||0):op.kills,0.09,ctx);
      if(card){
        const valid=pts.filter(p=>Number.isFinite(p.u)&&Number.isFinite(p.v)&&p.u>=0&&p.u<=1&&p.v>=0&&p.v<=1);
        const time=top(valid.map(p=>p.bucket)), player=top(valid.map(p=>p.player));
        const timing=time?(TIMING[time[0]]||time[0]):"";
        card.details=[
          time?time[1]+" of "+valid.length+" mapped kills occurred "+timing:"",
          player?player[0]+": "+player[1]+" of "+valid.length+" mapped kills":""
        ].filter(Boolean).join(" · ");
        card.limited=valid.length<8 || ctx.rounds<20;
        card.action=card.limited
          ? "Treat this as a lead only. There are too few observations to recommend a specific counter; review individual rounds first."
          : advice("operator","operator",ctx.side,ctx.self,card.location==="Marked area"?null:card.location,timing);
        cards.push(card);
      }
    }
    for(const extra of utility){
      if(cards.length>=3) break;
      if(!cards.includes(extra)) cards.push(extra);
    }
    return {cards,rounds:g.rounds_observed};
  }
  const api={build,cluster,nearest,project,TIMING};
  if(typeof module!=="undefined" && module.exports) module.exports=api;
  else root.SightlineBrief=api;
})(typeof globalThis!=="undefined"?globalThis:this);
