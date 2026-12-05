/* Local image cropper: no external services or libraries. */
window.cropImage = async function(file, kind) {
  const specs={photo:[512,512,'Profile photo'],cover:[1600,360,'Profile cover'],background:[1920,1080,'Workspace background']};
  const [W,H,title]=specs[kind];
  const url=URL.createObjectURL(file), img=new Image();
  try {img.src=url;await img.decode();if(!img.naturalWidth||img.naturalWidth*img.naturalHeight>20000000)throw Error('Choose an image under 20 megapixels.');
  return await new Promise((resolve,reject)=>{
    const d=document.createElement('dialog');d.className='crop-dialog';d.setAttribute('aria-label','Crop '+title.toLowerCase());
    d.innerHTML=`<header><h2>Crop ${title.toLowerCase()}</h2><button class="btn crop-close" type="button" aria-label="Close crop editor">×</button></header><p>Drag the image to position it. Zoom to select the area you want to keep.</p><div class="crop-stage"><canvas tabindex="0" aria-label="Crop area. Drag or use arrow keys to reposition."></canvas></div><div class="crop-tools"><label>Zoom <input type="range" min="1" max="5" step="0.01" value="1" aria-label="Zoom image"></label><button class="btn crop-reset" type="button">Reset crop</button></div><div class="crop-preview-row"><span>Preview</span><canvas class="crop-preview" aria-label="Selected image preview"></canvas></div><div class="crop-actions"><button class="btn crop-cancel" type="button">Cancel</button><button class="btn primary crop-save" type="button">Apply crop</button></div>`;
    document.body.append(d);const c=d.querySelector('.crop-stage canvas'),p=d.querySelector('.crop-preview'),r=d.querySelector('input'),save=d.querySelector('.crop-save');
    const cw=720,ch=420,fw=Math.min(cw-36,(ch-36)*W/H),fh=fw*H/W,fx=(cw-fw)/2,fy=(ch-fh)/2;
    c.width=cw;c.height=ch;p.width=W;p.height=H;if(kind==='photo')p.classList.add('round');
    let z=1,x=0,y=0,drag=null,finished=false;const base=Math.max(fw/img.naturalWidth,fh/img.naturalHeight);
    function geom(){const s=base*z,iw=img.naturalWidth*s,ih=img.naturalHeight*s;x=Math.max(-(iw-fw)/2,Math.min((iw-fw)/2,x));y=Math.max(-(ih-fh)/2,Math.min((ih-fh)/2,y));return {s,iw,ih,dx:(cw-iw)/2+x,dy:(ch-ih)/2+y};}
    function output(canvas){const g=geom(),ctx=canvas.getContext('2d');ctx.fillStyle='white';ctx.fillRect(0,0,canvas.width,canvas.height);ctx.drawImage(img,(fx-g.dx)/g.s,(fy-g.dy)/g.s,fw/g.s,fh/g.s,0,0,canvas.width,canvas.height);}
    function draw(){const g=geom(),ctx=c.getContext('2d');ctx.fillStyle='#202a35';ctx.fillRect(0,0,cw,ch);ctx.drawImage(img,g.dx,g.dy,g.iw,g.ih);ctx.save();ctx.fillStyle='rgba(10,20,30,.68)';ctx.beginPath();ctx.rect(0,0,cw,ch);if(kind==='photo')ctx.arc(cw/2,ch/2,fw/2,0,2*Math.PI);else ctx.rect(fx,fy,fw,fh);ctx.fill('evenodd');ctx.restore();ctx.strokeStyle='white';ctx.lineWidth=2;ctx.beginPath();if(kind==='photo')ctx.arc(cw/2,ch/2,fw/2,0,2*Math.PI);else ctx.rect(fx,fy,fw,fh);ctx.stroke();output(p);}
    function end(value,error){if(finished)return;finished=true;d.close();d.remove();error?reject(error):resolve(value);}
    c.addEventListener('pointerdown',e=>{if(!e.isPrimary)return;drag={id:e.pointerId,x:e.clientX,y:e.clientY};c.setPointerCapture(e.pointerId);c.classList.add('dragging');});
    c.addEventListener('pointermove',e=>{if(!drag||drag.id!==e.pointerId)return;const b=c.getBoundingClientRect();x+=(e.clientX-drag.x)*cw/b.width;y+=(e.clientY-drag.y)*ch/b.height;drag.x=e.clientX;drag.y=e.clientY;draw();});
    for(const ev of ['pointerup','pointercancel','lostpointercapture'])c.addEventListener(ev,()=>{drag=null;c.classList.remove('dragging');});
    c.addEventListener('keydown',e=>{const delta={ArrowLeft:[-8,0],ArrowRight:[8,0],ArrowUp:[0,-8],ArrowDown:[0,8]}[e.key];if(delta){e.preventDefault();x+=delta[0];y+=delta[1];draw();}});
    function zoom(v){const old=z;z=Number(v);x*=z/old;y*=z/old;draw();}
    r.oninput=()=>zoom(r.value);c.addEventListener('wheel',e=>{e.preventDefault();r.value=Math.min(5,Math.max(1,z+(e.deltaY<0?.1:-.1)));zoom(r.value);},{passive:false});
    d.querySelector('.crop-reset').onclick=()=>{r.value=1;z=1;x=y=0;draw();};
    d.querySelector('.crop-close').onclick=d.querySelector('.crop-cancel').onclick=()=>end(null);
    d.addEventListener('cancel',e=>{e.preventDefault();end(null);});
    save.onclick=()=>{save.disabled=true;const out=document.createElement('canvas');out.width=W;out.height=H;output(out);out.toBlob(blob=>blob?end(blob):end(null,Error('Unable to crop image.')),'image/jpeg',.92);};
    d.showModal();draw();c.focus();
  });} finally {URL.revokeObjectURL(url);}
};
