(function(){
var BOARD = document.currentScript.getAttribute('data-board');
var picks = {}; var inited = false;
var st = document.createElement('style');
st.textContent = '.pickme{display:none!important} .card.picked{outline:5px solid #2fb856; outline-offset:2px; position:relative} .card.picked:after{content:"PICKED";position:absolute;right:8px;top:8px;background:#2fb856;color:#fff;font:600 13px Fredoka,sans-serif;padding:2px 9px;border-radius:8px;border:2px solid #1f1d47} .card{cursor:pointer} .pk-btn{margin-top:8px;font:600 15px Fredoka,sans-serif;padding:6px 14px;border-radius:10px;border:3px solid #1f1d47;background:#fff;color:#1f1d47;cursor:pointer;box-shadow:0 3px 0 #1f1d47} .pk-btn:active{transform:translateY(3px);box-shadow:none} .card.picked .pk-btn{background:#2fb856;color:#fff} .pk-none{display:flex;gap:10px;align-items:center;margin:12px 0 0;font:600 15px Fredoka,sans-serif} .pk-none.picked button{background:#2fb856;color:#fff} .pk-tag{font:600 16px Fredoka,sans-serif;background:#fff;border:3px solid #1f1d47;border-radius:10px;padding:2px 10px;margin-left:12px;vertical-align:middle}';
document.head.appendChild(st);
function send(m){ m.src='ui-pick'; m.board=BOARD; parent.postMessage(m,'*'); }
function qinfo(card){
  if (BOARD==='b1') return {q:'b1-main', title:'Background idea'};
  if (BOARD==='b5') return {q:'b5-style', title:'Pattern style'};
  var el = card.closest('.grid') || card.parentElement, h=null;
  while (el && !h){ var p = el.previousElementSibling; while (p && p.tagName!=='H2') p = p.previousElementSibling; h=p; break; }
  var t = h ? h.textContent.trim() : 'Pick';
  var m = t.match(/^([A-Z])\./);
  return {q: BOARD+'-'+(m?m[1]:'main'), title: t};
}
function text(el,sel){ var e=el.querySelector(sel); return e? e.textContent.trim() : ''; }
var groups = {};
function setup(){
  document.querySelectorAll('.card').forEach(function(card){
    if (card.getAttribute('data-pk')) return;
    card.setAttribute('data-pk','1');
    var info = qinfo(card); var num = text(card,'.num'); var lbl = text(card,'.lbl');
    card._pk = {q:info.q, title:info.title, opt:num, label:lbl};
    var b = document.createElement('button'); b.className='pk-btn'; b.textContent='Pick this one'; card.appendChild(b);
    function pick(){ send({type:'pick', q:info.q, title:info.title, opt:num, label:lbl}); picks[info.q]=num; refresh(); }
    b.addEventListener('click', function(e){ e.stopPropagation(); pick(); });
    var head = card.querySelector('.head') || card.querySelector('.num');
    if (head) head.addEventListener('click', pick);
    var g = card.closest('.grid') || card.parentElement;
    groups[info.q] = groups[info.q] || {grids:[], title:info.title};
    if (groups[info.q].grids.indexOf(g)<0) groups[info.q].grids.push(g);
  });
  Object.keys(groups).forEach(function(q){
    var G = groups[q]; var last = G.grids[G.grids.length-1];
    if (last._pkn) return; last._pkn = true;
    var d = document.createElement('div'); d.className='pk-none'; d.setAttribute('data-q',q);
    d.innerHTML = '<button>None of these</button><span>Pick this if you like none of the options above (say why in the comment box).</span>';
    d.querySelector('button').addEventListener('click', function(){ send({type:'pick', q:q, title:G.title, opt:'none', label:'None of these'}); picks[q]='none'; refresh(); });
    last.insertAdjacentElement('afterend', d);
  });
  send({type:'ready', questions:Object.keys(groups).map(function(q){return {q:q,title:groups[q].title};})});
  refresh(); height();
}
function refresh(){
  document.querySelectorAll('.card').forEach(function(c){ if(c._pk) c.classList.toggle('picked', picks[c._pk.q]===c._pk.opt); });
  document.querySelectorAll('.pk-none').forEach(function(d){ d.classList.toggle('picked', picks[d.getAttribute('data-q')]==='none'); });
}
function height(){ send({type:'height', h: Math.ceil(document.body.getBoundingClientRect().height + 8)}); }
window.addEventListener('message', function(e){
  var m=e.data; if(!m||m.src!=='ui-parent') return;
  if (m.type==='state'){ picks = m.picks||{}; refresh();
    if (BOARD==='b5' && m.dir){ var b=document.querySelector('.bar button[data-d="'+m.dir+'"]'); if(b && !b.classList.contains('on')) b.click(); } }
});
if (BOARD==='b5'){ document.querySelectorAll('.bar button').forEach(function(b){ b.addEventListener('click', function(){ send({type:'dir', v:b.getAttribute('data-d'), label:b.textContent.trim()}); }); }); }
window.addEventListener('load', function(){ setup(); setTimeout(setup,600); });
if (window.ResizeObserver) new ResizeObserver(function(){ height(); }).observe(document.body);
})();
