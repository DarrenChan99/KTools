// Parts Library panel. Talks to commands/parts_cmd.py: sends ready, favorite, star, color and add; receives team, mine, theme and status.
(function(){
var $=function(i){return document.getElementById(i)},esc=function(s){return String(s).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})};
var SITE='https://www.gobilda.com/';
var fams=index(PARTS),bySku={},byKey={},mine={favorites:[],sizes:[],used:{},recent:[]},team={},share={},order=[],last='';
fams.forEach(function(F){byKey[F.key]=F;F.items.sort(function(a,b){return pieces(a).join().localeCompare(pieces(b).join(),'en',{numeric:true})});
  F.top=F.items.reduce(function(a,b){return (b.p||0)>(a.p||0)?b:a});F.d=(F.items.filter(function(i){return i.d})[0]||{d:''}).d;F.pic=(F.items.filter(function(i){return i.i})[0]||{i:''}).i;F.items.forEach(function(i){bySku[i.s]={F:F,it:i}})});
var CATS=[['U-Channel','u channel'],['Motors','gear motor'],['Servos','servo'],['Hubs','sonic hub'],['Bearings','ball bearing'],['Gears','hub mount gear'],['Wheels','wheel'],['Beams','beam'],['Shafts','rex shaft'],['Screws','m4 socket head screw'],['Standoffs','standoff'],['Mounts','pattern mount']];
var q=$('q'),list=$('list'),vend='',rows=[],sel=-1,cur=null,held=0;
var STAR='<svg viewBox="0 0 16 16"><path d="m8 1.800 1.900 3.900 4.300.6-3.100 3 .7 4.300L8 11.600l-3.800 2 .7-4.300-3.100-3 4.300-.6z"/></svg>';

function send(action,data){if(window.adsk&&adsk.fusionSendData)adsk.fusionSendData(action,JSON.stringify(data||{}));else console.log(action,JSON.stringify(data||{}))}
function pic(i){return '<span class="th">'+(i?'<img loading="lazy" decoding="async" alt="" draggable="false" src="'+esc(i)+'">':'no picture')+'</span>'}
list.addEventListener('error',function(e){if(e.target.tagName=='IMG')e.target.parentNode.textContent='no picture'},true);
function fav(F){return mine.favorites.indexOf(F.key)>=0}
function on(r){return r.pin?starred(mine,r.it.s):fav(r.F)}      // a pinned row is one starred size, not its family
function learn(){mine.team=team;share=boreShare(fams,mine)}
function row(r,i){var F=r.F,n=F.items.length;
  return '<div class="row" role="option" data-r="'+i+'" aria-selected="'+(i==sel)+'">'+pic(r.it.i||F.top.i||F.pic)+'<span><span class="nm">'+esc(F.f)+'</span><span class="mt">'+(r.show&&r.it.l?'<br><b>'+esc(pieces(r.it).join(', '))+'</b>':'')+(n>1?'<br>'+n+' sizes':'')+'</span></span><button class="star" data-fav="'+i+'" aria-pressed="'+on(r)+'" aria-label="Favorite" title="'+(r.pin?'Favorite size':'Favorite')+'">'+STAR+'</button></div>'}
function hit(F,it){var i=it||prefer(F,mine,share);return{F:F,it:i,show:!!it||known(i)}}
function known(i){return starred(mine,i.s)||uses(mine,i.s)>0}
function stars(){return mine.sizes.map(function(s){return bySku[s]}).filter(Boolean).map(function(x){var r=hit(x.F,x.it);r.pin=true;return r})
  .concat(mine.favorites.map(function(k){return byKey[k]}).filter(Boolean).map(function(F){return hit(F)}))}
function run(){
  var t=q.value.trim(),html='';sel=-1;
  if(t){
    rows=search(vend=='*'?fams.filter(function(F){return fav(F)||F.items.some(function(i){return starred(mine,i.s)})}):fams,t,'',mine,share).slice(0,40);
    rows.forEach(function(r){r.show=r.F.items.length==1||r.n<=Math.max(2,r.F.items.length/3)||known(r.it)});
    html=rows.length?rows.map(row).join(''):'<p class="msg">'+(vend=='*'?'No favorite matches. Try All.':'No part matches. Try fewer words, or a part number.')+'</p>';
    if(rows.length)sel=0;
  }else if(vend=='*'){
    rows=stars();
    html=rows.length?rows.map(row).join(''):'<p class="msg">Click the star beside a part or a size to keep it here.</p>';
  }else{
    var a=mine.recent.map(function(s){return bySku[s]}).filter(Boolean).slice(0,6).map(function(x){return hit(x.F,x.it)});
    var c=stars(),m=mostUsed(fams.filter(function(F){return !c.some(function(r){return r.F==F})}),mine).slice(0,8).map(function(x){return hit(x.F,x.it)});
    a=a.filter(function(r){return !c.concat(m).some(function(o){return o.it==r.it})});rows=[];
    html=[['Favorites',c],['Used most',m],['Recently added',a]].map(function(g){var at=rows.length;rows=rows.concat(g[1]);return g[1].length?'<h2>'+g[0]+'</h2>'+g[1].map(function(r,i){return row(r,i+at)}).join(''):''}).join('')+
      '<h2>Browse</h2><div class="cats">'+CATS.map(function(x){var a=search(fams,x[1],'',mine,share),r=a.filter(function(y){return y.F.pic})[0]||a[0];return r?'<button data-q="'+x[1]+'">'+pic(r.F.top.i||r.F.pic)+x[0]+'</button>':''}).join('')+'</div>';
  }
  list.innerHTML=html;list.scrollTop=0;mark();
}
function mark(scroll){[].forEach.call(list.querySelectorAll('.row'),function(e){var on=+e.dataset.r==sel;e.setAttribute('aria-selected',on);if(on&&scroll)e.scrollIntoView({block:'nearest'})});
  if(sel>=0)cur={F:rows[sel].F,it:rows[sel].it};if(cur)order=sizes(cur.F,mine);part()}      // not on a star or a click: sizes must not jump under the mouse
