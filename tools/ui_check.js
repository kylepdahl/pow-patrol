// Layout check for every main page: full-page screenshots plus a report of overlapping or clipped text, parts
// running off the right edge, sideways scrolling, the end of the page stuck under a bottom bar, phone buttons
// under 40 px tall, and console errors. 6 widths (375, 390, 430, 768, 1280, 1440) x light and dark.
// Run before every push that changes the look:  python3 -m http.server 8765 -d site  then
//   node tools/ui_check.js http://localhost:8765/ /tmp/ui [pages...]      (exit code 1 if anything is found)
// Needs Playwright (npm i playwright; npx playwright install chromium).
let chromium,launch={};
try{({chromium}=require('playwright'))}catch(e){({chromium}=require('/opt/node-tools/node_modules/playwright'))}
try{const m=require('@sparticuz/chromium'),sp=m.default||m;launch=async()=>({executablePath:await sp.executablePath(),args:sp.args.filter(a=>!a.startsWith('--headless')&&a!=='--single-process'),headless:true})}catch(e){launch=async()=>({headless:true})}
const fs=require('fs');
const [,,base,out,...only]=process.argv;
const PAGES=only.length?only:['index.html','snow/alta-ut.html','snow/sundance-ut.html','state/ut.html','map.html','about.html','terms.html','privacy.html','index.html#board'];
const WIDTHS=[375,390,430,768,1280,1440];
const CHECK=()=>{
  const vw=document.documentElement.clientWidth, issues=[];
  const vis=e=>{const s=getComputedStyle(e);if(s.visibility==='hidden'||s.display==='none'||+s.opacity===0)return false;const r=e.getBoundingClientRect();return r.width>1&&r.height>1};
  const fixedAnc=e=>{for(let x=e;x;x=x.parentElement){const p=getComputedStyle(x).position;if(p==='fixed'||p==='sticky')return x}return null};
  const name=e=>{let s=e.tagName.toLowerCase();if(e.id)s+='#'+e.id;if(e.className&&typeof e.className==='string')s+='.'+e.className.trim().split(/\s+/).slice(0,2).join('.');const t=(e.innerText||e.getAttribute('aria-label')||'').trim().replace(/\s+/g,' ').slice(0,30);return s+(t?' "'+t+'"':'')};
  if(document.documentElement.scrollWidth>vw+1)issues.push({k:'hscroll',d:`page is ${document.documentElement.scrollWidth}px wide in a ${vw}px window`});
  // leaf boxes: elements with their own text, plus controls and media
  const all=[...document.body.querySelectorAll('*')].filter(e=>!e.closest('svg')||e.tagName==='svg');
  const leaves=all.filter(e=>{if(!vis(e))return false;if(e.closest('[aria-hidden="true"]')&&e.tagName!=='svg')return false;{const d=e.closest('details:not([open])');if(d&&!e.closest('summary'))return false}if(e.closest('#mapw,.mapw,.leaflet-container,.maplibregl-map,#map'))return false;
    const own=[...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim());return own||/^(IMG|svg|BUTTON|INPUT|SELECT|TEXTAREA|CANVAS)$/.test(e.tagName)});
  // clip each box to its scrolling ancestors: rows scrolled out of a list's view are hidden, not overlapping
  const clip=e=>{let r=e.getBoundingClientRect(),L=r.left,T=r.top,R=r.right,B=r.bottom;for(let x=e.parentElement;x&&x!==document.body;x=x.parentElement){const s=getComputedStyle(x);
    if(/(auto|scroll|hidden)/.test(s.overflowY)&&/(auto|scroll|hidden)/.test(s.overflowX)){const q=x.getBoundingClientRect();L=Math.max(L,q.left);T=Math.max(T,q.top);R=Math.min(R,q.right);B=Math.min(B,q.bottom)}}
    return {left:L,top:T,right:R,bottom:B}};
  const boxes=leaves.map(e=>({e,r:clip(e),f:fixedAnc(e)})).filter(b=>b.r.right-b.r.left>1&&b.r.bottom-b.r.top>1);
  for(const b of boxes){ // off the right edge
    if(b.r.right>vw+1&&!b.e.closest('.sec,.scrollx,[data-scrollx]')){let sc=false;for(let x=b.e.parentElement;x;x=x.parentElement){const o=getComputedStyle(x).overflowX;if(o==='auto'||o==='scroll'){sc=true;break}}if(!sc)issues.push({k:'offscreen',d:name(b.e)+` right edge ${Math.round(b.r.right)} > ${vw}`})}
    const s=getComputedStyle(b.e); // clipped text
    if(b.e.scrollWidth>b.e.clientWidth+2&&(s.overflow==='hidden'||s.overflowX==='hidden')&&s.textOverflow!=='ellipsis'&&b.e.clientWidth>0)issues.push({k:'clipped',d:name(b.e)});
  }
  for(let i=0;i<boxes.length;i++)for(let j=i+1;j<boxes.length;j++){const a=boxes[i],b=boxes[j];
    if(a.e.contains(b.e)||b.e.contains(a.e))continue; if((a.f||null)!==(b.f||null))continue;
    const ox=Math.min(a.r.right,b.r.right)-Math.max(a.r.left,b.r.left),oy=Math.min(a.r.bottom,b.r.bottom)-Math.max(a.r.top,b.r.top);
    if(ox>3&&oy>3)issues.push({k:'overlap',d:name(a.e)+'  ×  '+name(b.e)+` (${Math.round(ox)}x${Math.round(oy)})`});}
  return issues};

