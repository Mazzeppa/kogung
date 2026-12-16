// 마음으로 문장 뽑기 — 첫 화면 '오늘의 문장' 카드(homeUI)와 /lines/ 페이지(linesUI) 두 곳에서 같이 써요.
// build_site.py가 __DRAW__(문장)·__BOOKS__(책)·__BASE__(표지 경로 앞부분)를 채워 넣어요.
// 고른 마음에 맞는 문장을 하나 뽑고, 1080×1350 카드 이미지를 캔버스로 그려 저장·공유해요.
// 인스타 스토리용(1080×1920)도 같은 그림으로 그려요. 위아래 250px은 스토리 화면의 이름·답장 칸에 가려지니 비워 둬요.
(()=>{
const D=__DRAW__,BK=__BOOKS__,BASE='__BASE__';
const TH=[['위로','지쳤어요'],['나','흔들려요'],['관계','외로워요'],['일','버거워요'],['삶','허무해요'],['세상','답답해요'],['글','막막해요']];
const $=id=>document.getElementById(id),esc=s=>String(s||'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
if(!D.length)return;
const SER='"IBM Plex Sans KR","Pretendard Variable",Pretendard,-apple-system,"Apple SD Gothic Neo","Noto Sans KR",sans-serif',SAN='"Pretendard Variable",Pretendard,-apple-system,"Apple SD Gothic Neo","Noto Sans KR",sans-serif';
const INK='#f7f4ee',still=()=>matchMedia('(prefers-reduced-motion:reduce)').matches;
const size=n=>n<=22?76:n<=45?64:n<=75?56:n<=110?50:n<=150?44:n<=200?38:34;
const seen={};
// 같은 마음 안에서는 한 바퀴 다 나올 때까지 겹치지 않게
function pick(k){let pool=D.filter(x=>!k||x.g.includes(k));if(!pool.length)pool=D;const s=seen[k]||(seen[k]=[]);if(s.length>=pool.length)s.length=0;let x;do{x=pool[Math.floor(Math.random()*pool.length)]}while(s.includes(x));s.push(x);return x}
// 시는 ' / '에서, 짧은 문장은 문장 끝(없으면 쉼표)에서 먼저 나눠요
function parts(t){if(t.includes(' / '))return t.split(' / ');if(t.length>70)return [t];
  let p=(t.match(/[^.?!]+[.?!]+[”’"']?\s*|[^.?!]+$/g)||[t]).map(x=>x.trim()).filter(Boolean);
  if(p.length<2){const c=t.split(/,\s+/);if(c.length>1)p=c.map((x,i)=>i<c.length-1?x+',':x)}
  return p}
async function save(btn,x,bl,st){if(!x)return;const o=btn.textContent;btn.disabled=true;
  try{bl=bl||await render(x,st);if(!bl)throw 0;const name=st?'고궁독서-문장-스토리.jpg':'고궁독서-문장.jpg',f=new File([bl],name,{type:'image/jpeg'});
    if(window.gtag)gtag('event','line_save',{book_no:x.n,size:st?'story':'post'});
    if(matchMedia('(pointer:coarse)').matches&&navigator.canShare&&navigator.canShare({files:[f]})){try{await navigator.share({files:[f]});return}catch(e){if(e&&e.name==='AbortError')return}}
    const a=document.createElement('a'),u=URL.createObjectURL(bl);a.href=u;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),5000);
  }catch(e){btn.textContent='저장하지 못했어요';setTimeout(()=>{btn.textContent=o},2500)}finally{btn.disabled=false}}

// ── 캔버스로 카드 그리기 (1080×1350, 스토리는 1080×1920, 표지에서 딴 바탕색)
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
async function render(x,st){
  // st: 스토리용. 위아래 S만큼 비우고 나머지 배치는 게시물 카드와 같아요
  const b=BK[x.n],W=1080,H=st?1920:1350,S=st?250:0,P=96,cv=document.createElement('canvas');cv.width=W;cv.height=H;const g=cv.getContext('2d');
  const meta=[b.a,x.p].filter(Boolean).join(' · ');
  await fonts(x.t+b.t+meta);
  g.fillStyle=b.c[0];g.fillRect(0,0,W,H);
  g.fillStyle=b.c[2];g.beginPath();g.arc(P+8,112+S,8,0,7);g.fill();
  g.fillStyle=INK;g.textBaseline='middle';g.font='800 30px '+SAN;g.fillText('고궁독서',P+30,113+S);
  g.textBaseline='alphabetic';
  const fb=H-88-S,cov=b.i?await loadImg(BASE+'covers/'+x.n+'.jpg'):null;let fx=P;
  if(cov){const cw=150,ch=Math.min(236,cw*cov.height/cov.width);
    g.save();g.shadowColor='rgba(0,0,0,.55)';g.shadowBlur=36;g.shadowOffsetY=18;g.fillStyle='#000';rr(g,P,fb-ch,cw,ch,4);g.fill();g.restore();
    g.save();rr(g,P,fb-ch,cw,ch,4);g.clip();g.drawImage(cov,P,fb-ch,cw,ch);g.restore();fx=P+cw+30}
  g.fillStyle=b.c[1];g.font='600 24px '+SAN;const site='kogung.com',sw=g.measureText(site).width;g.fillText(site,W-P-sw,fb-4);
  const tw=W-P-sw-28-fx;
  if(meta){g.font='400 26px '+SAN;g.fillText(clip(g,meta,tw),fx,fb-4)}
  g.fillStyle=INK;g.font='600 34px '+SER;const tl=wrap1(g,b.t,tw).slice(0,2);
  tl.forEach((l,i)=>g.fillText(l,fx,fb-4-(meta?42:0)-(tl.length-1-i)*44));
  const top=190+S,bot=fb-280,maxW=W-2*P,{fs,lines}=layout(g,x.t,maxW,bot-top);
  const lh=fs*1.62,y=top+(bot-top-(lines.length*lh+90))/2;
  g.fillStyle=b.c[2];g.font='600 150px '+SER;g.fillText('“',P-6,y+112);
  g.fillStyle=INK;g.font='500 '+fs+'px '+SER;lines.forEach((l,i)=>g.fillText(l,P,y+90+lh*(i+.72)));
  return new Promise(res=>cv.toBlob(res,'image/jpeg',.92));
}
window.__drawTest={render,pick,layout,SER,D};

// ── 첫 화면: '오늘의 문장' 카드 안에서 마음을 고르고 '문장 뽑기'를 누르면, 쿠키가 깨지고 그 자리에 문장이 나와요
function homeUI(){
  const box=$('tchips'),btn=$('tdraw'),zone=$('tq'),q=$('tquote'),lab=$('tlab'),src=$('tsrc'),sv=$('tsave'),ss=$('tstory'),ck=$('cookie');
  if(!box||!btn||!zone||!q)return;
  let th='',cur=null,blob=null,sblob=null,job=0,timer=0;
  // 문장 바탕을 그 책 표지에서 딴 색으로
  const hero=$('thero'),tint=no=>{const b=BK[no];if(hero&&b)['--cb','--cs','--ca'].forEach((k,i)=>hero.style.setProperty(k,b.c[i]))};
  if(src)tint(src.dataset.no);
  // 하루 세 번까지: 이 기기(브라우저)에 오늘 날짜와 뽑은 횟수를 적어 둬요. 자정이 지나면 다시 세 번.
  const MAX=3,KEY='kg-draw',day=()=>{const n=new Date();return n.getFullYear()+'-'+(n.getMonth()+1)+'-'+n.getDate()};
  let mem=0;
  const used=()=>{try{const v=JSON.parse(localStorage.getItem(KEY)||'null');return v&&v.d===day()?Math.max(mem,+v.n||0):mem}catch(e){return mem}};
  const spend=()=>{mem=used()+1;try{localStorage.setItem(KEY,JSON.stringify({d:day(),n:mem}))}catch(e){}};
  const meter=()=>{const left=Math.max(0,MAX-used()),done=left<1;$('tleft').textContent=done?'':'남은 쿠키 '+left+'개';
    $('tmsg').textContent=done?'오늘 쿠키 세 개를 다 깼어요':'마음을 고르고 문장을 뽑아 보세요';
    btn.disabled=done;$('tpick').classList.toggle('done',done);if(done)btn.querySelector('span').textContent='내일 다시 오세요';return !done};
  btn.insertAdjacentHTML('beforebegin',TH.map(([k,l])=>`<button type="button" class="tc" data-th="${k}" aria-pressed="false">${l}</button>`).join(''));
  $('tpick').hidden=false;meter();
  const reveal=x=>{cur=x;const b=BK[x.n],l=(TH.find(([k])=>k===th)||[])[1];
    lab.textContent=l?'뽑은 문장 · '+l:'뽑은 문장';tint(x.n);
    q.innerHTML=x.t.split(' / ').map(esc).join('<br>');
    if(src){src.dataset.no=x.n;src.textContent=b.t+(x.p?' · '+x.p:'');src.hidden=false}
    if(sv)sv.hidden=false;if(ss)ss.hidden=false;btn.querySelector('span').textContent='다시 뽑기';meter();
    zone.classList.remove('cracking');ck.classList.remove('crack');q.classList.remove('in');void q.offsetWidth;q.classList.add('in');
    blob=sblob=null;const j=++job;render(x).then(bl=>{if(j===job)blob=bl}).catch(()=>{});render(x,1).then(bl=>{if(j===job)sblob=bl}).catch(()=>{})};
  const draw=()=>{if(!meter())return;const x=pick(th);spend();btn.disabled=true;if(window.gtag)gtag('event','line_draw',{theme:th||'all',again:cur?1:0});
    clearTimeout(timer);if(!zone.style.minHeight)zone.style.minHeight=zone.offsetHeight+'px'; // 짧은 문장이 나와도 카드가 줄어들지 않게
    if(still()){reveal(x);return}
    zone.classList.add('cracking');ck.classList.remove('crack');void ck.offsetWidth;ck.classList.add('crack');timer=setTimeout(()=>reveal(x),950)};
  box.addEventListener('click',e=>{const c=e.target.closest('.tc');
    if(c){const on=c.getAttribute('aria-pressed')!=='true';box.querySelectorAll('.tc').forEach(o=>o.setAttribute('aria-pressed',o===c&&on));th=on?c.dataset.th:'';return}
    if(e.target.closest('#tdraw'))draw()});
  if(sv)sv.addEventListener('click',()=>save(sv,cur,blob));
  if(ss)ss.addEventListener('click',()=>save(ss,cur,sblob,1));
  // 주소 끝이 #pick이면 카드가 보이게 내려가요
  const go=()=>{if(location.hash==='#pick')$('tday').scrollIntoView({block:'center',behavior:still()?'auto':'smooth'})};
  addEventListener('hashchange',go);go();
}

// ── /lines/ 페이지: 마음을 누르면 바로 표지색 카드 한 장
function linesUI(){
  const chips=$('chips'),card=$('dcard'),wrapEl=$('dwrap');
  let cur=null,th='',blob=null,sblob=null,job=0;
  chips.innerHTML=[...TH,['','그냥 한 문장']].map(([k,l])=>`<button type="button" data-th="${k}" aria-pressed="false">${l}</button>`).join('');
  const show=x=>{cur=x;const b=BK[x.n],meta=[b.a,x.p].filter(Boolean).join(' · ');
    card.style.setProperty('--cb',b.c[0]);card.style.setProperty('--cs',b.c[1]);card.style.setProperty('--ca',b.c[2]);
    card.innerHTML=`<div class="db"><i></i>고궁독서</div><div class="dq"><span class="m" aria-hidden="true">“</span><p style="font-size:max(15px,${(size(x.t.length)/10.8).toFixed(2)}cqw)">${parts(x.t).map(l=>`<span>${esc(l)}</span>`).join('')}</p></div>`+
      `<div class="ds">${b.i?`<img src="${BASE}covers/${x.n}.jpg" alt="">`:''}<div><b>${esc(b.t)}</b>${meta?`<span>${esc(meta)}</span>`:''}</div><small>kogung.com</small></div>`;
    $('dbook').href='/b/'+x.n+'/';wrapEl.hidden=false;
    blob=sblob=null;const j=++job;render(x).then(bl=>{if(j===job)blob=bl}).catch(()=>{});render(x,1).then(bl=>{if(j===job)sblob=bl}).catch(()=>{})};
  const draw=again=>{show(pick(th));if(window.gtag)gtag('event','line_draw',{theme:th||'all',again:again?1:0})};
  chips.addEventListener('click',e=>{const t=e.target.closest('[data-th]');if(!t)return;th=t.dataset.th;
    [...chips.children].forEach(c=>c.setAttribute('aria-pressed',c===t));draw();
    wrapEl.scrollIntoView({block:'nearest',behavior:still()?'auto':'smooth'})});
  $('again').addEventListener('click',()=>draw(1));
  $('save').addEventListener('click',()=>save($('save'),cur,blob));
  if($('savest'))$('savest').addEventListener('click',()=>save($('savest'),cur,sblob,1));
  // 주소 끝에 #draw-위로 처럼 마음이 붙어 있으면 바로 한 장 뽑아요
  const m=decodeURIComponent(location.hash).match(/^#draw-(.+)$/);if(m){const t=[...chips.children].find(c=>c.dataset.th===m[1]);if(t)t.click()}
}

if($('tpick'))homeUI();else if($('chips')&&$('dcard'))linesUI();
})();
