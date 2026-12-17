(function(){
var $=function(s,r){return [].slice.call((r||document).querySelectorAll(s));};
var tabs=$('nav.tabs a'),sections=$('.tab'),slider=document.getElementById('week'),G=window.GUIDE;
var still=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches;
function open(id,move){if(!document.getElementById(id))id=tabs[0].dataset.t;
tabs.forEach(function(a){var on=a.dataset.t===id;a.classList.toggle('on',on);if(on)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');});
sections.forEach(function(s){s.classList.toggle('on',s.id===id);});
if(move!==false&&location.hash!=='#'+id)history.replaceState(null,'','#'+id);}
function week(w){w=Math.max(+slider.min,Math.min(+slider.max,+w||+slider.min));slider.value=w;
$('.w').forEach(function(x){x.classList.toggle('on',+x.dataset.w===w);});
slider.setAttribute('aria-valuetext','Week '+w);}
tabs.forEach(function(a){a.addEventListener('click',function(e){e.preventDefault();open(a.dataset.t);});});
slider.addEventListener('input',function(){week(slider.value);});
window.addEventListener('hashchange',function(){open(location.hash.slice(1),false);});
week(slider.value);open(location.hash.slice(1)||tabs[0].dataset.t,false);
if(!G)return;
var box=document.createElement('div');box.className='guide';box.setAttribute('role','navigation');box.setAttribute('aria-label',G.title);
box.innerHTML='<span class="t">'+G.title+'</span>';
G.steps.forEach(function(p,i){var b=document.createElement('button');b.type='button';
b.innerHTML='<span class="n">'+(i+1)+'</span><span>'+p.t+'</span>';
b.addEventListener('click',function(){open(p.tab);if(p.week)week(p.week);setTimeout(function(){
var scope=document.querySelector('#'+p.tab+' .w.on')||document.getElementById(p.tab);
var el=scope.querySelector(p.el)||document.querySelector('#'+p.tab+' '+p.el);if(!el)return;
$('.look').forEach(function(x){x.classList.remove('look');});
el.setAttribute('data-look',G.look);void el.offsetWidth;el.classList.add('look');
el.scrollIntoView({behavior:still?'auto':'smooth',block:'center'});clearTimeout(el._t);
el._t=setTimeout(function(){el.classList.remove('look');},5000);b.classList.add('seen');},140);});
box.appendChild(b);});
var anchor=document.querySelector('nav.tabs');anchor.parentNode.insertBefore(box,anchor);
})();