// the end of the page must not stay hidden under a bar fixed to the bottom (tab bar, cookie bar)
const END=()=>{const vh=innerHeight,iss=[];const vis=e=>{const s=getComputedStyle(e);if(s.visibility==='hidden'||s.display==='none')return false;const r=e.getBoundingClientRect();return r.width>1&&r.height>1};
  const fixed=[...document.querySelectorAll('body *')].filter(e=>getComputedStyle(e).position==='fixed'&&vis(e)).map(e=>({e,r:e.getBoundingClientRect()})).filter(x=>x.r.bottom>=vh-2&&x.r.top>vh/2);
  if(!fixed.length)return iss;
  const leaves=[...document.body.querySelectorAll('*')].filter(e=>vis(e)&&!fixed.some(f=>f.e.contains(e))&&!e.closest('svg,details:not([open]) > :not(summary),[aria-hidden="true"]')&&[...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim()));
  if(!leaves.length)return iss;const rs=leaves.map(e=>({e,r:e.getBoundingClientRect()}));const last=Math.max(...rs.map(x=>x.r.bottom));
  for(const x of rs.filter(x=>x.r.bottom>last-30))for(const f of fixed){const ox=Math.min(x.r.right,f.r.right)-Math.max(x.r.left,f.r.left),oy=Math.min(x.r.bottom,f.r.bottom)-Math.max(x.r.top,f.r.top);
    if(ox>2&&oy>2){iss.push({k:'covered',d:'end of page "'+x.e.innerText.trim().slice(0,30)+'" stays under '+(f.e.id||f.e.className)});break}}
  return iss};
// phone tap targets: buttons, menus and button-style links at least 40 px tall
const TAP=()=>{const iss=[];const sel='button,select,input:not([type=hidden]),summary,.tb a,.sec a,.nl a,.rl a,.pill,.chips a,.seg button,.save,.x,.abs,.cookie button';
  for(const e of document.querySelectorAll(sel)){const s=getComputedStyle(e);if(s.display==='none'||s.visibility==='hidden'||e.closest('[hidden],details:not([open]) > :not(summary),.maplibregl-map'))continue;const r=e.getBoundingClientRect();if(r.width<1||r.height<1)continue;
    if(r.height<40-0.5)iss.push({k:'tap',d:e.tagName.toLowerCase()+'.'+(e.className||'')+' "'+(e.innerText||e.getAttribute('aria-label')||'').trim().slice(0,24)+'" '+Math.round(r.width)+'x'+Math.round(r.height)})}
  return iss};
(async()=>{const b=await chromium.launch(await launch());
const rep={};fs.mkdirSync(out,{recursive:true});
for(const dark of [false,true])for(const w of WIDTHS){
  const m=w<700;const ctx=await b.newContext({viewport:{width:w,height:m?844:900},deviceScaleFactor:1,isMobile:m,hasTouch:m,colorScheme:dark?'dark':'light'});
  await ctx.addInitScript(()=>{try{localStorage.setItem('fav',JSON.stringify(['alta-ut','brighton-ut','jackson-hole-wy']))}catch(e){}});
  const pg=await ctx.newPage();const errs=[];pg.on('pageerror',e=>errs.push(e.message));pg.on('console',x=>{if(x.type()==='error')errs.push(x.text())});
  for(const p of PAGES){const key=`${p}@${w}${dark?'-dark':''}`;errs.length=0;
    await pg.goto(base+p,{waitUntil:'load'});await pg.waitForTimeout(1500);
    const iss=await pg.evaluate(CHECK);if(w<700)iss.push(...await pg.evaluate(TAP));await pg.evaluate(()=>scrollTo(0,1e7));await pg.waitForTimeout(200);iss.push(...await pg.evaluate(END));await pg.evaluate(()=>scrollTo(0,0));if(errs.length)iss.push(...errs.map(d=>({k:'console',d})));
    rep[key]=iss;const f=`${out}/${p.replace(/[\/#.]/g,'_')}-${w}${dark?'-dark':''}.jpg`;
    await pg.screenshot({path:f,fullPage:true,type:'jpeg',quality:60});}
  await ctx.close();}
fs.writeFileSync(out+'/report.json',JSON.stringify(rep,null,1));
let n=0;for(const[k,v]of Object.entries(rep)){if(v.length){n+=v.length;console.log(k,v.length);for(const i of v.slice(0,6))console.log('   ',i.k,i.d)}}
console.log('TOTAL issues',n);await b.close();process.exit(n?1:0)})();
