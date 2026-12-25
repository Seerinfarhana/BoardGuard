"use strict";
const $ = id => document.getElementById(id);
const $$ = selector => Array.from(document.querySelectorAll(selector));
const state = {source:"demo",sample:"mixed",samples:[],result:null,image:"annotated",history:[],modelAvailable:false,loading:false,regions:null};
const modeNames={reference:"Reference",yolo:"YOLO",hybrid:"Hybrid"};
const node=(tag,text,cls)=>{const el=document.createElement(tag); if(text!==undefined)el.textContent=text;if(cls)el.className=cls;return el;};
async function request(url,options){
 const r=await fetch(url,options); let data;
 try{data=await r.json()}catch{throw new Error("The inspection service did not return a valid response.");}
 if(!r.ok)throw new Error(typeof data.detail==="string"?data.detail:"Request failed. Check the input values.");
 return data;
}
function showError(message){$("error").textContent=message||"";$("error").hidden=!message}
function pill(status){return node("span",status,"pill "+({PASS:"good",FAIL:"bad",REVIEW:"warn"}[status]||"neutral"))}
function setView(view){
 $$(".view").forEach(v=>v.hidden=v.id!==view+"-view");
 $$(".nav").forEach(n=>{n.classList.toggle("active",n.dataset.view===view);n.setAttribute("aria-current",n.dataset.view===view?"page":"false")});
 $("breadcrumb").textContent=({inspect:"Inspection",history:"Inspection history",model:"Model & dataset"})[view];
 if(view==="history")refreshHistory(); if(view==="model")refreshStatus();
 window.scrollTo({top:0,behavior:"instant"});
}
$$(".nav").forEach(b=>b.addEventListener("click",()=>setView(b.dataset.view)));
function formatTime(iso){return new Date(iso).toLocaleString(undefined,{dateStyle:"medium",timeStyle:"short"})}
function renderSamples(){
 const grid=$("sample-grid");grid.replaceChildren();
 const filtered=state.samples.filter(s=>s.modes.includes($("mode").value));
 if(!filtered.some(s=>s.id===state.sample))state.sample=filtered[0]?.id||"";
 for(const item of filtered){
  const b=node("button",undefined,"sample"+(item.id===state.sample?" selected":""));b.type="button";b.setAttribute("aria-pressed",String(item.id===state.sample));b.title=item.description;
  const img=node("img");img.src=item.image;img.alt=item.name;
  b.append(img,node("span",item.name));
  b.addEventListener("click",()=>{state.sample=item.id;renderSamples();if(!state.result)previewDemo()});grid.append(b);
 }
}
function previewDemo(){
 const sample=state.samples.find(s=>s.id===state.sample);
 if(sample){$("board-image").src=sample.image;$("board-label").textContent=sample.name+" · synthetic sample";$("viewer-label").textContent="SYNTHETIC DEMO PREVIEW";$("image-info").textContent=sample.description;}
}
function source(source){
 state.source=source;$$(".segment").forEach(b=>{b.classList.toggle("active",b.dataset.source===source);b.setAttribute("aria-pressed",String(b.dataset.source===source))});
 $("demo-fields").hidden=source!=="demo";$("upload-fields").hidden=source!=="upload";showError("");
 if(!state.result&&source==="demo")previewDemo();
}
$$(".segment").forEach(b=>b.addEventListener("click",()=>source(b.dataset.source)));
for(const key of ["test","reference","manifest"]){
 const input=$(key+"-input"),preview=$(key+"-preview");
 input.addEventListener("change",()=>{if(key==="reference"||key==="manifest"){state.regions=null;if(key==="reference")$("manifest-preview").textContent="Choose component manifest JSON or draw regions.";}preview.replaceChildren();
  const file=input.files[0]; if(!file){preview.textContent="No file selected";return}
  if(key!=="manifest"&&file.type.startsWith("image/")){
   const img=node("img");const url=URL.createObjectURL(file);img.src=url;img.alt=file.name;img.onload=()=>URL.revokeObjectURL(url);img.onerror=()=>URL.revokeObjectURL(url);preview.append(img);
  }
  preview.append(node("span",file.name));
 });
}
function modeChange(){
 const mode=$("mode").value;
 $("mode-help").textContent=mode==="reference"?"Compare against a known-good image of the same PCB.":mode==="yolo"?"Detect trained classes from a single board image.":"Run both detectors; overlapping findings may refer to one defect.";
 $("reference-label").hidden=mode==="yolo";$("manifest-label").hidden=mode==="yolo";$("manifest-tools").hidden=mode==="yolo";$("reference-params").hidden=mode==="yolo";$("yolo-params").hidden=mode==="reference";
 renderSamples();if(!state.result&&state.source==="demo")previewDemo();
 if(mode!=="reference"&&!state.modelAvailable)showError("No trained model configured. See Model & dataset for setup.");else showError("");
}
$("mode").addEventListener("change",modeChange);
for(const [input,output] of [["threshold","threshold-value"],["min-area","area-value"],["confidence","confidence-value"]])$(input).addEventListener("input",()=>$(output).textContent=$(input).value);
function setImage(key){
 if(!state.result||!state.result.images[key])return;
 state.image=key; const url=state.result.images[key];
 $("board-image").src=url;$("board-image").alt=key+" inspection image";
 $("viewer-label").textContent=key.toUpperCase()+" · "+state.result.source.toUpperCase();
 $("image-info").textContent=state.result.metrics.width+" × "+state.result.metrics.height+" px · "+(key==="test"?"aligned board":key==="original"?"original upload":key);
 $("download-image").href=url;$("download-image").download=key+"-"+state.result.id.slice(0,8)+".png";$("download-image").hidden=false;
 $("zoom").disabled=false;$("image-overlay").style.display="none";
 $$("#image-tabs button").forEach(b=>{b.classList.toggle("active",b.dataset.image===key);b.disabled=!state.result.images[b.dataset.image]});
}
$$("#image-tabs button").forEach(b=>b.addEventListener("click",()=>setImage(b.dataset.image)));
$("zoom").addEventListener("click",()=>{if(!state.result)return;$("dialog-image").src=state.result.images[state.image];$("image-dialog").showModal()});
$("close-dialog").addEventListener("click",()=>$("image-dialog").close());
function addCell(row,content){const td=node("td");if(content instanceof Node)td.append(content);else td.textContent=content;row.append(td);return td}
function highlight(defect){
 setImage("annotated");
 $("board-image").scrollIntoView({behavior:"smooth",block:"center"});
 // Map the bbox to actual object-fit:contain geometry after image load.
 const draw=()=>{
  const img=$("board-image"), overlay=$("image-overlay"), viewer=$("viewer"), m=state.result.metrics;
  const scale=Math.min(img.clientWidth/m.width,img.clientHeight/m.height);
  const left=(viewer.clientWidth-m.width*scale)/2,top=(viewer.clientHeight-m.height*scale)/2;
  const [x,y,x2,y2]=defect.bbox;
  Object.assign(overlay.style,{display:"block",left:(left+x*scale)+"px",top:(top+y*scale)+"px",width:((x2-x)*scale)+"px",height:((y2-y)*scale)+"px"});
 };
 if($("board-image").complete)draw();else $("board-image").addEventListener("load",draw,{once:true});
}
function renderResult(result){
 state.result=result;
 $("board-label").textContent=result.board_name+" · "+result.source+" · "+modeNames[result.mode];
 $("result-status").className=pill(result.status).className;$("result-status").textContent=result.status;
 setImage("annotated");
 const m=result.metrics;
 $("finding-count").textContent=m.detections;
 $("change-percent").textContent=m.changed_percent===undefined?"—":m.changed_percent.toFixed(2)+"%";
 $("processing-ms").textContent=m.processing_ms>=1000?(m.processing_ms/1000).toFixed(2)+" s":m.processing_ms.toFixed(0)+" ms";
 $("coverage").textContent=m.coverage_percent===undefined?"—":m.coverage_percent.toFixed(1)+"%";
 $("warnings").replaceChildren();$("warnings").hidden=!result.warnings.length;
 result.warnings.forEach(w=>$("warnings").append(node("p","⚠ "+w)));
 $("findings-badge").textContent=result.defects.length;
 $("findings-copy").textContent=result.defects.length?"Select a finding to locate it on the annotated board.":result.status==="REVIEW"?"No localized findings, but acquisition requires review.":"No anomalies detected at the selected settings.";
 const tbody=$("findings-body");tbody.replaceChildren();
 if(!result.defects.length){const row=node("tr"),td=node("td","No localized findings.","empty-cell");td.colSpan=5;row.append(td);tbody.append(row);}
 for(const d of result.defects){
  const tr=node("tr",undefined,"finding-row"); const wrap=node("div");wrap.append(node("span",String(d.id).padStart(2,"0"),"finding-number"),node("strong",d.label),node("small",d.detail));addCell(tr,wrap);addCell(tr,d.source);
  const score=node("div",undefined,"score"),track=node("span",undefined,"score-track"),fill=node("span",undefined,"score-fill");fill.style.width=Math.min(100,d.score*100)+"%";fill.style.display="block";track.append(fill);score.append(track,node("span",Math.round(d.score*100)+"%"));score.title=d.score_type;const sc=addCell(tr,score);sc.append(node("small",d.score_type));
  addCell(tr,d.area.toLocaleString());addCell(tr,node("span",d.severity.toUpperCase(),"pill "+(d.severity==="high"?"bad":"warn")));tr.tabIndex=0;tr.addEventListener("click",()=>highlight(d));tr.addEventListener("keydown",e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();highlight(d)}});
  tbody.append(tr);
 }
 for(const format of ["json","csv"]){const a=$(format);a.href="/api/inspections/"+result.id+"/report?format="+format;a.classList.remove("disabled")}
}
function reset(){
 state.result=null;state.regions=null;state.image="annotated";$("result-status").className="pill neutral";$("result-status").textContent="READY";$("findings-badge").textContent="0";$("findings-copy").textContent="Run an inspection to review localized defects.";
 for(const key of ["finding-count","change-percent","processing-ms","coverage"])$(key).textContent="—";
 $("warnings").hidden=true;$("zoom").disabled=true;$("download-image").hidden=true;$("image-overlay").style.display="none";
 for(const format of ["json","csv"]){$(format).removeAttribute("href");$(format).classList.add("disabled")}
 $$("#image-tabs button").forEach(b=>{b.disabled=true;b.classList.toggle("active",b.dataset.image==="annotated")});
 $("findings-body").replaceChildren();const tr=node("tr"),td=node("td","No inspection results yet.","empty-cell");td.colSpan=5;tr.append(td);$("findings-body").append(tr);
 $("inspection-form").reset();state.sample="mixed";renderSamples();source("demo");modeChange();
 $("threshold-value").textContent="45";$("area-value").textContent="28";$("confidence-value").textContent="0.35";
 for(const key of ["test","reference","manifest"])$(key+"-preview").textContent="No file selected";
}
$("new-inspection").addEventListener("click",reset);
$("inspection-form").addEventListener("submit",async e=>{
 e.preventDefault();if(state.loading)return;showError("");
 if($("mode").value!=="reference"&&!state.modelAvailable){showError("Configure a trained YOLO checkpoint first.");return}
 const body=new FormData();body.set("mode",$("mode").value);body.set("threshold",$("threshold").value);body.set("min_area",$("min-area").value);body.set("align",String($("align").checked));body.set("confidence",$("confidence").value);
 if(state.source==="demo")body.set("sample",state.sample);
 else {
  for(const name of ["test","reference","manifest"]){const file=$(name+"-input").files[0];if(file)body.set(name,file);}
  if(state.regions)body.set("manifest",new Blob([JSON.stringify(state.regions)],{type:"application/json"}),"components.json");
  if(!body.has("test")||($("mode").value!=="yolo"&&!body.has("reference"))){showError("Select the required test and reference images.");return}
 }
 state.loading=true;$("run").disabled=true;$("new-inspection").disabled=true;$("run").textContent="Inspecting board…";$("viewer").classList.add("loading");
 try{const result=await request("/api/inspect",{method:"POST",body});renderResult(result);await refreshHistory()}
 catch(err){showError(err.message)}finally{state.loading=false;$("run").disabled=false;$("new-inspection").disabled=false;$("run").textContent="▶ Run inspection";$("viewer").classList.remove("loading")}
});
function renderHistory(){
 const filter=$("history-filter").value, tbody=$("history-body");tbody.replaceChildren();
 const data=state.history.filter(x=>!filter||x.status===filter);
 if(!data.length){const tr=node("tr"),td=node("td","No matching saved inspections.","empty-cell");td.colSpan=6;tr.append(td);tbody.append(tr);}
 for(const item of data){const tr=node("tr");const title=node("div");title.append(node("strong",item.board_name),node("small",item.source));addCell(tr,title);addCell(tr,pill(item.status));addCell(tr,modeNames[item.mode]);addCell(tr,item.metrics.detections);addCell(tr,formatTime(item.created_at));const b=node("button","Open","btn secondary");b.addEventListener("click",async()=>{try{const result=await request("/api/inspections/"+item.id);setView("inspect");renderResult(result)}catch(err){alert(err.message)}});addCell(tr,b);tbody.append(tr);}
}
async function refreshHistory(){
 try{const data=await request("/api/inspections");state.history=data.items;$("total-count").textContent=data.total;for(const status of ["PASS","FAIL","REVIEW"])$(status.toLowerCase()+"-count").textContent=data.counts[status]||0;renderHistory()}catch(err){$("history-body").replaceChildren();const tr=node("tr"),td=node("td",err.message,"empty-cell");td.colSpan=6;tr.append(td);$("history-body").append(tr)}
}
$("history-filter").addEventListener("change",renderHistory);$("refresh-history").addEventListener("click",refreshHistory);
async function refreshStatus(){
 try{const data=await request("/api/status");const model=data.model;state.modelAvailable=model.available;$("engine-title").textContent="OpenCV ready";$("engine-subtitle").textContent=model.available?"YOLO checkpoint configured":"Reference mode available";$("engine-dot").style.background="var(--accent)";$("opencv-version").textContent=data.opencv;$("model-pill").textContent=model.available?(model.scope==="synthetic_demo"?"SYNTHETIC DEMO":"CONFIGURED"):"NOT CONFIGURED";$("model-pill").className="pill "+(model.available?"good":"neutral");$("model-message").textContent=model.message;$("model-installed").textContent=model.installed?"Installed":"Not installed";$("model-checkpoint").textContent=model.checkpoint||"Not provided";$("model-image-size").textContent=model.image_size+" px · adjustable confidence";
  $("model-evaluation").hidden=!model.evaluation; $("evaluation-grid").replaceChildren();
  if(model.evaluation){$("evaluation-scope").textContent=(model.scope==="synthetic_demo"?"Synthetic test split only — not real PCB accuracy.":"Reported metrics for the configured dataset split.")+" ("+(model.evaluation.split||"unknown")+")";for(const [key,label] of [["precision","Precision"],["recall","Recall"],["mAP50","mAP@50"],["mAP50_95","mAP@50–95"]]){if(typeof model.evaluation[key]==="number"){const div=node("div");div.append(node("span",label),node("strong",(100*model.evaluation[key]).toFixed(1)+"%"));$("evaluation-grid").append(div)}}}}
 catch(err){$("engine-title").textContent="Engine offline";$("engine-subtitle").textContent=err.message;$("engine-dot").style.background="var(--red)";}
}
$("refresh-model").addEventListener("click",refreshStatus);
async function initialize(){
 $$("#image-tabs button").forEach(b=>b.disabled=true);
 try{state.samples=await request("/api/samples");renderSamples();previewDemo()}catch(err){showError(err.message)}
 await Promise.all([refreshHistory(),refreshStatus()]);
}
initialize();

