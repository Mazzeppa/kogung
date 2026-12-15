// 고민으로 문장 뽑기 — 첫 화면(포춘쿠키 창)과 /lines/ 두 곳에서 같이 써요.
// build_site.py가 __DRAW__(문장)·__BOOKS__(책)·__BASE__(표지 경로 앞부분)를 채워 넣어요.
// 고른 마음에 맞는 문장을 한 장 뽑아 카드로 보여 주고, 같은 모양의 1080×1350 이미지를 캔버스로 그려 저장·공유해요.
(()=>{
const D=__DRAW__,BK=__BOOKS__,BASE='__BASE__';
const TH=[['위로','위로가 필요해요'],['나','나를 잘 모르겠어요'],['관계','사람이 어려워요'],['일','일이 버거워요'],['삶','사는 게 뭔가 싶어요'],['세상','세상이 답답해요'],['글','글이 안 써져요'],['','그냥 한 문장']];
const $=id=>document.getElementById(id),esc=s=>String(s||'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const chips=$('chips'),card=$('dcard'),wrapEl=$('dwrap'),ovd=$('drawov'),HOME=!!ovd,ck=$('cookie');
if(!chips||!D.length){const o=$('drawopen');if(o)o.remove();return}
const SER='"IBM Plex Sans KR","Pretendard Variable",Pretendard,-apple-system,"Apple SD Gothic Neo","Noto Sans KR",sans-serif',SAN='"Pretendard Variable",Pretendard,-apple-system,"Apple SD Gothic Neo","Noto Sans KR",sans-serif';
const INK='#f7f4ee',still=()=>matchMedia('(prefers-reduced-motion:reduce)').matches;
const size=n=>n<=22?76:n<=45?64:n<=75?56:n<=110?50:n<=150?44:n<=200?38:34;
chips.innerHTML=TH.map(([k,l])=>`<button type="button" data-th="${k}" aria-pressed="false">${l}</button>`).join('');
let cur=null,th='',blob=null,job=0,timer=0;const seen={};
function pick(k){let pool=D.filter(x=>!k||x.g.includes(k));if(!pool.length)pool=D;const s=seen[k]||(seen[k]=[]);if(s.length>=pool.length)s.length=0;let x;do{x=pool[Math.floor(Math.random()*pool.length)]}while(s.includes(x));s.push(x);return x}
// 시는 ' / '에서, 짧은 문장은 문장 끝(없으면 쉼표)에서 먼저 나눠요
function parts(t){if(t.includes(' / '))return t.split(' / ');if(t.length>70)return [t];
  let p=(t.match(/[^.?!]+[.?!]+[”’"']?\s*|[^.?!]+$/g)||[t]).map(x=>x.trim()).filter(Boolean);
  if(p.length<2){const c=t.split(/,\s+/);if(c.length>1)p=c.map((x,i)=>i<c.length-1?x+',':x)}
  return p}
function show(x){
  cur=x;const b=BK[x.n],meta=[b.a,x.p].filter(Boolean).join(' · ');
  card.style.setProperty('--cb',b.c[0]);card.style.setProperty('--cs',b.c[1]);card.style.setProperty('--ca',b.c[2]);
  card.innerHTML=`<div class="db"><i></i>고궁독서</div><div class="dq"><span class="m" aria-hidden="true">“</span><p style="font-size:max(15px,${(size(x.t.length)/10.8).toFixed(2)}cqw)">${parts(x.t).map(l=>`<span>${esc(l)}</span>`).join('')}</p></div>`+
    `<div class="ds">${b.i?`<img src="${BASE}covers/${x.n}.jpg" alt="">`:''}<div><b>${esc(b.t)}</b>${meta?`<span>${esc(meta)}</span>`:''}</div><small>kogung.com</small></div>`;
  $('dbook').href=HOME?'#book-'+x.n:'/b/'+x.n+'/';wrapEl.hidden=false;
  card.classList.remove('in');void card.offsetWidth;card.classList.add('in');
  blob=null;const j=++job;render(x).then(bl=>{if(j===job)blob=bl}).catch(()=>{});
}
// 첫 화면 창의 단계: choose(마음 고르기) → crack(쿠키가 깨지는 동안) → result(문장 카드)
// re: '다시 뽑기'로 쿠키를 한 번 더 깰 때 — 고른 마음은 그대로 두고, 창 높이도 그대로 잡아 둬요
function stage(s,re){if(!HOME)return;const r=s==='result',h=r||!!re,pn=ovd.firstElementChild;pn.style.minHeight=re?pn.offsetHeight+'px':'';
  ovd.dataset.s=s;$('flead').hidden=h;chips.hidden=h;$('fpick').hidden=!h;ck.hidden=r;wrapEl.hidden=!r;
  ck.classList.remove('crack');if(s==='crack'){void ck.offsetWidth;ck.classList.add('crack')}}
function draw(again){const x=pick(th);if(window.gtag)gtag('event','line_draw',again?{theme:th||'all',again:1}:{theme:th||'all'});
  if(!HOME){show(x);return}
  clearTimeout(timer);stage('crack',again);timer=setTimeout(()=>{show(x);stage('result')},still()?0:980)}
chips.addEventListener('click',e=>{const t=e.target.closest('[data-th]');if(!t)return;th=t.dataset.th;
  [...chips.children].forEach(c=>c.setAttribute('aria-pressed',c===t));
  if(HOME)$('dpick').textContent=t.textContent;draw();
  if(!HOME)wrapEl.scrollIntoView({block:'nearest',behavior:still()?'auto':'smooth'})});
$('again').addEventListener('click',()=>draw(1));
$('save').addEventListener('click',async()=>{if(!cur)return;const btn=$('save');btn.disabled=true;
  try{const bl=blob||await render(cur);if(!bl)throw 0;const name='고궁독서-문장.jpg',f=new File([bl],name,{type:'image/jpeg'});
    if(window.gtag)gtag('event','line_save',{book_no:cur.n});
    if(matchMedia('(pointer:coarse)').matches&&navigator.canShare&&navigator.canShare({files:[f]})){try{await navigator.share({files:[f]});return}catch(e){if(e&&e.name==='AbortError')return}}
    const a=document.createElement('a'),u=URL.createObjectURL(bl);a.href=u;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),5000);
  }catch(e){btn.textContent='저장하지 못했어요';setTimeout(()=>{btn.textContent='이미지로 저장'},2500)}finally{btn.disabled=false}});

// ── 캔버스로 같은 카드 그리기 (1080×1350)
const loadImg=src=>new Promise(res=>{const i=new Image();i.onload=()=>res(i);i.onerror=()=>res(null);i.src=src});
async function fonts(txt){try{await Promise.race([Promise.all([document.fonts.load('500 56px "IBM Plex Sans KR"',txt),document.fonts.load('600 34px "IBM Plex Sans KR"',txt),document.fonts.load('600 30px "Pretendard Variable"',txt+'고궁독서kogung.com')]),new Promise(r=>setTimeout(r,2500))])}catch(e){}}
function wrap1(g,para,maxW){const out=[];let line='';
  for(const w of para.split(' ')){const t=line?line+' '+w:w;
    if(g.measureText(t).width<=maxW){line=t;continue}
    if(line)out.push(line);
    if(g.measureText(w).width>maxW){let c='';for(const ch of w){if(g.measureText(c+ch).width>maxW){out.push(c);c=ch}else c+=ch}line=c}else line=w}
  if(line)out.push(line);return out}
// 두세 줄로 넘어가는 대목은 줄 길이를 고르게: 줄 수가 늘지 않는 가장 좁은 폭으로 다시 나눠요
function wrapBal(g,para,maxW){const base=wrap1(g,para,maxW);if(base.length<2||base.length>4)return base;
  let lo=maxW*.45,hi=maxW;for(let i=0;i<12;i++){const mid=(lo+hi)/2;if(wrap1(g,para,mid).length<=base.length)hi=mid;else lo=mid}
  return wrap1(g,para,hi)}
function wrap(g,text,maxW){return parts(text).flatMap(p=>wrapBal(g,p,maxW))}
function layout(g,t,maxW,room){let fs=size(t.length),lines;
  for(;;){g.font='500 '+fs+'px '+SER;lines=wrap(g,t,maxW);if(lines.length*fs*1.62+90<=room||fs<=24)break;fs-=2}
  return {fs,lines}}
function clip(g,t,maxW){if(g.measureText(t).width<=maxW)return t;while(t.length>1&&g.measureText(t+'…').width>maxW)t=t.slice(0,-1);return t+'…'}
function rr(g,x,y,w,h,r){g.beginPath();g.moveTo(x+r,y);g.arcTo(x+w,y,x+w,y+h,r);g.arcTo(x+w,y+h,x,y+h,r);g.arcTo(x,y+h,x,y,r);g.arcTo(x,y,x+w,y,r);g.closePath()}
async function render(x){
  const b=BK[x.n],W=1080,H=1350,P=96,cv=document.createElement('canvas');cv.width=W;cv.height=H;const g=cv.getContext('2d');
  const meta=[b.a,x.p].filter(Boolean).join(' · ');
  await fonts(x.t+b.t+meta);
  g.fillStyle=b.c[0];g.fillRect(0,0,W,H);
  g.fillStyle=b.c[2];g.beginPath();g.arc(P+8,112,8,0,7);g.fill();
  g.fillStyle=INK;g.textBaseline='middle';g.font='800 30px '+SAN;g.fillText('고궁독서',P+30,113);
  g.textBaseline='alphabetic';
  const fb=H-88,cov=b.i?await loadImg(BASE+'covers/'+x.n+'.jpg'):null;let fx=P;
  if(cov){const cw=150,ch=Math.min(236,cw*cov.height/cov.width);
    g.save();g.shadowColor='rgba(0,0,0,.55)';g.shadowBlur=36;g.shadowOffsetY=18;g.fillStyle='#000';rr(g,P,fb-ch,cw,ch,4);g.fill();g.restore();
    g.save();rr(g,P,fb-ch,cw,ch,4);g.clip();g.drawImage(cov,P,fb-ch,cw,ch);g.restore();fx=P+cw+30}
  g.fillStyle=b.c[1];g.font='600 24px '+SAN;const site='kogung.com',sw=g.measureText(site).width;g.fillText(site,W-P-sw,fb-4);
  const tw=W-P-sw-28-fx;
  if(meta){g.font='400 26px '+SAN;g.fillText(clip(g,meta,tw),fx,fb-4)}
  g.fillStyle=INK;g.font='600 34px '+SER;const tl=wrap1(g,b.t,tw).slice(0,2);
  tl.forEach((l,i)=>g.fillText(l,fx,fb-4-(meta?42:0)-(tl.length-1-i)*44));
  const top=190,bot=fb-280,maxW=W-2*P,{fs,lines}=layout(g,x.t,maxW,bot-top);
  const lh=fs*1.62,y=top+(bot-top-(lines.length*lh+90))/2;
  g.fillStyle=b.c[2];g.font='600 150px '+SER;g.fillText('“',P-6,y+112);
  g.fillStyle=INK;g.font='500 '+fs+'px '+SER;lines.forEach((l,i)=>g.fillText(l,P,y+90+lh*(i+.72)));
  return new Promise(res=>cv.toBlob(res,'image/jpeg',.92));
}
window.__drawTest={render,pick,show,layout,SER,D};

if(HOME){
  // 첫 화면: '문장 뽑기'를 누르면 창이 열려요. 주소 끝이 #pick이면 바로 열리고, 뒤로 가기로 닫혀요.
  let from=null;
  const openDraw=()=>{if(!ovd.hidden)return;from=document.activeElement;ovd.hidden=false;document.body.classList.add('lock');stage('choose');
    [...chips.children].forEach(c=>c.setAttribute('aria-pressed','false'));const pn=ovd.firstElementChild;pn.tabIndex=-1;pn.focus({preventScroll:true});
    if(window.gtag)gtag('event','line_open')};
  const closeDraw=()=>{if(ovd.hidden)return;clearTimeout(timer);ovd.hidden=true;const o=$('ov');if(!o||o.hidden)document.body.classList.remove('lock');
    if(from&&from.focus&&document.contains(from))from.focus({preventScroll:true})};
  const shutDraw=()=>{closeDraw();if(location.hash==='#pick'){try{history.replaceState(null,'',location.pathname+location.search)}catch(e){}}};
  const sync=()=>{location.hash==='#pick'?openDraw():closeDraw()};
  document.addEventListener('click',e=>{if(e.target.closest('#drawopen')){e.preventDefault();location.hash='#pick';return}
    if(e.target===ovd||e.target.closest('#drawx'))shutDraw()});
  $('dback').addEventListener('click',()=>{clearTimeout(timer);stage('choose')});
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!ovd.hidden)shutDraw()});
  addEventListener('hashchange',sync);sync();
}else{
  // /lines/: 주소 끝에 #draw-위로 처럼 고민이 붙어 있으면 바로 한 장 뽑아요
  const m=decodeURIComponent(location.hash).match(/^#draw-(.+)$/);if(m){const t=[...chips.children].find(c=>c.dataset.th===m[1]);if(t)t.click()}
}
})();
