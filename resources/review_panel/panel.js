// Design Review panel. Talks to commands/review_cmd.py: sends ready, check, stop, show, ignore, restore, limits, reset and
// copy; receives theme, limits, progress, result and status. Part names come from the design, so they only go in as text.
(function(){
var $=function(i){return document.getElementById(i)},list=$('list'),res=null,open=false,busy=false,on=-1,lim={};
var LIMITS=[['overlap','Overlap over','mm³'],['gap','Tight gap up to','mm'],['thin_print','Thin 3D print under','mm'],['thin_cut','Thin CNC part under','mm'],['hole_hi','Wrong hole size, off by up to','mm'],['line_hi','Holes out of line by up to','mm'],['stray','Stray body under','mm³']];
function send(action,data){if(window.adsk&&adsk.fusionSendData)adsk.fusionSendData(action,JSON.stringify(data||{}));else console.log(action,JSON.stringify(data||{}))}
function el(tag,cls,text,to){var e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;if(to)to.appendChild(e);return e}
function say(text,bad){$('say').textContent=text||'';$('say').className=bad?'bad':''}
function work(now){busy=now;clearInterval(clock);if(now){next();clock=setInterval(next,3000)}$('run').hidden=$('stop').hidden=!now;$('all').hidden=$('some').hidden=now;$('copy').disabled=now||!res}

var WORDS=['Calculating','Pondering','Deep in thought','Measuring twice','Squinting at holes','Checking the math','Inspecting','Thinking it over','Comparing notes','Looking closer','Double-checking','Connecting the dots'],word=0,clock=0;
function next(){word=(word+1+Math.floor(Math.random()*(WORDS.length-1)))%WORDS.length;$('word').textContent=WORDS[word]+'...'}     // never the same one twice in a row

function count(n,one,many){return n+' '+(n==1?one:many)}
function row(r){
  var d=el('div','row'+(r.id==on?' on':''),null,list),b=el('button','go',null,d);
  el('span','kind',r.check+(r.count>1?', '+r.count+' places':''),b);el('b','',r.title,b);el('span','',r.text,b);
  b.onclick=function(){on=r.id;[].forEach.call(list.querySelectorAll('.row'),function(x){x.classList.toggle('on',x==d)});send('show',{row:r.id})};
  var s=el('button','side',r.hidden?'Restore':'Ignore',d);s.setAttribute('aria-label',(r.hidden?'Restore ':'Ignore ')+r.check+', '+r.title);
  if(!r.hidden)s.title='Hides this line for everyone who opens this design, until it gets worse. The design has to be saved.';
  s.onclick=function(){send(r.hidden?'restore':'ignore',{row:r.id})};
}
function draw(){
  var top=list.scrollTop;list.textContent='';
  if(!res){el('p','msg','Finds overlaps, tight gaps, thin spots, wrong holes and loose parts. Nothing in the design is changed.',list);
    el('p','msg','Show everything you want checked first. Hidden parts are left out.',list);return}
  var bad=Object.keys(res.failed),shown=res.rows.filter(function(r){return !r.hidden}),gone=res.rows.filter(function(r){return r.hidden});
  if(!res.finished)el('p','note bad','Not finished. Only what was found before you pressed Stop.',list);
  if(bad.length)el('p','note bad','Could not check everything: '+bad.map(function(k){return k+' ('+res.failed[k]+')'}).join(', ')+'.',list);
  if(res.unseen.length)el('p','note','Hidden, so not checked: '+res.unseen.slice(0,8).join(', ')+(res.unseen.length>8?' and '+(res.unseen.length-8)+' more':'')+'.',list);
  if(res.sampled.length)el('p','note','Only partly checked for thin spots: '+res.sampled.join(', ')+'.',list);
  if(!shown.length)el('p','msg',(res.finished&&!bad.length?'No problems found':'Nothing found so far')+' in '+count(res.bodies,'body','bodies')+(res.selected?', checking only what you selected':'')+'.',list);
  [['must','Must fix'],['look','Look at']].forEach(function(l){var some=shown.filter(function(r){return r.level==l[0]});if(some.length){el('h2',l[0],l[1]+' ('+some.length+')',list);some.forEach(row)}});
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
    if(action=='progress'){if(!busy){res=null;on=-1;list.textContent='';work(true)}$('step').textContent=d.text+(d.total>1?': '+d.done+' of '+d.total:'');if(d.total>1){$('bar').max=d.total;$('bar').value=d.done}else $('bar').removeAttribute('value')}
    else if(action=='result'){var first=busy||!res;res=d;work(false);if(first)list.scrollTop=0;draw();if(first)say('Checked '+count(d.bodies,'body','bodies')+' in '+(d.seconds<60?d.seconds+' s':Math.floor(d.seconds/60)+' min '+d.seconds%60+' s')+' at '+d.time+'. The list does not update by itself.')}
    else if(action=='status'){if(busy&&d.error){work(false);draw()}say(d.text,d.error)}
    else if(action=='limits'){lim=d;limits()}
    else if(action=='theme')document.documentElement.dataset.theme=d.name;
  }catch(err){return 'FAILED '+err}
  return 'OK'}};
draw();
var tries=0;(function hello(){if(window.adsk&&adsk.fusionSendData)send('ready');else if(tries++<50)setTimeout(hello,100)})();   // Fusion adds adsk after the page loads
})();
