// Isolated JavaScript logic and DOM contract checks. No real host access.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const html=require('node:child_process').execFileSync('python3',['-c',"import ast, pathlib, sys; t=ast.parse(pathlib.Path(sys.argv[1]).read_text()); print(next(ast.literal_eval(n.value) for n in t.body if isinstance(n,ast.Assign) and any(isinstance(x,ast.Name) and x.id=='HTML' for x in n.targets)))",__dirname+'/../runtime/gns3-health-web.py'],{encoding:'utf8'});
const s=html.slice(html.indexOf('// Native Lab Manager notification preferences'),html.indexOf('const graphResources='));
class E {
 constructor(tag='div',text='',cls=''){this.tag=tag;this.textContent=text;this.className=cls;this.dataset={};this.children=[];this.hidden=false;this.classList={toggle:()=>{}};this.parent=null;this.value='15';}
 append(...items){for(const i of items){this.children.push(i);i.parent=this}}
 setAttribute(k,v){this[k]=v}
 remove(){if(this.parent)this.parent.children=this.parent.children.filter(x=>x!==this)}
 replaceWith(n){let i=this.parent.children.indexOf(this);n.parent=this.parent;this.parent.children[i]=n}
 focus(){}
}
let store=new Map(),now=1000000000,documentMap=new Map(),stale=false,notifications=[];
class FakeDate extends Date{static now(){return now}}
const get=id=>{if(!documentMap.has(id))documentMap.set(id,new E());return documentMap.get(id)}
function instance(){
 documentMap=new Map();
 return vm.createContext({console,Date:FakeDate,Map,Set,Number,String,Object,Array,JSON,Math,localStorage:{getItem:k=>store.get(k)||null,setItem:(k,v)=>store.set(k,v)},window:{addEventListener:()=>{}},$:get,el:(...a)=>new E(...a),isStale:()=>stale,lastGoodSample:now,seconds:()=>5,configStatus:d=>d.fixtureConfig||[],Notification:class {static permission='granted';static async requestPermission(){return 'granted'}constructor(title,opts){notifications.push({title,...opts})}}});
}
let context=instance(),run=(code)=>vm.runInContext(code,context);
run(s);
function fixture(){
 const rows=[];
 for(const [g,totals] of Object.entries({'GNS3 limit':{CPU:4,RAM:10,SWAP:2,Storage:15},'Whole laptop':{CPU:12,RAM:30,SWAP:8,Storage:65}}))for(const [resource,total] of Object.entries(totals))rows.push({group:g,resource,total,used:total*.1,free:total*.9});
 return {rows,report:'Memory events: high 0; max 0; oom 0; oom_kill 0; oom_group_kill 0\nThrottled periods during sample: 0',temperatures:'Tctl: +54.0°C',warnings:[],storage_recovery_pending:false,management:{server:'inactive',gui:'inactive',slice:'inactive'}};
}
const mutate=(d,g,k,p)=>{const r=d.rows.find(r=>r.group===g&&r.resource===k);r.used=r.total*p/100;r.free=r.total-r.used};
function sample(d){context.fixture=JSON.parse(JSON.stringify(d));run('sampleAlerts(fixture);paintAlerts(isStale())')}
const cat=(name)=>run('alertCards.get('+JSON.stringify(name)+').card.dataset.level');
const alert=id=>run('activeAlerts.get('+JSON.stringify(id)+')');
const suppress=id=>run('suppression(activeAlerts.get('+JSON.stringify(id)+'))');
const action=(id,act,min)=>run('changeAlertPref('+JSON.stringify(id)+','+JSON.stringify(act)+','+(min||15)+')');
function reset(){run("$('alert-reset').onclick()");sample(fixture())}
sample(fixture());assert.equal(run('activeAlerts.size'),0);assert.equal(run('alertCards.size'),8);
for(const [k,c,w] of [['CPU','cpu',85],['RAM','ram',85],['SWAP','swap',80],['Storage','disk',85]]){
 for(const [p,status] of [[w-.01,'normal'],[w,'warning'],[95,'critical']]){
  let d=fixture();mutate(d,'GNS3 limit',k,p);sample(d);assert.equal(cat(c),status,k+' '+p)
 }
 if(k!=='Storage'){let d=fixture();mutate(d,'Whole laptop',k,96);sample(d);assert.equal(cat(c),'critical')}
}
console.log('[PASS] CPU, RAM, swap and GNS3 storage thresholds; host and GNS3 groups');
for(const [free,status] of [[10,'normal'],[9.9,'warning'],[5,'warning'],[4.9,'critical']]){
 let d=fixture();d.rows.find(r=>r.group==='Whole laptop'&&r.resource==='Storage').free=free;sample(d);assert.equal(cat('hostdisk'),status);
}
for(const [t,status] of [[74.9,'normal'],[75,'warning'],[85,'critical']]){let d=fixture();d.temperatures='Tctl: +'+t+'°C';sample(d);assert.equal(cat('temp'),status)}
console.log('[PASS] Ubuntu free storage and CPU temperature thresholds');
let d=fixture();d.management.server='activating';sample(d);assert.equal(cat('lifecycle'),'normal');
run("serviceTransitions.get('server').since=Date.now()-61000");sample(d);assert.equal(cat('lifecycle'),'warning');
d.management.server='failed';sample(d);assert.equal(cat('lifecycle'),'critical');sample(fixture());assert.equal(cat('lifecycle'),'normal');
run("recordManagerOutcome('ram',{ok:false,status:409})");assert.equal(cat('operations'),'warning');
run("recordManagerOutcome('ram',{ok:false,status:500})");assert.equal(cat('operations'),'critical');
run("recordManagerOutcome('ram',{ok:true,status:200})");assert.equal(cat('operations'),'normal');
d=fixture();d.storage_recovery_pending=true;sample(d);assert.equal(cat('operations'),'critical');
d=fixture();d.management.server='active';d.management.slice='active';d.fixtureConfig=[{label:'RAM',status:'pending'}];sample(d);assert.equal(cat('operations'),'warning');
sample(fixture());console.log('[PASS] Lifecycle / management severity, intentional stop, verification and storage recovery');
d=fixture();d.report=d.report.replace('sample: 0','sample: 2').replace('oom 0','oom 1');sample(d);assert.equal(cat('cpu'),'warning');assert.equal(cat('ram'),'critical');
d=fixture();d.warnings=['GNS3 dedicated storage not mounted'];d.rows.find(r=>r.group==='GNS3 limit'&&r.resource==='Storage').total=null;sample(d);assert.equal(cat('disk'),'critical');
console.log('[PASS] Existing throttling and OOM checks; missing mount');
reset();d=fixture();mutate(d,'GNS3 limit','CPU',87);sample(d);
action('GNS3CPU','dismiss');assert.match(suppress('GNS3CPU'),/^Dismissed/);assert.equal(cat('cpu'),'warning');assert.match(get('alert-toggle').textContent,/\(0\)/);
sample(fixture());sample(d);assert.equal(suppress('GNS3CPU'),'');
action('GNS3CPU','mute');assert.match(suppress('GNS3CPU'),/^Warning notifications disabled/);sample(fixture());sample(d);assert.match(suppress('GNS3CPU'),/^Warning notifications disabled/);
context=instance();run(s);sample(d);assert.match(suppress('GNS3CPU'),/^Warning notifications disabled/);
let critical=fixture();mutate(critical,'GNS3 limit','CPU',97);sample(critical);assert.equal(suppress('GNS3CPU'),'');assert.equal(cat('cpu'),'critical');
action('GNS3CPU','mute');assert.equal(suppress('GNS3CPU'),'');action('GNS3CPU','snooze',1440);assert.equal(suppress('GNS3CPU'),'');action('GNS3CPU','snooze',15);assert.match(suppress('GNS3CPU'),/^Snoozed/);now+=900001;run('paintAlerts(false)');assert.equal(suppress('GNS3CPU'),'');
reset();sample(d);action('GNS3CPU','snooze',30);assert.match(suppress('GNS3CPU'),/^Snoozed/);
context=instance();run(s);sample(d);assert.match(suppress('GNS3CPU'),/^Snoozed/);action('GNS3CPU','enable');assert.equal(suppress('GNS3CPU'),'');
reset();sample(d);action('GNS3CPU','snooze',30);sample(critical);assert.equal(suppress('GNS3CPU'),'');sample(d);assert.equal(suppress('GNS3CPU'),'');
console.log('[PASS] Dismiss recurrence; warning mute persistence; snooze persistence / expiry; critical escalation; reset');
d=fixture();d.temperatures='';sample(d);assert.equal(cat('temp'),'unavailable');stale=true;run('paintAlerts(true)');assert.equal(run("[...alertCards.values()].filter(c=>c.card.dataset.level==='unavailable').length"),8);stale=false;sample(fixture());
run('desktopEnabled=true;lastNotified.clear()');sample(critical);let count=notifications.length;assert(count>0);sample(critical);assert.equal(notifications.length,count);action('GNS3CPU','dismiss');sample(fixture());sample(critical);assert.equal(notifications.length,count+1);
console.log('[PASS] Stale/unavailable state; desktop notification deduplication and recurrence');

