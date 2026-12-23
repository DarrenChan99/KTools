// Design Review panel. Talks to commands/review_cmd.py: sends ready, check, stop, show, end, ignore, restore, limits, reset
// and copy; receives theme, limits, progress, result, at, end and status. Part names come from the design, so they only go in as text.
(function(){
var $=function(i){return document.getElementById(i)},list=$('list'),res=null,open=false,busy=false,on=-1,lim={};
var LIMITS=[['overlap','Overlap over','mm³'],['gap','Tight gap up to','mm'],['thin_print','Thin 3D print under','mm'],['thin_cut','Thin CNC part under','mm'],['hole_hi','Wrong hole size, off by up to','mm'],['line_hi','Holes out of line by up to','mm'],['stray','Stray body under','mm³']];
function send(action,data){if(window.adsk&&adsk.fusionSendData)adsk.fusionSendData(action,JSON.stringify(data||{}));else console.log(action,JSON.stringify(data||{}))}
function el(tag,cls,text,to){var e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;if(to)to.appendChild(e);return e}
function say(text,bad){$('say').textContent=text||'';$('say').className=bad?'bad':''}
function work(now){busy=now;clearInterval(clock);if(now){next();clock=setInterval(next,3000)}$('run').hidden=$('stop').hidden=!now;$('all').hidden=$('some').hidden=now;$('copy').disabled=now||!res}

var WORDS=['Calculating','Pondering','Deep in thought','Measuring twice','Squinting at holes','Checking the math','Inspecting','Thinking it over','Comparing notes','Looking closer','Double-checking','Connecting the dots'],word=0,clock=0;
function next(){word=(word+1+Math.floor(Math.random()*(WORDS.length-1)))%WORDS.length;$('word').textContent=WORDS[word]+'...'}     // never the same one twice in a row

// ---- one mistake at a time ----
function shown(){return res?res.rows.filter(function(r){return !r.hidden}):[]}
function left(){return shown().sort(function(a,b){return (a.level!='must')-(b.level!='must')||a.id-b.id})}       // as they are in the list
function spot(){var a=left();for(var i=0;i<a.length;i++)if(a[i].id==on)return i;return -1}
var here=null;                                 // what Fusion shows: line, place, text and part names
function go(id,next){on=id;here=null;say('');card();mark();send('show',next?{row:id}:{row:id,place:0})}
function end(quiet){on=-1;card();mark();if(!quiet)send('end')}
function step(by){var a=left(),i=spot()+by;if(spot()<0)return;if(i>=a.length)end();else if(i>=0)go(a[i].id)}
function ignore(r){var a=left(),i=spot(),to=r.id==on?a[i+1]||a[i-1]:null,was=r.id==on;send('ignore',{row:r.id});if(was){if(to)go(to.id);else end()}}
function mark(){if($('walk'))$('walk').hidden=on>=0;[].forEach.call(list.querySelectorAll('.row'),function(x){var me=x.dataset.id==on;x.classList.toggle('on',me);if(me)x.scrollIntoView({block:'nearest'})})}
function card(){
  var a=left(),i=spot(),r=res&&res.rows.filter(function(x){return x.id==on})[0],at=here&&here.row==on?here:null;$('card').hidden=!r;if(!r)return;
  $('prev').hidden=$('next').hidden=$('skip').hidden=i<0;$('pos').textContent=i<0?'Ignored line':(i+1)+' of '+a.length;$('prev').disabled=!i;$('next').textContent=i==a.length-1?'Finish':'Next';
  $('kind').className=r.level;$('kind').textContent=(r.level=='must'?'Must fix: ':'Look at: ')+r.check;$('title').textContent=r.title;$('text').textContent=at?at.text:r.text;
  $('place').hidden=r.count<2;$('place').textContent='Next place ('+((at?at.place:0)+1)+' of '+r.count+')';
  var key=$('key'),names={};key.textContent='';
  (at?at.parts:[]).forEach(function(p){var k=p.second+p.name;if(names[k])return;names[k]=1;var li=el('li','',null,key);el('i',p.second?'two':'',null,li);el('span','',p.name,li)});
  if(key.firstChild&&r.check!='Floating'){var li=el('li','',null,key);el('i','spot',null,li);el('span','','The spot',li)}
}
$('prev').onclick=function(){step(-1)};$('next').onclick=function(){step(1)};$('end').onclick=function(){end()};
$('place').onclick=function(){go(on,true)};$('skip').onclick=function(){ignore(left()[spot()])};
document.addEventListener('keydown',function(e){if($('card').hidden||e.target.tagName=='INPUT')return;if(e.key=='ArrowRight'||e.key=='ArrowLeft'){e.preventDefault();step(e.key=='ArrowRight'?1:-1)}});

function count(n,one,many){return n+' '+(n==1?one:many)}
function row(r){
  var d=el('div','row'+(r.id==on?' on':''),null,list),b=el('button','go',null,d);
  el('span','kind',r.check+(r.count>1?', '+r.count+' places':''),b);el('b','',r.title,b);el('span','',r.text,b);
  d.dataset.id=r.id;b.onclick=function(){go(r.id,r.id==on)};
  var s=el('button','side',r.hidden?'Restore':'Ignore',d);s.setAttribute('aria-label',(r.hidden?'Restore ':'Ignore ')+r.check+', '+r.title);
  if(!r.hidden)s.title='Hides this line for everyone who opens this design, until it gets worse. The design has to be saved.';
  s.onclick=function(){if(r.hidden)send('restore',{row:r.id});else ignore(r)};
}
function draw(){
  var top=list.scrollTop;list.textContent='';
  if(!res){el('p','msg','Finds overlaps, tight gaps, thin spots, wrong holes and loose parts. Nothing in the design is changed.',list);
    el('p','msg','Show everything you want checked first. Hidden parts are left out.',list);return}
  var bad=Object.keys(res.failed),some=shown(),gone=res.rows.filter(function(r){return r.hidden});
  if(!res.finished)el('p','note bad','Not finished. Only what was found before you pressed Stop.',list);
  if(bad.length)el('p','note bad','Could not check everything: '+bad.map(function(k){return k+' ('+res.failed[k]+')'}).join(', ')+'.',list);
  if(res.unseen.length)el('p','note','Hidden, so not checked: '+res.unseen.slice(0,8).join(', ')+(res.unseen.length>8?' and '+(res.unseen.length-8)+' more':'')+'.',list);
  if(res.sampled.length)el('p','note','Only partly checked for thin spots: '+res.sampled.join(', ')+'.',list);
  if(some.length){var w=el('button','btn main',some.length>1?'Go through them one by one':'Show it in the design',list);w.id='walk';w.hidden=on>=0;w.onclick=function(){go(left()[0].id)}}
  if(!some.length)el('p','msg',(res.finished&&!bad.length?'No problems found':'Nothing found so far')+' in '+count(res.bodies,'body','bodies')+(res.selected?', checking only what you selected':'')+'.',list);
  [['must','Must fix'],['look','Look at']].forEach(function(l){var part=some.filter(function(r){return r.level==l[0]});if(part.length){el('h2',l[0],l[1]+' ('+part.length+')',list);part.forEach(row)}});
  if(gone.length){var m=el('button','more',open?'Hide the ignored lines':count(gone.length,'line is ignored. Show it','lines are ignored. Show them'),list);m.setAttribute('aria-expanded',open);m.onclick=function(){open=!open;draw()};if(open)gone.forEach(row)}
  else open=false;
  list.scrollTop=top;
}
function limits(){
  var f=$('limits');f.textContent='';
  LIMITS.forEach(function(l){var a=el('label','',null,f);el('span','',l[1]+' ('+l[2]+')',a);var i=el('input','',null,a);i.type='number';i.step='any';i.min='0';i.name=l[0];i.value=+(+lim[l[0]]).toFixed(4)});
  var d=el('div','',null,f),s=el('button','btn main','Save limits',d),r=el('button','btn','Use KTools limits',d);s.type='submit';r.type='button';r.onclick=function(){send('reset')};
}
$('limits').onsubmit=function(e){e.preventDefault();var c={};LIMITS.forEach(function(l){var v=parseFloat(e.target.elements[l[0]].value);c[l[0]]=isNaN(v)?0:v});send('limits',{changes:c})};
$('open').onclick=function(){var h=$('limits').hidden=!$('limits').hidden;this.setAttribute('aria-expanded',!h)};
$('all').onclick=function(){say('');send('check',{selected:false})};
$('some').onclick=function(){say('');send('check',{selected:true})};
$('stop').onclick=function(){send('stop')};
$('copy').onclick=function(){say('Making the pictures');send('copy')};
window.fusionJavaScriptHandler={handle:function(action,data){
  try{var d=JSON.parse(data||'{}');
    if(action=='progress'){if(!busy){res=null;end(true);list.textContent='';work(true)}$('step').textContent=d.text+(d.total>1?': '+d.done+' of '+d.total:'');if(d.total>1){$('bar').max=d.total;$('bar').value=d.done}else $('bar').removeAttribute('value')}
    else if(action=='result'){var first=busy||!res;res=d;work(false);if(first){on=-1;list.scrollTop=0}draw();card();if(first)say('Checked '+count(d.bodies,'body','bodies')+' in '+(d.seconds<60?d.seconds+' s':Math.floor(d.seconds/60)+' min '+d.seconds%60+' s')+' at '+d.time+'. The list does not update by itself.')}
    else if(action=='status'){if(busy&&d.error){work(false);draw()}say(d.text,d.error)}
    else if(action=='at'){here=d;card()}
    else if(action=='end')end(true);
    else if(action=='limits'){lim=d;limits()}
    else if(action=='theme')document.documentElement.dataset.theme=d.name;
  }catch(err){return 'FAILED '+err}
  return 'OK'}};
draw();
var tries=0;(function hello(){if(window.adsk&&adsk.fusionSendData)send('ready');else if(tries++<50)setTimeout(hello,100)})();   // Fusion adds adsk after the page loads
})();
