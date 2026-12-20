import * as T from 'three';
import {OrbitControls} from 'three/examples/jsm/controls/OrbitControls.js';
const $=id=>document.getElementById(id);
const data=JSON.parse($('data').textContent),ws=data.wells,markers=data.markers,stage=$('stage'),canvas=$('gl');
const scene=new T.Scene();scene.background=new T.Color(0xeaf0f3);scene.fog=new T.Fog(0xeaf0f3,28,68);
const renderer=new T.WebGLRenderer({canvas,antialias:true,alpha:false,preserveDrawingBuffer:true});
renderer.setPixelRatio(Math.min(devicePixelRatio||1,2));renderer.outputColorSpace=T.SRGBColorSpace;renderer.toneMapping=T.ACESFilmicToneMapping;renderer.toneMappingExposure=1.28;
renderer.localClippingEnabled=true;renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap;
const camera=new T.PerspectiveCamera(40,1,.02,100);
const ctrl=new OrbitControls(camera,canvas);ctrl.enableDamping=true;ctrl.dampingFactor=.08;ctrl.minDistance=2.5;ctrl.maxDistance=48;ctrl.maxPolarAngle=Math.PI*.84;ctrl.enablePan=true;
const hemi=new T.HemisphereLight(0xf7fbff,0x879baa,2.15);scene.add(hemi);
const sun=new T.DirectionalLight(0xfff3df,3.3);sun.position.set(-5,11,7);sun.castShadow=true;sun.shadow.mapSize.set(2048,2048);sun.shadow.camera.left=-12;sun.shadow.camera.right=12;sun.shadow.camera.top=12;sun.shadow.camera.bottom=-12;sun.shadow.bias=-.0005;sun.shadow.normalBias=.02;scene.add(sun);
const rim=new T.DirectionalLight(0xc6e3ff,1.1);rim.position.set(8,5,-6);scene.add(rim);
function location(w,md){
 if(!w.path)return [w.x,w.y,w.datum-md];
 const p=w.path;let lo=0,hi=p.length-1;
 while(hi-lo>1){const mid=(hi+lo)>>1;if(p[mid][0]<=md)lo=mid;else hi=mid}
 const a=p[lo],b=p[hi],f=Math.max(0,Math.min(1,(md-a[0])/(b[0]-a[0])));
 return [1,2,3].map(i=>a[i]+f*(b[i]-a[i]));
}
const all=ws.flatMap(w=>w.path?w.path.map(p=>p.slice(1)):[location(w,w.top),location(w,w.base)]);
const xs=all.map(p=>p[0]),zs=all.map(p=>p[1]),lower=Math.min(...all.map(p=>p[2])),upper=Math.max(...all.map(p=>p[2]));
const ox=(Math.min(...xs)+Math.max(...xs))/2,oz=(Math.min(...zs)+Math.max(...zs))/2,oy=(lower+upper)/2;
const span=Math.max(10,Math.max(...xs)-Math.min(...xs),Math.max(...zs)-Math.min(...zs),(upper-lower)*.35);
const factor=10/span;
const pos=(w,md)=>{const [x,y,z]=location(w,md);return new T.Vector3((x-ox)*factor,(z-oy)*factor,-(y-oz)*factor)};
const geology=new T.Group();scene.add(geology);
const tracks=new T.Group();geology.add(tracks);tracks.visible=false;
const layers=[],labels=[],axisLabels=[],pickMeshes=[],textureCache=[];
const palettes=['#788c91','#c5a273','#a7aca2','#b78c61','#969bb1','#b79c88','#9db198'];
function baseColor(label,i){const s=label.toLowerCase();return s.includes('shale')?'#778994':s.includes('sand')?'#c6a36b':s.includes('lime')?'#bcb9a0':s.includes('coal')?'#505a5a':palettes[i%palettes.length]}
function seeded(seed){return ()=>{seed|=0;seed=seed+0x6D2B79F5|0;let t=Math.imul(seed^seed>>>15,1|seed);t=t+Math.imul(t^t>>>7,61|t)^t;return ((t^t>>>14)>>>0)/4294967296}}
function rock(label,i){
 const rand=seeded(19237+i*1021),shale=label.toLowerCase().includes('shale'),sand=label.toLowerCase().includes('sand'),color=new T.Color(baseColor(label,i));
 // Render in display RGB (not interpreting texture as petrophysical data).
 const hex=baseColor(label,i).slice(1),rgb=[0,2,4].map(j=>parseInt(hex.slice(j,j+2),16));
 const c=document.createElement('canvas');c.width=768;c.height=256;const ctx=c.getContext('2d'),im=ctx.createImageData(c.width,c.height);
 const b=document.createElement('canvas');b.width=c.width;b.height=c.height;const bx=b.getContext('2d'),bim=bx.createImageData(b.width,b.height);
 // Fine grain plus irregular parallel laminations, with distinct but illustrative lithology appearance.
 const phase=rand()*6.28;
 for(let y=0;y<c.height;y++)for(let x=0;x<c.width;x++){
  const yy=y+3*Math.sin(x*.016+phase)+1.3*Math.sin(x*.061+y*.02);
  const lam=Math.sin(yy*(shale?.38:.095)+phase)*9+Math.sin(yy*.83)* (shale?8:2);
  const grain=(rand()-.5)*(sand?49:20);const clouds=Math.sin(x*.021+y*.029)*7+Math.cos(x*.008-y*.047)*6;
  const streak=(Math.sin(yy*(shale?1.32:.55))>.89? - (shale?23:9):0);
  const v=lam+grain+clouds+streak, p=(y*c.width+x)*4;
  for(let k=0;k<3;k++)im.data[p+k]=Math.max(0,Math.min(255,rgb[k]+v));
  im.data[p+3]=255;const v2=Math.max(0,Math.min(255,128+v*2));bim.data[p]=bim.data[p+1]=bim.data[p+2]=v2;bim.data[p+3]=255;
 }
 ctx.putImageData(im,0,0);bx.putImageData(bim,0,0);
 const tex=new T.CanvasTexture(c);tex.colorSpace=T.SRGBColorSpace;tex.anisotropy=Math.min(8,renderer.capabilities.getMaxAnisotropy());tex.wrapS=tex.wrapT=T.RepeatWrapping;
 const bump=new T.CanvasTexture(b);bump.wrapS=bump.wrapT=T.RepeatWrapping;
 return {tex,bump,color};
}
function addQuad(a,b,c,d,uvScale=1){
 const g=new T.BufferGeometry();
 const verts=[...a.toArray(),...b.toArray(),...c.toArray(),...a.toArray(),...c.toArray(),...d.toArray()];
 g.setAttribute('position',new T.Float32BufferAttribute(verts,3));
 g.setAttribute('uv',new T.Float32BufferAttribute([0,1,uvScale,1,uvScale,0,0,1,uvScale,0,0,0],2));
 g.computeVertexNormals();return g;
}
function mesh(g,mat,parent){const m=new T.Mesh(g,mat);m.castShadow=true;m.receiveShadow=true;parent.add(m);return m}
function line(points,color,opacity=.8){const g=new T.BufferGeometry().setFromPoints(points);return new T.Line(g,new T.LineBasicMaterial({color,transparent:true,opacity}));}
const slabHalf=.035; // fixed visual thickness, no thickness interpretation across the section
for(let j=0;j<markers.length-1;j++){
 const name=markers[j],color=baseColor(name,j),textures=rock(name,j),group=new T.Group();geology.add(group);textureCache.push(textures);
 let segments=[];
 for(let i=0;i<ws.length-1;i++){
  const w=ws[i],v=ws[i+1],a=pos(w,w.picks[j]),b=pos(v,v.picks[j]),c=pos(v,v.picks[j+1]),d=pos(w,w.picks[j+1]);
  const vec=b.clone().sub(a);vec.y=0;const n=new T.Vector3(-vec.z,0,vec.x).normalize().multiplyScalar(slabHalf);
  const off=(v,s)=>v.clone().addScaledVector(n,s);
  let f=[a,b,c,d].map(v=>off(v,1)),r=[a,b,c,d].map(v=>off(v,-1));
  const sg=new T.Group();group.add(sg);
  const clip=new T.Plane();
  const mat=new T.MeshStandardMaterial({map:textures.tex,bumpMap:textures.bump,bumpScale:.018,roughness:.98,metalness:0,side:T.DoubleSide});
  const edges=new T.MeshStandardMaterial({color:textures.color,roughness:.98,side:T.DoubleSide});
  mesh(addQuad(...f,Math.max(1,vec.length()/2.0)),mat,sg);
  mesh(addQuad(...[r[1],r[0],r[3],r[2]],Math.max(1,vec.length()/2.0)),mat,sg);
  for(const k of [0,1,2,3]){
   const next=(k+1)%4;mesh(addQuad(f[k],r[k],r[next],f[next]),edges,sg);
  }
  const tie=line([a.clone().add(n),b.clone().add(n)],0x324f5d,.48);sg.add(tie);
  segments.push({group:sg,mats:[mat,edges],tie,clip,a,b,c,d});
 }
 const info={name,color,group,segments};layers.push(info);
}
const wellMat=new T.MeshStandardMaterial({color:0x314a5a,metalness:.62,roughness:.36});
const ringMat=new T.MeshStandardMaterial({color:0xe4f3f6,metalness:.4,roughness:.32});
const markerMat=new T.MeshStandardMaterial({color:0x1a7290,metalness:.12,roughness:.5});
for(let i=0;i<ws.length;i++){
 const w=ws[i],a=pos(w,w.top),b=pos(w,w.base),len=a.y-b.y;
 if(w.path){
 const curve=new T.CurvePath();for(let k=1;k<w.path.length;k++)curve.add(new T.LineCurve3(pos(w,w.path[k-1][0]),pos(w,w.path[k][0])));
 mesh(new T.TubeGeometry(curve,Math.min(600,w.path.length*2),.035,8,false),wellMat,geology);
 }else{const pipe=mesh(new T.CylinderGeometry(.035,.035,len,12),wellMat,geology);pipe.position.copy(a).add(b).multiplyScalar(.5);}
 const cap=mesh(new T.CylinderGeometry(.088,.077,.045,16),ringMat,geology);cap.position.copy(a);
 for(let j=0;j<w.picks.length;j++){
  const p=pos(w,w.picks[j]);const m=mesh(new T.SphereGeometry(.057,12,8),markerMat,geology);m.position.copy(p);m.userData.pick={well:w.name,formation:markers[j],md:w.picks[j],elev:location(w,w.picks[j])[2]};pickMeshes.push(m);
 }
 const topTag=document.createElement('div');topTag.className='tag';topTag.textContent=w.name;$('overlay').appendChild(topTag);labels.push({div:topTag,point:a.clone().add(new T.Vector3(0,.13,0))});
 // Optional actual GR sample trace offset from the corresponding well.
 let pts=[];
 function flush(){if(pts.length>1)tracks.add(line(pts,0x16805c,.96));pts=[]}
 for(const [z,g] of w.gr){if(g===null){flush();continue}const p=pos(w,z);p.x+=.06+.40*Math.max(0,Math.min(150,g))/150;p.z+=.1;pts.push(p)}
 flush();
}
const plane=new T.Mesh(new T.PlaneGeometry(80,80),new T.ShadowMaterial({opacity:.10}));plane.rotation.x=-Math.PI/2;plane.receiveShadow=true;scene.add(plane);
const axesGroup=new T.Group();scene.add(axesGroup);
function niceStep(span,target){let v=Math.max(span/target,1e-6),p=10**Math.floor(Math.log10(v)),n=v/p;return p*(n<=1?1:n<=2?2:n<=2.5?2.5:n<=5?5:10)}
function scaleRange(lo,hi,target){
 const step=niceStep(Math.max(hi-lo,1),target),a=Math.floor(lo/step)*step,b=Math.ceil(hi/step)*step,values=[];
 for(let v=a;v<=b+step*.01;v+=step)values.push(v);
 return {a,b,step,values}
}
const xRange=scaleRange(Math.min(...xs),Math.max(...xs),5),nRange=scaleRange(Math.min(...zs),Math.max(...zs),4),zRange=scaleRange(lower,upper,6);
const format=v=>Number(v.toFixed(3)).toLocaleString('en-US',{maximumFractionDigits:3});
function axlabel(text,point,title=false,dx=0,dy=0,priority=false){
 const div=document.createElement('div');div.className='axislab'+(title?' axistitle':'');div.textContent=text;$('overlay').appendChild(div);axisLabels.push({div,point,absolute:true,title,dx,dy,priority});
}
function axes(){
 for(const l of axisLabels)l.div.remove();axisLabels.length=0;
 while(axesGroup.children.length){const o=axesGroup.children[0];o.geometry?.dispose();o.material?.dispose();axesGroup.remove(o)}
 const X=v=>(v-ox)*factor,Z=v=>-(v-oz)*factor,Y=v=>(v-oy)*factor*ve;
 const xl=X(xRange.a)-.28,xr=X(xRange.b)+.28,zf=Z(nRange.a)+.28,zb=Z(nRange.b)-.28,yb=Y(zRange.a),yt=Y(zRange.b);
 const V=(x,y,z)=>new T.Vector3(x,y,z);
 function L(a,b,col=0x9ab2c1,op=.52){axesGroup.add(line([a,b],col,op))}
 // A calibrated three-axis frame with grid on the floor and back plane.
 for(const v of xRange.values){const x=X(v);L(V(x,yb,zf),V(x,yb,zb));L(V(x,yb,zf),V(x,yb,zf+.10),0x4b6b80,.9);axlabel(format(v),V(x,yb,zf+.31))}
 for(const v of nRange.values){const z=Z(v);L(V(xl,yb,z),V(xr,yb,z));L(V(xr,yb,z),V(xr+.10,yb,z),0x4b6b80,.9);axlabel(format(v),V(xr+.32,yb,z))}
 for(const v of zRange.values){
  const y=Y(v);L(V(xl,y,zf),V(xl,y,zb),0x9db3c2,.48);L(V(xl,y,zb),V(xr,y,zb),0x9db3c2,.36);
  L(V(xl-.13,y,zf),V(xl,y,zf),0x365c73,.9);
  axlabel(format($('depthMode').value==='depth'?-v:v),V(xl-.42,y,zf),false,-14,0,true)
 }
 const ink=0x365c73;
 L(V(xl,yb,zf),V(xr,yb,zf),ink,.95);L(V(xr,yb,zf),V(xr,yb,zb),ink,.95);L(V(xl,yb,zf),V(xl,yt,zf),ink,.95);
 L(V(xl,yb,zb),V(xr,yb,zb),ink,.5);L(V(xl,yb,zf),V(xl,yb,zb),ink,.6);
 axlabel('Easting (m)',V((xl+xr)/2,yb,zf+.31),true,0,22);
 axlabel('Northing (m)',V(xr+.32,yb,(zf+zb)/2),true,50,0);
 axlabel($('depthMode').value==='depth'?'Depth (m)':'Elevation (m)',V(xl-.42,yt,zf),true,-34,-27);
 plane.position.y=yb-.03;$('gridScale').textContent='Grid '+format(xRange.step)+' × '+format(nRange.step)+' m';
 axesGroup.visible=$('axes').checked;
}
let progress=1,playing=false,selected=-1,ve=4,previous=0,front=false;
const sweepLine=new T.Line(new T.BufferGeometry().setFromPoints([new T.Vector3(),new T.Vector3()]),new T.LineBasicMaterial({color:0x087c94,transparent:true,opacity:1,depthTest:false}));sweepLine.renderOrder=9;sweepLine.visible=false;geology.add(sweepLine);
const legend=$('legend');
layers.forEach((l,i)=>{const btn=document.createElement('button'),sw=document.createElement('span');sw.className='swatch';sw.style.background=l.color;btn.append(sw,document.createTextNode(l.name));btn.title='Isolate '+l.name;btn.onclick=()=>{selected=selected===i?-1:i;update();};legend.appendChild(btn)});
function fit(){
 geology.scale.y=ve;axes();
 const box=new T.Box3().setFromObject(geology);if(axesGroup.visible)box.union(new T.Box3().setFromObject(axesGroup));const center=box.getCenter(new T.Vector3()),size=box.getSize(new T.Vector3());ctrl.target.copy(center);
 const dist=Math.max(size.x*.88,size.z,size.y*1.65,4)*1.10;
 const direction=(front?new T.Vector3(0,.12,1):new T.Vector3(.47,.38,1.22)).normalize();
 camera.near=.02;camera.far=120;camera.updateProjectionMatrix();
 let distance=dist;
 const corners=[];
 for(const x of [box.min.x,box.max.x])for(const y of [box.min.y-.1,box.max.y+.35])for(const z of [box.min.z,box.max.z])corners.push(new T.Vector3(x,y,z));
 if(axesGroup.visible)for(const l of axisLabels)corners.push(l.point);
 for(let i=0;i<12;i++){
   camera.position.copy(center).addScaledVector(direction,distance);camera.lookAt(center);camera.updateMatrixWorld(true);
   if(corners.every(p=>{const q=p.clone().project(camera);return Math.abs(q.x)<.86&&Math.abs(q.y)<.82}))break;
   distance*=1.10
 }
 ctrl.update();
}
function update(){
 const total=Math.max(1,layers.length),stageValue=progress*total;
 sweepLine.visible=false;
 layers.forEach((l,j)=>{
  let layerAmount=Math.max(0,Math.min(1,stageValue-j)),sub=layerAmount*l.segments.length;
  l.segments.forEach((s,i)=>{
   let fraction=Math.max(0,Math.min(1,sub-i)),alpha=selected<0||selected===j?1:.14;
   s.group.visible=fraction>.001;
   const dir=s.b.clone().sub(s.a);dir.y=0;
   const active=fraction>0&&fraction<.999;
   if(active){
     const at=s.a.clone().lerp(s.b,fraction);s.clip.setFromNormalAndCoplanarPoint(dir.clone().normalize().negate(),at);
     sweepLine.geometry.setFromPoints([at,s.d.clone().lerp(s.c,fraction)]);
     sweepLine.visible=true;
   }
   s.mats.forEach(m=>{let transparent=alpha<.999,planes=active?[s.clip]:[];if(m.transparent!==transparent||m.clippingPlanes?.length!==planes.length){m.transparent=transparent;m.clippingPlanes=planes;m.needsUpdate=true}m.opacity=alpha;m.depthWrite=!transparent});
   s.tie.material.opacity=alpha*.35;s.tie.visible=!active;
  });
  legend.children[j].classList.toggle('selected',j===selected);legend.children[j].style.opacity=selected<0||selected===j?1:.65;
 });
 $('time').value=Math.round(progress*1000);$('percent').textContent=Math.round(progress*100)+'%';
 $('phase').textContent=progress>=.999?'Complete section':layers[Math.min(layers.length-1,Math.floor(stageValue))].name;
 $('detail').textContent=progress>=.999?layers.length+' interpreted intervals':(Math.min(layers.length-1,Math.floor(stageValue))+1)+' / '+layers.length+' intervals';
 $('status').textContent=selected<0?'Illustrative rock textures':layers[selected].name+' isolated';
}
function resize(){let w=stage.clientWidth,h=stage.clientHeight;if(!w||!h)return;renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();}
new ResizeObserver(resize).observe(stage);
function play(){
 if(playing){playing=false;$('play').textContent='▶ Resume';return}
 if(progress>=.999){progress=0;selected=-1;fit()}
 playing=true;previous=0;$('play').textContent='Ⅱ Pause';update()
}
$('play').onclick=play;
$('time').oninput=()=>{progress=+$('time').value/1000;playing=false;$('play').textContent=progress>=.999?'▶ Play reveal':'▶ Resume';update()};
$('reset').onclick=()=>{playing=false;progress=1;selected=-1;fit();update();$('play').textContent='▶ Play reveal'};
$('view').onclick=()=>{front=!front;$('view').textContent=front?'Oblique view':'Front view';fit()};
$('ve').onchange=()=>{ve=+$('ve').value;fit()};
$('tracks').onchange=()=>{tracks.visible=$('tracks').checked};
$('axes').onchange=()=>{axesGroup.visible=$('axes').checked;fit()};
$('depthMode').onchange=()=>{axes()};
$('full').onclick=async()=>{try{if(document.fullscreenElement)await document.exitFullscreen();else await $('main').requestFullscreen()}catch{$('full').textContent='Browser F11'}};
document.addEventListener('fullscreenchange',()=>{$('full').textContent=document.fullscreenElement?'Exit full screen':'Full screen';resize()});
function drawCapture(out){
 const g=out.getContext('2d'),ratio=out.width/stage.clientWidth,ry=out.height/stage.clientHeight;
 g.setTransform(1,0,0,1,0,0);g.drawImage(canvas,0,0,out.width,out.height);g.scale(ratio,ry);
 g.font='600 12px system-ui';g.textAlign='center';
 for(const l of [...labels,...axisLabels]){if(l.div.style.display==='none')continue;const x=parseFloat(l.div.style.left),y=parseFloat(l.div.style.top);g.font=l.absolute?'550 11px system-ui':'600 12px system-ui';g.fillStyle='#ffffffcc';const width=g.measureText(l.div.textContent).width+10;g.fillRect(x-width/2,y-(l.absolute?9:23),width,17);g.fillStyle='#1c4256';g.fillText(l.div.textContent,x,y+(l.absolute?4:-10))}
 g.textAlign='left';g.font='700 15px system-ui';g.fillStyle='#18384b';g.fillText('GeoCorrelate · '+ve+'× vertical exaggeration · '+(data.synthetic?'Synthetic demo':'Interpreted section'),12,19);
 g.font='12px system-ui';g.fillText($('phase').textContent+' · '+$('percent').textContent,12,39);
 g.font='11px system-ui';g.fillText('Illustrative textures; not a volume model',12,stage.clientHeight-12);
}
$('capture').onclick=()=>{try{renderer.render(scene,camera);const out=document.createElement('canvas');out.width=canvas.width;out.height=canvas.height;drawCapture(out);const a=document.createElement('a');a.href=out.toDataURL('image/png');a.download='GeoCorrelate_fence.png';a.click()}catch{}};
let recording=null,recordOut=null,stream=null,records=[];
function stopRecord(){
 if(recording&&recording.state==='recording')recording.stop()
}
$('record').onclick=()=>{
 if(recording){stopRecord();return}
 try{
  if(!window.MediaRecorder||!HTMLCanvasElement.prototype.captureStream)throw Error('Recording unsupported');
  const formats=['video/mp4;codecs=avc1.42001E','video/mp4','video/webm;codecs=vp9','video/webm;codecs=vp8','video/webm'];
  const mime=formats.find(x=>MediaRecorder.isTypeSupported(x));
  if(!mime)throw Error('No video encoder');
  recordOut=document.createElement('canvas');recordOut.width=Math.min(canvas.width,1600);recordOut.height=Math.round(recordOut.width*canvas.height/canvas.width/2)*2;recordOut.width=Math.round(recordOut.width/2)*2;
  stream=recordOut.captureStream(30);recording=new MediaRecorder(stream,{mimeType:mime,videoBitsPerSecond:5000000});records=[];
  const format=mime.startsWith('video/mp4')?'mp4':'webm';
  recording.ondataavailable=e=>{if(e.data.size)records.push(e.data)};
  recording.onstop=()=>{const blob=new Blob(records,{type:recording.mimeType});const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download='GeoCorrelate_reveal.'+format;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);stream.getTracks().forEach(t=>t.stop());recording=null;recordOut=null;$('record').textContent='Record clip'};
  recording.onerror=()=>{stream.getTracks().forEach(t=>t.stop());recording=null;recordOut=null;$('record').textContent='Recording unavailable'};
  selected=-1;progress=0;fit();playing=true;previous=0;update();recording.start(200);$('play').textContent='Ⅱ Pause';$('record').textContent='■ Stop clip';
 }catch(e){console.warn(e);$('record').textContent='Use screen recorder';if(stream)stream.getTracks().forEach(t=>t.stop());recording=null;recordOut=null}
};
const ray=new T.Raycaster(),mouse=new T.Vector2(),tip=$('picktip');
canvas.addEventListener('pointermove',e=>{
 const rect=canvas.getBoundingClientRect();mouse.set((e.clientX-rect.left)/rect.width*2-1,-(e.clientY-rect.top)/rect.height*2+1);
 ray.setFromCamera(mouse,camera);const hit=ray.intersectObjects(pickMeshes,false)[0];
 if(!hit){tip.style.display='none';return}
 const p=hit.object.userData.pick;
 tip.textContent=p.well+' · '+p.formation+'\nMD '+format(p.md)+' m\nElevation '+format(p.elev)+' m\nDepth below zero '+format(-p.elev)+' m';
 tip.style.display='block';tip.style.left=Math.min(rect.width-180,e.clientX-rect.left+14)+'px';tip.style.top=Math.max(10,Math.min(rect.height-95,e.clientY-rect.top+12))+'px';
});
canvas.addEventListener('pointerleave',()=>tip.style.display='none');
ctrl.addEventListener('start',()=>{if(playing)$('orbit').checked=false});
$('meta').textContent=(data.synthetic?'Synthetic demonstration · ':'')+ws.length+' wells · '+layers.length+' intervals';
resize();fit();update();
function animate(t){
 requestAnimationFrame(animate);
 const dt=previous?Math.min(.08,(t-previous)/1000):0;previous=t;
 if(playing){
  progress=Math.min(1,progress+dt*(+$('speed').value)/(Math.max(8,layers.length*2.7)));
  if($('orbit').checked&&dt){
    const away=camera.position.clone().sub(ctrl.target),axis=new T.Vector3(0,1,0);
    away.applyAxisAngle(axis,dt*.09*(+$('speed').value));camera.position.copy(ctrl.target).add(away)
  }
  update();if(progress>=1){playing=false;$('play').textContent='▶ Play reveal';if(recording)setTimeout(stopRecord,500)}
 }
 ctrl.update();renderer.render(scene,camera);
 let w=stage.clientWidth,h=stage.clientHeight,vec=new T.Vector3();
 const placed=[];
 for(const label of [...labels,...axisLabels.filter(l=>l.title),...axisLabels.filter(l=>l.priority),...axisLabels.filter(l=>!l.title&&!l.priority)]){
   if(label.point){vec.copy(label.point);if(!label.absolute)vec.y*=ve;vec.project(camera)}
   else {continue}
   let px=(vec.x+1)*.5*w+(label.dx||0),py=(1-vec.y)*.5*h+(label.dy||0);
   let visible=(!label.absolute||axesGroup.visible)&&vec.z<1&&vec.z>-1&&px>4&&px<w-4&&py>4&&py<h-4;
   label.div.style.display=visible?'block':'none';label.div.style.left=px+'px';label.div.style.top=py+'px';
   if(visible){
     const ww=label.div.offsetWidth,hh=label.div.offsetHeight;
     const box=[px-ww/2-2,py-(label.absolute?hh/2:hh)-2,px+ww/2+2,py+(label.absolute?hh/2:0)+2];
     if(label.absolute&&!label.title&&!label.priority&&placed.some(b=>box[0]<b[2]&&box[2]>b[0]&&box[1]<b[3]&&box[3]>b[1]))label.div.style.display='none';
     else placed.push(box);
   }
 }
 const cam=camera.position.clone().sub(ctrl.target);const az=(Math.atan2(cam.x,-cam.z)*180/Math.PI+360)%360;
 $('az').textContent='Az '+Math.round(az)+'°';
 if(recording&&recordOut)drawCapture(recordOut);
}
requestAnimationFrame(animate);
document.body.dataset.ready='true';
