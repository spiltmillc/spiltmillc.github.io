/* TankFul menu for standalone pages: hamburger + drawer, same look as the app menu */
(function(){
var s=document.currentScript,base=s.src.replace(/nav\.js(\?.*)?$/,''),h=document.querySelector('header');if(!h)return;
var css=document.createElement('style');
css.textContent='.tnb{margin-left:auto;display:grid;place-items:center;width:44px;height:44px;border-radius:50%;border:0;background:#eef2f7;color:#1B355A;cursor:pointer;flex:none;padding:0}'+
'.tnm{position:fixed;inset:0;z-index:3000;visibility:hidden;transition:visibility 0s .22s}.tnm.on{visibility:visible;transition:none}'+
'.tnm .sc{position:absolute;inset:0;background:rgba(15,27,45,.5);opacity:0;transition:opacity .22s}.tnm.on .sc{opacity:1}'+
'.tnm nav{position:absolute;top:0;right:0;bottom:0;width:min(320px,86vw);background:#fff;color:#0F1B2D;box-shadow:-8px 0 24px rgba(0,0,0,.15);transform:translateX(100%);transition:transform .22s;overflow-y:auto;font:500 17px Nunito,system-ui,sans-serif}.tnm.on nav{transform:none}'+
'.tnm .mh{display:flex;align-items:center;justify-content:space-between;padding:18px 16px;border-bottom:1px solid #e3e7ee;font-weight:700;font-size:20px}'+
'.tnm .mx{width:44px;height:44px;border:0;border-radius:50%;background:#eef2f7;color:#1B355A;display:grid;place-items:center;cursor:pointer}'+
'.tnm a.i{display:flex;align-items:center;gap:14px;min-height:52px;padding:0 16px;color:inherit;text-decoration:none}.tnm a.i:hover,.tnm a.i:focus-visible{background:#eef2f7}.tnm a.i svg{color:#1B355A;flex:none}.tnm hr{border:0;border-top:1px solid #e3e7ee;margin:6px 0}'+
'html[data-mode=dark] .tnb,html[data-mode=dark] .tnm .mx{background:#1c2230;color:#fff}html[data-mode=dark] .tnm nav{background:#161b26;color:#fff}html[data-mode=dark] .tnm .mh,html[data-mode=dark] .tnm hr{border-color:#2a3142}html[data-mode=dark] .tnm a.i:hover,html[data-mode=dark] .tnm a.i:focus-visible{background:#1c2230}html[data-mode=dark] .tnm a.i svg{color:#fff}'+
'.scout-nav{margin-left:auto}header .brand .tnb{margin-left:auto}';
document.head.appendChild(css);
var P={map:'<path d="M9 4 3 6v14l6-2 6 2 6-2V4l-6 2z"/><path d="M9 4v14M15 6v14"/>',gas:'<path d="M12 21s-7-6.2-7-11.5A7 7 0 0 1 19 9.5C19 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>',heart:'<path d="M12 20s-8-4.7-8-10.5A4.5 4.5 0 0 1 12 7a4.5 4.5 0 0 1 8 2.5C20 15.3 12 20 12 20z"/>',mail:'<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>',lock:'<rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',doc:'<path d="M7 3h8l4 4v14H7z"/><path d="M14 3v5h5M10 13h6M10 17h6"/>'};
function ic(n){return'<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+P[n]+'</svg>'}
var L=[['map','Map',''],['gas','Gas Prices By City','gas-prices/'],['heart','About TankFul','about.html'],['mail','Contact Us','contact.html'],['lock','Privacy','privacy.html'],['doc','Terms','terms.html']];
var m=document.createElement('div');m.className='tnm';m.setAttribute('aria-hidden','true');
m.innerHTML='<div class="sc"></div><nav aria-label="Menu"><div class="mh"><span>Menu</span><button class="mx" aria-label="Close menu"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg></button></div>'+
L.map(function(x,i){return(i===4?'<hr>':'')+'<a class="i" href="'+base+x[2]+'">'+ic(x[0])+x[1]+'</a>'}).join('')+'</nav>';
document.body.appendChild(m);
var b=document.createElement('button');b.className='tnb';b.setAttribute('aria-label','Open menu');
b.innerHTML='<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>';
(h.querySelector('.brand')||h).appendChild(b);
function set(o){m.classList.toggle('on',o);m.setAttribute('aria-hidden',o?'false':'true');if(o)m.querySelector('.mx').focus();else b.focus()}
b.onclick=function(){set(true)};m.querySelector('.sc').onclick=m.querySelector('.mx').onclick=function(){set(false)};
document.addEventListener('keydown',function(e){if(e.key==='Escape'&&m.classList.contains('on'))set(false)});
var lg=h.querySelector('.lg,.brand b');if(lg){lg.style.cursor='pointer';lg.onclick=function(){location.href=base}}
})();
