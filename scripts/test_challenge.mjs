import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
const root=process.argv[2]||process.cwd();
const html=fs.readFileSync(path.join(root,'challenge.html'),'utf8');
const report=JSON.parse(fs.readFileSync(path.join(root,'challenge-weekly.json'),'utf8'));
const script=html.match(/<script>([\s\S]*?)<\/script>/)?.[1];
assert.ok(script,'Challenge script exists');
assert.ok(Number.isInteger(report.week)&&report.week>=0&&report.week<=26);
assert.match(report.updated,/^\d{4}-\d{2}-\d{2}$/);
assert.equal(typeof report.summary,'string');
assert.ok(Array.isArray(report.candidates)&&report.candidates.length<=3);
for(const c of report.candidates){for(const key of ['name','ticker','isin','price','entry','catalyst','risk','source','status'])assert.equal(typeof c[key],'string',key);assert.equal(new URL(c.source).protocol,'https:');}
class Element {
 constructor(tag='div'){this.tag=tag;this.children=[];this._text='';this.value='';this.style={};this.attributes={};}
 set textContent(v){this._text=String(v);this.children=[];}
 get textContent(){return this._text+this.children.map(c=>c.textContent).join('');}
 append(...nodes){this.children.push(...nodes);}
 replaceChildren(...nodes){this.children=nodes;this._text='';}
 setAttribute(k,v){this.attributes[k]=String(v);}
 get valueAsNumber(){return this.value===''?NaN:Number(this.value);}
 click(){this.clicked=true;}
}
const storage=new Map();
const ids=[...html.matchAll(/\bid="([^"]+)"/g)].map(x=>x[1]);
function initialize(data,now=new Date(Date.parse(report.updated)+86400000).toISOString(),fail=false,blocked=false){
 const els=Object.fromEntries(ids.map(id=>[id,new Element()]));
 const requested=[];
 const RealDate=Date;class Clock extends RealDate{constructor(...a){super(...(a.length?a:[now]));}static now(){return RealDate.parse(now);}}
 const ctx=vm.createContext({document:{getElementById:id=>els[id],createElement:tag=>new Element(tag)},localStorage:{getItem:k=>storage.get(k)||null,setItem:(k,v)=>{if(blocked)throw Error('Storage disabled');storage.set(k,v)}},Date:Clock,URL,Blob,confirm:()=>true,setTimeout:()=>{},fetch:async(url)=>{requested.push(url);return {ok:!fail,json:async()=>data};}});
 vm.runInContext(script,ctx);
 return {els,requested};
}
const tick=()=>new Promise(resolve=>setImmediate(resolve));
function submit(e,date,amount,note){e.date.value=date;e.amount.value=String(amount);e.note.value=note;e.journal.onsubmit({preventDefault(){}});}
const first=initialize(report);await tick();const e=first.els;
assert.deepEqual(first.requested,['challenge-weekly.json'],'Only public report is requested');
assert.equal(e.value.textContent,'—','No invented initial actual balance');
assert.equal(e.candidates.children.length,report.candidates.length);
submit(e,'2027-01-05',70,'<b>private test</b>');assert.match(e.warning.textContent,/Pausengrenze/);assert.match(e.change.textContent,/-30,00/);assert.match(e.history.textContent,/<b>private test<\/b>/);
assert.equal(storage.size,1);assert.deepEqual(first.requested,['challenge-weekly.json'],'No journal uploads');
const second=initialize(report);await tick();assert.match(second.els.history.textContent,/private test/);
submit(second.els,'2027-01-05',112.5,'corrected');assert.match(second.els.value.textContent,/112,50/);assert.match(second.els.change.textContent,/\+12,50/);
assert.equal(JSON.parse(storage.values().next().value).length,1,'Same date replaces entry');
const row=second.els.history.children[0].children[1].children[0];row.children[3].children[0].onclick();assert.equal(second.els.value.textContent,'—');
const stale=initialize({...report,updated:'2026-12-29'},'2027-01-12T12:00:00Z');await tick();assert.match(stale.els.reportFreshness.textContent,/älter als sieben Tage/);
const empty=initialize({...report,candidates:[]});await tick();assert.match(empty.els.candidates.textContent,/Abwarten/);
const unavailable=initialize(report,'2027-01-05T12:00:00Z',true);await tick();assert.match(unavailable.els.reportDate.textContent,/Kein aktueller Wochenbericht/);
const blocked=initialize(report,'2027-01-05T12:00:00Z',false,true);await tick();submit(blocked.els,'2027-01-05',99,'test');assert.match(blocked.els.notice.textContent,/Speichern nicht möglich/);assert.equal(blocked.els.value.textContent,'—');
if(fs.existsSync(path.join(root,'index.html'))){const index=fs.readFileSync(path.join(root,'index.html'),'utf8');assert.ok(index.includes("window.location.href='challenge.html'"),'Home links to challenge');}
if(fs.existsSync(path.join(root,'.github/workflows/news.yml'))){const deploy=fs.readFileSync(path.join(root,'.github/workflows/news.yml'),'utf8');const copy=deploy.split('\n').find(l=>l.includes('cp insider-dashboard.json'));assert.ok(copy?.includes('challenge.html')&&copy?.includes('challenge-weekly.json'),'Pages copies both challenge assets');}
console.log('PASS: report schema, source rendering, no fabricated balance, save/reload/replace/delete, pause, stale/empty/error reports, storage error, local-only journal, navigation/deployment contracts when available.');