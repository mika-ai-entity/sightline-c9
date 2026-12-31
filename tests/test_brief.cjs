const test=require("node:test");
const assert=require("node:assert/strict");
const brief=require("../site/brief.js");
const transform={xMultiplier:1,yMultiplier:1,xScalarToAdd:0,yScalarToAdd:0};
function fixture(){
 return {
  rounds_observed:40,
  abilities:{
   trapwire:{casts:8,buckets:{buy:6,"0-20":2},players:{Alice:8},
    points:[[.2,.2,0,0,"buy"],[.2,.21,0,0,"buy"],[.2,.22,0,0,"buy"],[.21,.2,0,0,"buy"],[.22,.2,0,0,"buy"],[.2,.2,0,0,"buy"],[.8,.8,0,0,"0-20"],[.8,.81,0,0,"0-20"]]}
  },
  weapon_kills:{operator:{kills:2,lines:[[.5,.5,.6,.6,"0-20",1,"Bob"],[.5,.51,.6,.6,"0-20",0,"Bob"]]}}
 };
}
test("brief reports repeated positions and respects time filters",()=>{
 const ctx={group:fixture(),transform,callouts:[{name:"A Site",u:.2,v:.2}],side:"defender",bucket:"all"};
 const b=brief.build(ctx);
 assert.equal(b.cards[0].count,6);
 assert.equal(b.cards[0].mapped,8);
 assert.equal(b.cards[0].location,"A Site");
 assert.equal(b.cards[1].limited,true);
 const filtered=brief.build({...ctx,bucket:"0-20"});
 assert.equal(filtered.cards[0].count,2);
 assert.equal(filtered.cards[0].limited,true);
});
test("self-scout changes advice and empty data produces no cards",()=>{
 const ctx={group:fixture(),transform,callouts:[],side:"attacker",bucket:"all"};
 const opponent=brief.build(ctx),self=brief.build({...ctx,self:true});
 assert.notEqual(opponent.cards[0].action,self.cards[0].action);
 assert.deepEqual(brief.build({...ctx,group:null}).cards,[]);
 assert.deepEqual(brief.build({...ctx,bucket:"post-plant"}).cards,[]);
});

test("fewer than 20 observed rounds marks utility and Operator findings as limited",()=>{
 const g=fixture();
 g.weapon_kills.operator={kills:8,lines:Array.from({length:8},()=>[.5,.5,.6,.6,"0-20",0,null])};
 for(const rounds of [19,20]){
   g.rounds_observed=rounds;
   for(const self of [false,true]){
     const b=brief.build({group:g,transform,callouts:[],side:"defender",bucket:"all",self});
     assert.deepEqual([...new Set(b.cards.map(c=>c.kind))].sort(),["operator","utility"]);
     for(const c of b.cards){
       assert.equal(c.limited,rounds<20);
       if(rounds<20)assert.match(c.action,/too few observations/);
     }
   }
 }
});
