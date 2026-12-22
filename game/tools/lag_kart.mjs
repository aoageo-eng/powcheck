// Lager kartdata.js fra Natural Earth (via world-atlas). Kjør: node lag_kart.mjs <mappe med node_modules>
import fs from 'fs'; import {createRequire} from 'module'; import path from 'path';
import {W,H,LAT_TOP,RANGES,toXY} from '../geo.js';
const base=path.resolve(process.argv[2]||'.'), req=createRequire(base+'/x.js');
const topo=JSON.parse(fs.readFileSync(base+'/node_modules/world-atlas/land-50m.json'));
const geo=req('topojson-client').feature(topo,topo.objects.land);
const mil=l=>1.25*Math.log(Math.tan(Math.PI/4+.4*l*Math.PI/180));
const px=([lo,la])=>[(lo+180)/360*W,(mil(LAT_TOP)-mil(la))*W/(2*Math.PI)];
const t=new Uint8Array(W*H), S=3, hit=new Uint8Array(W*H);
const edges=[];
for(const f of geo.features??[geo]) for(const poly of f.geometry.type==='Polygon'?[f.geometry.coordinates]:f.geometry.coordinates)
  for(const r of poly){let o=0; const q=r.map(px); // følg ringen over datolinjen og tegn den tre ganger
    for(let i=1;i<q.length;i++){const a=[q[i-1][0]+o,q[i-1][1]]; const d=q[i][0]-q[i-1][0]; if(d>W/2)o-=W; else if(d<-W/2)o+=W;
      const b=[q[i][0]+o,q[i][1]]; if(a[1]!==b[1]) for(const s of [-W,0,W]) edges.push([[a[0]+s,a[1]],[b[0]+s,b[1]]]);}}
for(let sy=0;sy<H*S;sy++){const y=(sy+.5)/S,xs=[];
  for(const [a,b] of edges) if((a[1]>y)!==(b[1]>y)) xs.push(a[0]+(y-a[1])/(b[1]-a[1])*(b[0]-a[0]));
  xs.sort((a,b)=>a-b);
  for(let i=0;i+1<xs.length;i+=2) for(let sx=Math.ceil(xs[i]*S-.5);sx<=xs[i+1]*S-.5;sx++){const x=(sx/S)|0; if(x>=0&&x<W) hit[(sy/S|0)*W+x]++;}}
for(let i=0;i<t.length;i++) t[i]=hit[i]>=4?1:0;
// fjern småøyer
const seen=new Uint8Array(W*H);
for(let i=0;i<t.length;i++) if(t[i]&&!seen[i]){const q=[i];seen[i]=1;for(let k=0;k<q.length;k++){const c=q[k],x=c%W;for(const n of [x?c-1:-1,x<W-1?c+1:-1,c-W,c+W]) if(n>=0&&n<t.length&&t[n]&&!seen[n]){seen[n]=1;q.push(n);}} if(q.length<6) for(const c of q) t[c]=0;}
// fjell med ujevn kant
const noise=(x,y)=>{const s=Math.sin(x*12.9898+y*78.233)*43758.5453;return s-Math.floor(s)};
const sm=(x,y,k)=>{const X=Math.floor(x/k),Y=Math.floor(y/k),u=x/k-X,v=y/k-Y;return (noise(X,Y)*(1-u)+noise(X+1,Y)*u)*(1-v)+(noise(X,Y+1)*(1-u)+noise(X+1,Y+1)*u)*v};
for(const [w,h,...pts] of RANGES) for(let p=1;p<pts.length;p++){const a=toXY(...pts[p-1]),b=toXY(...pts[p]),L=Math.hypot(b[0]-a[0],b[1]-a[1]);
  const R=w+3; for(let y=Math.max(0,Math.min(a[1],b[1])-R);y<=Math.min(H-1,Math.max(a[1],b[1])+R);y++) for(let x=Math.max(0,Math.min(a[0],b[0])-R);x<=Math.min(W-1,Math.max(a[0],b[0])+R);x++){
    const i=y*W+x;if(!t[i])continue; const k=L?Math.max(0,Math.min(1,((x-a[0])*(b[0]-a[0])+(y-a[1])*(b[1]-a[1]))/L/L)):0;
    const d=Math.hypot(x-a[0]-k*(b[0]-a[0]),y-a[1]-k*(b[1]-a[1]))/(.55+.9*sm(x,y,4));
    const v=d<w*.55?h:d<w*.95?2:1; if(v>t[i])t[i]=v;}}
const out=Buffer.alloc(Math.ceil(t.length/4)); t.forEach((v,i)=>out[i>>2]|=v<<((i&3)*2));
fs.writeFileSync(new URL('../kartdata.js',import.meta.url),'// Generert av tools/lag_kart.mjs. Kystlinjer: Natural Earth (public domain).\nexport default "'+out.toString('base64')+'";\n');
console.log('land',t.filter(v=>v).length,'fjell',t.filter(v=>v===3).length);
fs.writeFileSync('/tmp/kart.pgm',Buffer.concat([Buffer.from(`P5 ${W} ${H} 255\n`),Buffer.from(t.map(v=>v*80))]));