// Verify the actual control grouping and handlers using the isolated DOM.
// The select belongs to the snooze group, not the immediate action buttons.
reset();sample(d=fixture());mutate(d,'GNS3 limit','CPU',87);sample(d);
const node=()=>run("alertCards.get('cpu').detailNodes.get('GNS3CPU').root");
const actions=()=>node().children.find(e=>e.className==='manager-alert-actions');
const immediate=()=>actions().children.find(e=>e.className==='manager-alert-immediate');
const snooze=()=>actions().children.find(e=>e.className==='manager-alert-snooze');
assert.deepEqual(immediate().children.map(e=>e.textContent),['Dismiss',"Don't notify again"]);
assert.equal(snooze().children[0].textContent,'Snooze for');
assert.equal(snooze().children[0].children[0].tag,'select');
const duration=()=>snooze().children[0].children[0];
duration().value='60';
immediate().children[0].onclick();
assert.match(suppress('GNS3CPU'),/^Dismissed/);
assert.equal(run("alertPrefs.snoozes.GNS3CPU"),undefined);
sample(fixture());sample(d);
duration().value='60';
snooze().children[1].onclick();
assert.equal(run("alertPrefs.snoozes.GNS3CPU.until-Date.now()"),3600000);
reset();sample(critical);
assert.equal(immediate().children.length,1);
assert.equal(duration().children.length,1);
assert.equal(duration().children[0].value,15);
console.log('[PASS] Duration belongs only to Snooze; Dismiss ignores selection; critical duration limit retained');