// Visual component-region editor. Bounding boxes are normalized to reference dimensions.
const roiCanvas=$("roi-canvas"),roiContext=roiCanvas.getContext("2d");
let roiImage=null,roiRegions=[],draft=null,anchor=null;
function roiDraw(){
 if(!roiImage)return;
 roiContext.clearRect(0,0,roiCanvas.width,roiCanvas.height);
 roiContext.drawImage(roiImage,0,0,roiCanvas.width,roiCanvas.height);
 function box(r,color,label){
  const [x,y,x2,y2]=r.bbox.map((v,i)=>v*(i%2?roiCanvas.height:roiCanvas.width));
  roiContext.strokeStyle=color;roiContext.lineWidth=3;roiContext.strokeRect(x,y,x2-x,y2-y);
  if(label){roiContext.font="bold 15px sans-serif";const w=roiContext.measureText(label).width;roiContext.fillStyle=color;roiContext.fillRect(x,y,Math.min(w+10,roiCanvas.width-x),20);roiContext.fillStyle="#08261f";roiContext.fillText(label,x+5,y+15);}
 }
 roiRegions.forEach(r=>box(r,"#39d6ad",r.name));if(draft)box({bbox:draft},"#f7bc59","");
}
function roiPoint(e){const bounds=roiCanvas.getBoundingClientRect();return [Math.max(0,Math.min(1,(e.clientX-bounds.left)/bounds.width)),Math.max(0,Math.min(1,(e.clientY-bounds.top)/bounds.height))];}
roiCanvas.addEventListener("pointerdown",e=>{anchor=roiPoint(e);draft=null;roiCanvas.setPointerCapture(e.pointerId);roiDraw();});
roiCanvas.addEventListener("pointermove",e=>{if(!anchor)return;const p=roiPoint(e);draft=[Math.min(anchor[0],p[0]),Math.min(anchor[1],p[1]),Math.max(anchor[0],p[0]),Math.max(anchor[1],p[1])];roiDraw();});
roiCanvas.addEventListener("pointerup",()=>{anchor=null;const valid=draft&&(draft[2]-draft[0])*roiCanvas.width>=8&&(draft[3]-draft[1])*roiCanvas.height>=8;$("add-region").disabled=!valid;$("roi-status").textContent=valid?"Name this component, then add the region.":"Draw a larger rectangle.";});
roiCanvas.addEventListener("pointercancel",()=>{anchor=null;draft=null;$("add-region").disabled=true;roiDraw();});
function roiList(){
 $("roi-list").replaceChildren();
 for(const [i,r] of roiRegions.entries()){
  const row=node("div",undefined,"roi-entry"),remove=node("button","×");remove.type="button";remove.setAttribute("aria-label","Remove "+r.name);remove.addEventListener("click",()=>{roiRegions.splice(i,1);roiDraw();roiList()});
  row.append(node("span",r.name),remove);$("roi-list").append(row);
 }
}
$("edit-regions").addEventListener("click",()=>{
 const file=$("reference-input").files[0];if(!file){showError("Upload a golden reference before drawing component regions.");return}
 const url=URL.createObjectURL(file),img=new Image();
 img.onload=()=>{
  URL.revokeObjectURL(url);roiImage=img;const ratio=Math.min(1,1100/Math.max(img.naturalWidth,img.naturalHeight));roiCanvas.width=Math.round(img.naturalWidth*ratio);roiCanvas.height=Math.round(img.naturalHeight*ratio);
  roiRegions=state.regions?JSON.parse(JSON.stringify(state.regions)):[];draft=null;anchor=null;
  $("roi-name").value="";$("roi-status").textContent="Drag on the reference image to select a region.";$("add-region").disabled=true;
  roiList();roiDraw();$("regions-dialog").showModal();showError("");
 };
 img.onerror=()=>{URL.revokeObjectURL(url);showError("Could not display the golden reference.")};img.src=url;
});
$("add-region").addEventListener("click",()=>{
 let name=$("roi-name").value.trim();
 if(!name||roiRegions.some(r=>r.name===name)){$("roi-status").textContent="Enter a unique component name.";return}
 if(!draft||roiRegions.length>=150)return;
 roiRegions.push({name,bbox:draft.map(x=>Math.round(x*100000)/100000)});draft=null;
 $("add-region").disabled=true;$("roi-name").value="";$("roi-status").textContent="Region saved. Draw another component or use regions.";roiDraw();roiList();
});
$("close-regions").addEventListener("click",()=>$("regions-dialog").close());
$("save-regions").addEventListener("click",()=>{state.regions=roiRegions.slice();$("manifest-input").value="";$("manifest-preview").textContent=state.regions.length+" drawn component regions ready";$("regions-dialog").close();});
$("export-regions").addEventListener("click",()=>{const url=URL.createObjectURL(new Blob([JSON.stringify(roiRegions,null,2)],{type:"application/json"}));const link=node("a");link.href=url;link.download="components.json";link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});

window.addEventListener("resize",()=>{$("image-overlay").style.display="none"});
