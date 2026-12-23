var EXTRA=/bundle|\bkits?\b|replacement|clearance|adapt[oe]r|starter|roller pack|repair|end ?cap|programmer|mixer|sample|\bpcs\b/i;
// Parts Library search. Pure functions, no page access: tools/check_search.cjs runs them in Node.
// Parts: v vendor, s part number, n name, f family, l size label, i picture, u page, c categories, p popularity 0..1.
var SYN={slides:'slide',yj:'yellowjacket',spacer:'spacer',bolt:'screw',bolts:'screw',axle:'shaft',rod:'shaft',cog:'gear',cable:'wire',camera:'camera',extrusion:'extrusion',coupling:'coupler',tyre:'wheel',tire:'wheel',mec:'mecanum',mecanums:'mecanum'};
function norm(s){
  s=' '+s.toLowerCase().replace(/[®™⌀,()\/:|]/g,' ')+' ';
  s=s.replace(/(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*mm/g,'$1mm $2mm').replace(/\bm(\d)\s*x\s*(\d+)(?![\d.])(?!mm)/g,'m$1 $2mm');
  s=s.replace(/\b([ul])[\s-]*(channel|beam)/g,'$1$2').replace(/yellow\s*jacket/g,'yellowjacket').replace(/\bservo\s*block/g,'servoblock').replace(/\bstand\s*off/g,'standoff').replace(/\bgo\s*rail/g,'gorail').replace(/\bgo\s*bilda/g,'gobilda');
  s=s.replace(/(\d+(?:\.\d+)?)[\s-]*(mm|rpm|hole|tooth|teeth|t|in|pack|kg)s?\b/g,function(_,n,u){return n+(u=='teeth'||u=='t'?'tooth':u)});
  return s.split(/[\s]+/).map(function(w){return w.replace(/^[-.+]+|[-.+]+$/g,'')}).filter(function(w){return w&&!/^(the|a|for|with|of|and|x|series|part)$/.test(w)});
}
function stem(w){return w.length>3&&/[^s]s$/.test(w)&&!/\d/.test(w)?w.slice(0,-1):w}
function near(a,b,max){ // edit distance with swapped letters, stops above max
  if(Math.abs(a.length-b.length)>max)return max+1;
  var p2,p=[],c,i,j;for(j=0;j<=b.length;j++)p[j]=j;
  for(i=1;i<=a.length;i++){c=[i];var m=i;for(j=1;j<=b.length;j++){c[j]=Math.min(p[j]+1,c[j-1]+1,p[j-1]+(a[i-1]!=b[j-1]));if(i>1&&j>1&&a[i-1]==b[j-2]&&a[i-2]==b[j-1])c[j]=Math.min(c[j],p2[j-2]+1);m=Math.min(m,c[j])}if(m>max)return max+1;p2=p;p=c}
  return p[b.length];
}
function match(q,t){ // how well one typed word fits one word of a part
  if(q==t)return 10;
  var num=/^\d/.test(q);
  if(num){var m=t.match(/^(\d+(?:\.\d+)?)(\D.*)?$/);if(/^\d+(\.\d+)?$/.test(q)&&m&&m[1]==q)return 8;return q.length>=4&&t.indexOf(q)==0?9:q.length>=5&&t.indexOf(q)>0?7:0}
  if(t.indexOf(q)==0)return q.length>1?6+2*q.length/t.length:2;
  if(q.length>=4&&t.indexOf(q)>0)return 5;
  if(q.length>=4&&!/^\d/.test(t)&&t.length>=4&&!/\d/.test(q)){var x=q.length>6?2:1,d=near(q,t,x);if(d<=x)return 5-1.5*d;
    if(t.length>q.length&&near(q,t.slice(0,q.length),1)<=1)return 3}
  return 0;
}
function index(items){
  var fam={},out=[];
  items.forEach(function(it){it.w=norm(it.n).map(stem);it.k=norm(it.f).map(stem);it.x=norm((it.c||'')+' '+(it.v=='g'?'gobilda':'rev')).map(stem);it.sk=it.s.toLowerCase();it.b=bores(it);
    var k=it.v+'|'+it.f,F=fam[k];if(!F){F=fam[k]={key:k,f:it.f,v:it.v,items:[]};out.push(F)}F.items.push(it)});
  return out;
}
// mine: {favorites:[family keys], sizes:[starred part numbers], used:{part number: times added by this user},
//        team:{part number: [designs it is in, pieces]}}
function uses(mine,s){return(mine.used[s]||0)+((mine.team||{})[s]||[0,0])[1]}
function starred(mine,s){return(mine.sizes||[]).indexOf(s)>=0}
function famUses(F,mine){return F.items.reduce(function(a,i){return a+uses(mine,i.s)},0)}
// "8mm REX ID x 14mm OD" and "8mm REX Bore" are both the bore 8mmrex.
function bores(it){return(it.n.match(/[\d.\/]+(?:mm|")\s*(?:REX|D|Hex|Round)?[\s-]*(?:ID|Bore)\b/gi)||[]).map(function(b){return b.toLowerCase().replace(/(id|bore)$/,'').replace(/round|[\s-]/g,'')})}
// How much each bore is used over all parts, 0..1. It picks the size in families the team has not used yet.
function boreShare(fams,mine){
  var b={},top=0;fams.forEach(function(F){F.items.forEach(function(it){var w=Math.log2(1+uses(mine,it.s))+(starred(mine,it.s)?3:0);if(w)it.b.forEach(function(k){top=Math.max(top,b[k]=(b[k]||0)+w)})})});
  for(var k in b)b[k]/=top;return b}
// What a part gets on top of how well the words fit: its star, how often it is used, its bore, the shop's best sellers.
function like(it,mine,share){
  return 3*(it.p||0)+Math.min(4,1.5*Math.log2(1+uses(mine,it.s)))+(starred(mine,it.s)?5:0)+1.5*Math.max.apply(null,[0].concat(it.b.map(function(k){return share[k]||0})))}
// The size to offer when none was typed. A star always wins.
function prefer(F,mine,share){function v(i){return like(i,mine,share)+(starred(mine,i.s)?100:0)}return F.items.reduce(function(a,b){return v(b)>v(a)?b:a})}
// Sizes for the list: starred, then most used, then in the order of F.items.
function sizes(F,mine){return F.items.map(function(it,i){return[starred(mine,it.s)?1:0,uses(mine,it.s),i,it]}).sort(function(a,b){return b[0]-a[0]||b[1]-a[1]||a[2]-b[2]}).map(function(x){return x[3]})}
// Families in the most designs first, then the most pieces, each with its most used size.
function mostUsed(fams,mine){
  function designs(F){return Math.max.apply(null,F.items.map(function(i){return((mine.team||{})[i.s]||[0])[0]}))}
  return fams.map(function(F){return{F:F,d:designs(F),n:famUses(F,mine)}}).filter(function(x){return x.n>1}).sort(function(a,b){return b.d-a.d||b.n-a.n})
    .map(function(x){return{F:x.F,it:x.F.items.reduce(function(a,b){return uses(mine,b.s)>uses(mine,a.s)?b:a})}})}
function search(fams,text,vendor,mine,share){
  mine=mine||{favorites:[],used:{}};share=share||boreShare(fams,mine);var r=find(fams,text,vendor,0,mine,share);if(r.length>4||norm(text).length<2)return r;var have=r.map(function(x){return x.F});return r.concat(find(fams,text,vendor,1,mine,share).filter(function(x){return have.indexOf(x.F)<0}).slice(0,12))}
function find(fams,text,vendor,loose,mine,share){
  var raw=text.trim().toLowerCase(),q=norm(text).map(stem).map(function(w){return SYN[w]||w});if(!q.length)return[];
  var memo={};q.forEach(function(w){memo[w]=Object.create(null)});       // each different word is compared once per search
  function score(w,t){var m=memo[w],v=m[t];if(v===undefined)v=m[t]=Math.max(match(w,t),w=='horn'?match('spline',t)*.9:0);return v}
  var out=[];
  fams.forEach(function(F){
    if(vendor&&F.v!=vendor)return;var best=null,hits=[];
    F.items.forEach(function(it){
      var s=0,miss=0;
      if(it.sk&&raw.length>=4&&it.sk.replace(/^rev-/,'').indexOf(raw.replace(/^rev-/,''))==0)s=60+raw.length*2;
      else{q.forEach(function(w){var b=0;it.w.forEach(function(t,i){var m=score(w,t);if(m>=6){m+=Math.max(0,2-i*.25);if(it.k.indexOf(t)>=0)m+=1.5;if(t==it.k[it.k.length-1])m+=2.5}b=Math.max(b,m)});
          if(b<3)it.x.forEach(function(t){b=Math.max(b,score(w,t)*.45)});
          if(!b)miss++;s+=b});
        if(miss>(loose?q.length-1:q.length>2?1:0))return;s-=miss*12;s=s/q.length*4;
        s-=Math.max(0,it.k.length-q.length)*.35;
        if(EXTRA.test(it.n)&&!EXTRA.test(raw))s-=12;if(/^\d+$/.test(raw)&&it.w.indexOf(raw+'rpm')>=0)s+=9}
      if(s>0){var raw0=s;s+=like(it,mine,share);var pick=s+(starred(mine,it.s)?8:0);      // a star wins from use, not from a size that was typed
        hits.push([s,it,raw0]);if(!best||pick>best[3])best=[s,it,raw0,pick]}
    });
    var u=best&&famUses(F,mine);
    if(best)out.push({F:F,s:best[0]+Math.log(F.items.length)*1.6+(u?2+Math.min(3,.6*Math.log2(1+u)):0)+(mine.favorites.indexOf(F.key)>=0&&!starred(mine,best[1].s)?5:0),it:best[1],n:hits.filter(function(h){return h[2]>=best[2]-.01}).length});
  });
  return out.sort(function(a,b){return b.s-a.s});
}
// The telling part of a size first: a motor's speed, a channel's holes, a gear's teeth, else what the shop lists first.
function pieces(it){var p=(it.l||'').split(/,\s+/).filter(Boolean),r=[/ RPM$/i,/ Holes?$/i,/ Tooth$/i];
  function at(x){for(var i=0;i<r.length;i++)if(r[i].test(x))return i;return r.length}
  return p.map(function(x,i){return[at(x),i,x]}).sort(function(a,b){return a[0]-b[0]||a[1]-b[1]}).map(function(x){return x[2]})}
// "Yellow Jacket Motor 312 RPM": the family without its series number, and as much of the size as tells it from the others.
function shortName(F,it){
  var base=F.f.replace(/^[\d-]+ - /,'').replace(/^\d{4} Series,?\s+/,'').replace('Planetary Gear Motor','Motor'),p=pieces(it),n=1;
  function same(){return F.items.some(function(o){return o!=it&&pieces(o).slice(0,n).join()==p.slice(0,n).join()})}
  while(n<p.length&&same())n++;
  return base+(p.length?' '+p.slice(0,n).join(', '):'')+(same()?' '+it.s:'')}
if(typeof module!='undefined')module.exports={index:index,search:search,norm:norm,shortName:shortName};
