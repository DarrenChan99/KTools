// Parts Library search check: node tools/check_search.cjs. Typed the way students type; the wanted part must come first.
const fs=require('fs'),vm=require('vm'),path=require('path'),dir=path.join(__dirname,'../resources/parts_panel/');
const box={Math,Object,String,console};vm.createContext(box);for(const f of['catalog.js','search.js'])vm.runInContext(fs.readFileSync(dir+f,'utf8'),box);
const t0=performance.now(),fams=box.index(box.PARTS),built=performance.now()-t0;
const T=[['u channel','U-Channel'],['uchannel 5 hole','U-Channel.*5 Hole'],['1120','1120'],['1120-0005-0144','5 Hole, 144'],['144mm channel','Channel.*144mm'],['channle','Channel'],
['sonic hub 8mm rex','Sonic Hub.*8mm REX'],['312 rpm motor','312 RPM'],['312','312 RPM'],['yellowjacket 312','312 RPM'],['yj 435','435 RPM'],['19.2:1','19.2:1'],
['mecanum','Mecanum Wheel(?!.*Roller Pack)'],['mechanum wheel','Mecanum Wheel(?!.*Roller Pack)'],['gecko wheel','Gecko'],['8mm rex bearing','Bearing.*8mm REX'],['bearing','Bearing'],
['m4 x 10 screw','M4.*10mm'],['m4 10mm screw','M4.*10mm'],['32mm standoff','Standoff.*32mm'],['servo horn','Servo Horn|Servo.*Spline'],['torque servo','Servo.*Torque'],['dual mode servo','Dual Mode Servo'],
['5mm htd pulley','HTD.*Pulley'],['8mm rex shaft','8mm REX Shaft|REX Shaft.*8mm'],['square beam 9 hole','Square Beam.*9 Hole'],
['pinpoint','Pinpoint'],['clamping hub','Clamping Hub'],['chain sprocket','Sprocket'],['80 tooth gear','80 Tooth.*Gear|Gear.*80 Tooth'],['omni','Omni'],['pillow block','Pillow Block'],['motor','Motor'],
['wheel','Wheel'],['servo','Servo'],['goBILDA motor mount','Motor Mount']];
let bad=0,ms=0,slow=0;
for(const [q,want] of T){const a=performance.now(),r=box.search(fams,q,'');const d=performance.now()-a;ms+=d;slow=Math.max(slow,d);
  const n=x=>x.it.n.replace(/[()]/g,'');if(!r.length||!new RegExp(want,'i').test(n(r[0]))){bad++;console.log('MISS',q,'->',r.slice(0,3).map(n).join(' | '))}}
// Favorites and parts this user adds often move up
const base=box.search(fams,'hub',''),low=base[Math.min(4,base.length-1)];
const up=box.search(fams,'hub','',{favorites:[low.F.key],used:{[low.it.s]:8}}).findIndex(x=>x.F==low.F);
if(!(up<2)){bad++;console.log('MISS a favorite added 8 times only reached place',up+1)}
// Team counts (config/team_parts.json) and starred sizes
const pre=(re,m)=>{const F=fams.find(F=>re.test(F.f));return box.prefer(F,m,box.boreShare(fams,m)).n},none={favorites:[],sizes:[],used:{}};
const sku=n=>{const p=box.PARTS.find(p=>p.n.includes(n));if(!p)throw Error('no part '+n);return p.s};
const rex=sku('1309 Series Sonic Hub (8mm REX'),four=sku('1309 Series Sonic Hub (4mm'),six=sku('1309 Series Sonic Hub (6mm Bore');
const want=(what,got,re)=>{if(!re.test(got)){bad++;console.log('MISS',what,'->',got)}};
const team={...none,team:{[rex]:[4,30],[six]:[1,2]}},star4={...team,sizes:[four]};
want('the most used size is offered',pre(/^1309 /,team),/8mm REX/);
want('a star beats use',pre(/^1309 /,star4),/4mm/);
want('a star beats use in a search',box.search(fams,'sonic hub','',star4)[0].it.n,/4mm/);
want('a typed size beats a star',box.search(fams,'sonic hub 6mm bore','',star4)[0].it.n,/6mm Bore/);
want('the most used bore carries over to a family without use',pre(/^Dual-Bearing Pillow Block/,{...none,team:{[six]:[3,40]}}),/6mm Bore/);
want('order of the sizes',box.sizes(fams.find(F=>/^1309 /.test(F.f)),star4).slice(0,3).map(i=>i.s).join(),new RegExp('^'+[four,rex,six].join()+'$'));
want('most used: more designs come before more pieces',box.mostUsed(fams,{...none,team:{[rex]:[4,8],[sku('U-Channel (5 Hole')]:[1,99]}})[0].it.s,new RegExp(rex));
{const all=box.search(fams,'hub',''),F=all[Math.min(12,all.length-1)].F,at=box.search(fams,'hub','',{...none,team:{[F.items[0].s]:[5,40]}}).findIndex(x=>x.F==F);
 if(at>3){bad++;console.log('MISS a hub on every robot only reached place',at+1)}}
{const m={...none,team:{}};for(const F of fams)if(/Mount|Screw|Spacer|Bearing/.test(F.f))m.team[F.items[0].s]=[5,200];     // heavy use of other parts must not hide what was typed
 for(const [q,w] of T){const r=box.search(fams,q,'',m);want('"'+q+'" with heavy use elsewhere',r.slice(0,3).map(x=>x.it.n.replace(/[()]/g,'')).join(' | '),new RegExp(w,'i'))}}
// Component names: short, and different for every size of a family
for(const F of fams){const n=F.items.map(i=>box.shortName(F,i));if(new Set(n).size!=n.length||n.some(x=>x.length>80||/undefined|^\d{4} Series/.test(x))){bad++;console.log('MISS names',F.f,n.slice(0,3))}}
for(const [s,want] of [['5203-2402-0019','Yellow Jacket Motor 312 RPM'],['1120-0005-0144','U-Channel 5 Hole'],['1309-0016-4008','Sonic Hub 8mm REX Bore']]){
  const F=fams.find(F=>F.items.some(i=>i.s==s)),got=box.shortName(F,F.items.find(i=>i.s==s));if(got!=want){bad++;console.log('MISS name',s,got)}}
console.log(`${bad} problems in ${T.length} searches and all names, ${(ms/T.length).toFixed(1)} ms each, slowest ${slow.toFixed(1)} ms, index ${built.toFixed(0)} ms, ${box.PARTS.length} parts in ${fams.length} families`);
process.exit(bad?1:0);