function part(){
  if(!cur){$('part').innerHTML='';return}
  var F=cur.F;
  $('part').innerHTML='<div class="hd"><span><span class="nm">'+esc(F.f)+'</span>'+(F.d?'<br><span class="mt">'+esc(F.d)+'</span>':'')+'</span><a href="'+esc(SITE+cur.it.u)+'" target="_blank" rel="noopener">Product page</a></div><div class="sizes" role="listbox" aria-label="Size">'+
    order.map(function(i,k){var p=pieces(i);return '<div role="option" data-s="'+k+'" aria-selected="'+(i==cur.it)+'"><span><b>'+esc(p[0]||'One size')+'</b>'+(p.length>1?'<br>'+esc(p.slice(1).join(', ')):'')+'</span><span class="no">'+esc(i.s)+'</span><button class="star" data-star="'+k+'" aria-pressed="'+starred(mine,i.s)+'" aria-label="Favorite size" title="Favorite size">'+STAR+'</button></div>'}).join('')+'</div>';
  var s=$('part').querySelector('[aria-selected=true]');if(s)s.parentNode.scrollTop=s.offsetTop-s.parentNode.offsetTop-40;
}
function add(){var now=Date.now();if(!cur||now-held<400)return;held=now;     // a third click must not add a second part
  send('add',{v:cur.F.v,s:cur.it.s,n:cur.it.n,u:cur.it.u,t:shortName(cur.F,cur.it)});
  last=q.value;if(last){q.value='';run()}q.focus()}
q.oninput=run;
q.onkeydown=function(e){
  if(e.key=='ArrowDown'||e.key=='ArrowUp'){e.preventDefault();if(rows.length){sel=Math.max(0,Math.min(rows.length-1,sel+(e.key=='ArrowDown'?1:-1)));mark(true)}}
  else if(e.key=='Enter'&&cur)add();
  else if(e.key=='Escape'&&q.value){q.value='';run()}};
$('seg').onclick=function(e){var b=e.target.closest('button');if(b){if(!vend&&!b.dataset.v)q.value='';vend=b.dataset.v;seg();run();q.focus()}};     // All, pressed again, clears the search
$('color').onchange=function(){send('color',{on:this.checked})};
function seg(){[].forEach.call($('seg').querySelectorAll('button'),function(b){b.setAttribute('aria-pressed',b.dataset.v==vend)})}
list.onclick=function(e){var f=e.target.closest('[data-fav]'),c=e.target.closest('[data-q]'),r=e.target.closest('.row');
  if(f){var R=rows[+f.dataset.fav],F=R.F,yes=!on(R);if(R.pin)star(R.it,yes);
    else{mine.favorites=mine.favorites.filter(function(k){return k!=F.key}).concat(yes?[F.key]:[]);lit();send('favorite',{key:F.key,on:yes})}}
  else if(c){q.value=c.dataset.q;run();q.focus()}
  else if(r&&+r.dataset.r!=sel){sel=+r.dataset.r;mark()}};
function lit(){[].forEach.call(list.querySelectorAll('[data-fav]'),function(b){b.setAttribute('aria-pressed',on(rows[+b.dataset.fav]))});
  [].forEach.call($('part').querySelectorAll('[data-star]'),function(b){b.setAttribute('aria-pressed',starred(mine,order[+b.dataset.star].s))})}
function star(it,yes){mine.sizes=mine.sizes.filter(function(s){return s!=it.s}).concat(yes?[it.s]:[]);learn();lit();send('star',{s:it.s,on:yes})}
list.ondblclick=function(e){if(e.target.closest('.row')&&!e.target.closest('[data-fav]'))add()};
$('part').addEventListener('click',function(e){var b=e.target.closest('[data-star]'),s=e.target.closest('[data-s]');if(b){var i=order[+b.dataset.star];star(i,!starred(mine,i.s))}
  else if(s&&order[+s.dataset.s]!=cur.it){cur.it=order[+s.dataset.s];var t=s.parentNode.scrollTop;part();$('part').querySelector('.sizes').scrollTop=t}});
$('part').addEventListener('dblclick',function(e){if(e.target.closest('[data-s]')&&!e.target.closest('[data-star]'))add()});
window.fusionJavaScriptHandler={handle:function(action,data){
  try{var d=JSON.parse(data||'{}');
    if(action=='mine'){var first=!mine.loaded;mine=d;mine.loaded=true;learn();$('color').checked=d.color!==false;if(first||!q.value.trim()&&sel<0)run()}
    else if(action=='team'){team=d;learn()}
    else if(action=='status'){$('say').textContent=d.text;$('say').className=d.error?'bad':d.busy?'busy':'';
      if(d.error&&last&&!q.value){q.value=last;run()}if(!d.busy)last=''}     // it was not added: give the search back
    else if(action=='theme')document.documentElement.dataset.theme=d.name;
  }catch(err){return 'FAILED '+err}
  return 'OK'}};
seg();run();q.focus();
var tries=0;(function hello(){if(window.adsk&&adsk.fusionSendData)send('ready');else if(tries++<50)setTimeout(hello,100)})();   // Fusion adds adsk after the page loads
})();
