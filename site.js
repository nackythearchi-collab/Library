/* niko_builds shared: helpers, HUD, cursor, live grid */
const $=id=>document.getElementById(id);
const esc=v=>String(v).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const toast=t=>{const el=$("toast");if(!el)return;el.textContent=t;el.classList.add("on");clearTimeout(toast.t);toast.t=setTimeout(()=>el.classList.remove("on"),1800)};
{
/* hud */
const pad=n=>String(n).padStart(2,"0");
const tick=()=>{const d=new Date();$("clk").textContent=`${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
 $("lat").textContent=(38.1544+(Math.random()-.5)*.002).toFixed(4);$("lng").textContent=(23.9667+(Math.random()-.5)*.002).toFixed(4)};
tick();setInterval(tick,1000);


/* cursor (delegated, works for content rendered later) */
const cur=$("cur");
if(cur&&matchMedia("(pointer:fine)").matches){
 const HOT="a,button,summary,label,.it,.as,.sw,.drop";
 addEventListener("pointermove",e=>{cur.style.left=e.clientX+"px";cur.style.top=e.clientY+"px"});
 document.addEventListener("pointerover",e=>cur.classList.toggle("on",!!e.target.closest(HOT)));
}

/* live grid + lightning */
const cv=$("fx"),cx=cv.getContext("2d"),G=44,still=matchMedia("(prefers-reduced-motion:reduce)").matches;
let W=0,H=0,dpr=1,mx=-999,my=-999,tx=-999,ty=-999,lx=0,ly=0,bolts=[],last=0,idle=0,run=true;
const size=()=>{dpr=Math.min(devicePixelRatio||1,2);W=innerWidth;H=innerHeight;cv.width=W*dpr;cv.height=H*dpr;cx.setTransform(dpr,0,0,dpr,0,0)};
size();addEventListener("resize",size);
const snap=v=>Math.round(v/G)*G;
const bolt=(x,y,power)=>{
 let px=snap(x),py=snap(y),pts=[[px,py]],dir=Math.floor(Math.random()*4),n=5+Math.floor(Math.random()*11*power);
 for(let i=0;i<n;i++){if(Math.random()<.45)dir=(dir+(Math.random()<.5?1:3))%4;
  px+=[G,0,-G,0][dir];py+=[0,G,0,-G][dir];pts.push([px,py])}
 bolts.push({pts,life:1,decay:.025+Math.random()*.03,hot:Math.random()<.35,w:power});
 if(bolts.length>18)bolts.shift();
};
const jag=(a,b,amp)=>{const out=[a];const steps=6;for(let i=1;i<steps;i++){const t=i/steps,x=a[0]+(b[0]-a[0])*t,y=a[1]+(b[1]-a[1])*t,o=(Math.random()-.5)*amp;out.push(a[0]===b[0]?[x+o,y]:[x,y+o])}out.push(b);return out};
addEventListener("pointermove",e=>{tx=e.clientX;ty=e.clientY;const d=Math.hypot(tx-lx,ty-ly);if(d>55&&!still){bolt(tx,ty,Math.min(1.4,d/160));lx=tx;ly=ty}});
addEventListener("pointerdown",e=>{if(still)return;for(let i=0;i<4;i++)bolt(e.clientX,e.clientY,1.4)});
document.addEventListener("pointerleave",()=>{tx=ty=-999});
document.addEventListener("visibilitychange",()=>{run=!document.hidden;if(run)requestAnimationFrame(draw)});
function lines(style){cx.strokeStyle=style;cx.beginPath();for(let x=.5;x<W;x+=G){cx.moveTo(x,0);cx.lineTo(x,H)}for(let y=.5;y<H;y+=G){cx.moveTo(0,y);cx.lineTo(W,y)}cx.stroke()}
function draw(t){
 if(!run)return;
 mx+= (tx-mx)*.12;my+=(ty-my)*.12;if(tx<-900){mx=my=-999}
 cx.clearRect(0,0,W,H);cx.lineWidth=1;
 lines("#141414");
 if(mx>-900){
  const r=cx.createRadialGradient(mx,my,0,mx,my,300);r.addColorStop(0,"rgba(255,255,255,.28)");r.addColorStop(.45,"rgba(255,140,90,.08)");r.addColorStop(1,"rgba(255,255,255,0)");
  lines(r);
  cx.fillStyle=r;for(let x=0;x<W+G;x+=G)for(let y=0;y<H+G;y+=G){const d=Math.hypot(x-mx,y-my);if(d<300)cx.fillRect(x-1.5,y-1.5,3,3)}
 }
 if(!still&&t-idle>4200){idle=t;bolt(Math.random()*W,Math.random()*H,.5)}
 cx.lineCap="round";cx.lineJoin="round";
 for(const b of bolts){
  const flick=b.life*(.55+Math.random()*.45);
  const path=[];for(let i=0;i<b.pts.length-1;i++){const seg=jag(b.pts[i],b.pts[i+1],b.hot?9:5);path.push(...(i?seg.slice(1):seg))}
  cx.beginPath();path.forEach(([x,y],i)=>i?cx.lineTo(x,y):cx.moveTo(x,y));
  cx.strokeStyle=`rgba(255,90,31,${.07*flick})`;cx.lineWidth=7*b.w;cx.stroke();
  cx.strokeStyle=`rgba(255,170,120,${.18*flick})`;cx.lineWidth=2.4;cx.stroke();
  cx.strokeStyle=`rgba(255,255,255,${.38*flick})`;cx.lineWidth=1;cx.stroke();
  const [ex,ey]=b.pts[b.pts.length-1];cx.fillStyle=`rgba(255,255,255,${.4*flick})`;cx.fillRect(ex-2,ey-2,4,4);
  b.life-=b.decay;
 }
 bolts=bolts.filter(b=>b.life>0);
 requestAnimationFrame(draw);
}
requestAnimationFrame(draw);
}