// Seven-page navigation regression, using only fictional DOM nodes.
{
 const keys=['overview','management','resources','storage','activity','diagnostics','settings-page'];
 const actual=[...html.matchAll(/<button class="noc-nav" data-page="([^"]+)"/g)].map(m=>m[1]);
 assert.deepEqual(actual,keys);
 assert.ok(!html.includes('id="page-backup"'));
 const nav=html.slice(html.indexOf('function showPage(key){'),html.indexOf("document.querySelectorAll('[data-page]').forEach(b=>{\n b.onclick",html.indexOf('function showPage(key){')));
 const nodes=keys.map(k=>({id:'page-'+k,hidden:true,querySelector:()=>({textContent:k})}));
 const navs=keys.map(k=>({dataset:{page:k},setAttribute(a,v){this[a]=v},removeAttribute(a){delete this[a]}}));
 const current={},sessionStorage={setItem(k,v){this[k]=v}};
 const lookup=id=>id==='current-page'?current:nodes.find(n=>n.id===id);
 const document={getElementById:lookup,querySelectorAll:s=>s==='.noc-page'?nodes:navs};
 const ctx=vm.createContext({assert,keys,nodes,navs,current,sessionStorage,$:lookup,document,window:{scrollTo(){}},history:[],th:[]});
 vm.runInContext(nav+";showPage('backup');assert.equal(sessionStorage['gns3-page'],'overview');for(const key of keys){showPage(key);assert.equal(current.textContent,key);assert.equal(nodes.filter(n=>!n.hidden).length,1);assert.equal(navs.filter(n=>n['aria-current']==='page').length,1);}",ctx);
 console.log('[PASS] Seven navigation links and removed Backup page fallback');
}
