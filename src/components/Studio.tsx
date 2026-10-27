import { useEffect, useRef, useState } from 'react';
import { ArrowRight, Captions, Check, Download, FileText, Film, LoaderCircle, Play, Plus, Save, Scissors, Sparkles, Upload } from 'lucide-react';
import { api, json } from '../api';
import { busy, time, type Health, type Project, type Segment, type AnalysisOptions, type IntelligenceStatus, type FramingStatus, type FramingMode } from '../types';

import AnalysisPanel, { CandidateEvidence } from './AnalysisPanel';
import FramingPanel from './FramingPanel';
import { interpolateCrop, usableFraming, renderFraming, type FramingSelection } from '../intelligence-state';

export default function Studio({project,health,model,intelligence,framingStatus,textModel,onTextModel,onUpdate,onError,notify}:{project:Project;health:Health|null;model:string;intelligence:IntelligenceStatus|null;framingStatus:FramingStatus|null;textModel:string;onTextModel:(model:string)=>void;onUpdate:(p:Project)=>void;onError:(m:string)=>void;notify:(m:string)=>void}) {
  const [start,setStart]=useState(0),[end,setEnd]=useState(Math.min(30,project.duration));
  const [title,setTitle]=useState('My first clip');
  const [aspect,setAspect]=useState('vertical'),[style,setStyle]=useState('bold'),[crop,setCrop]=useState(.5),[withCaptions,setWithCaptions]=useState(true);
  const [draft,setDraft]=useState<Segment[]>(project.transcript);
  const [tab,setTab]=useState('moments'),[pending,setPending]=useState(''),[currentTime,setCurrentTime]=useState(0);
  const [videoError,setVideoError]=useState(false);
  const [framingMode,setFramingMode]=useState<FramingMode>('manual');
  const [invalidatedId,setInvalidatedId]=useState<string|null>(null);
  const video=useRef<HTMLVideoElement>(null),srt=useRef<HTMLInputElement>(null);
  const blocked=busy(project)||!!pending;
  const dirty=JSON.stringify(draft)!==JSON.stringify(project.transcript);
  const framingSelection:FramingSelection={start,end,mode:framingMode,aspect,invalidatedId};
  const framingUsable=usableFraming(project.framing,framingSelection,project);
  const previewCrop=framingUsable?interpolateCrop(project.framing!.points,currentTime):crop;
  function invalidateFraming(){if(project.framing)setInvalidatedId(project.framing.id);}
  function seek(value:number){if(video.current)video.current.currentTime=value;setCurrentTime(value);}
  useEffect(()=>{
    if(!framingUsable)return;
    let frame=0;
    const sync=()=>{if(video.current&&!video.current.paused)setCurrentTime(video.current.currentTime);frame=requestAnimationFrame(sync);};
    frame=requestAnimationFrame(sync);return()=>cancelAnimationFrame(frame);
  },[framingUsable]);
  useEffect(()=>{setDraft(project.transcript);},[project.id,JSON.stringify(project.transcript)]);
  useEffect(()=>{setStart(0);setEnd(Math.min(30,project.duration));setTitle('My first clip');},[project.id,project.duration]);
  async function action(key:string,operation:()=>Promise<Project>){if(blocked)return;setPending(key);try{onUpdate(await operation());}catch(e){onError((e as Error).message);}finally{setPending('');}}
  function select(a:number,b:number,name:string){if(blocked)return;invalidateFraming();setStart(a);setEnd(b);setTitle(name);seek(a);}
  async function analyze(options:AnalysisOptions){if(dirty||blocked)return;await action('analyze',()=>api<Project>(`/projects/${project.id}/analyze`,json(options)));}
  async function analyzeFraming(){if(framingMode==='manual'||aspect==='original'||!valid)return;await action('tracking',()=>api<Project>(`/projects/${project.id}/framing`,json({start,end,mode:framingMode,aspect,crop})));}
  async function render(){
    if(blocked||dirty||!valid)return;
    try{const framing=renderFraming(project.framing,framingSelection,project);await action('render',()=>api<Project>(`/projects/${project.id}/render`,json({start,end,title:title.trim()||'My clip',aspect,crop,style,captions:withCaptions,...framing})));}catch(error){onError((error as Error).message);}
  }
  async function save(){await action('save',()=>api<Project>(`/projects/${project.id}/transcript`,json({segments:draft},'PUT')));}
  async function importSrt(file?:File){if(!file)return;await action('srt',()=>api<Project>(`/projects/${project.id}/srt`,{method:'POST',body:file}));if(srt.current)srt.current.value='';}
  function exportSrt(){
    function stamp(t:number){const ms=Math.round(t*1000);return `${Math.floor(ms/3600000).toString().padStart(2,'0')}:${Math.floor(ms/60000%60).toString().padStart(2,'0')}:${Math.floor(ms/1000%60).toString().padStart(2,'0')},${(ms%1000).toString().padStart(3,'0')}`;}
    const content=draft.map((s,i)=>`${i+1}\n${stamp(s.start)} --> ${stamp(s.end)}\n${s.text}\n`).join('\n');
    const url=URL.createObjectURL(new Blob([content],{type:'text/plain;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download='transcript.srt';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  const segment=draft.find(s=>currentTime>=s.start&&currentTime<s.end);
  let caption='';
  if(segment){const words=segment.text.split(/\s+/);const group=Math.floor((currentTime-segment.start)/(segment.end-segment.start)*words.length/5);caption=words.slice(group*5,group*5+5).join(' ');}
  const valid=Number.isFinite(start)&&Number.isFinite(end)&&start>=0&&end<=project.duration+.02&&end-start>=.1&&end-start<=180;
  return <div className="studio-layout">
    <section className="studio-main">
      <div className="preview-panel panel"><div className="panel-heading"><Film size={17}/><h2>Preview</h2><span className="muted small-text">{aspect==='vertical'?'9:16':aspect==='square'?'1:1':'Original'} · {time(Math.max(0,end-start))}</span></div>
        <div className="preview-stage"><div className="video-frame" style={{aspectRatio:aspect==='vertical'?'9/16':aspect==='square'?'1':`${project.width||16}/${project.height||9}`,width:`min(100%, ${410*(aspect==='vertical'?9/16:aspect==='square'?1:(project.width||16)/(project.height||9))}px)`,height:'auto'}}>
          {project.source&&!(busy(project)&&project.job?.kind==='importing')?<><video ref={video} src={`/api/projects/${project.id}/media`} controls preload="metadata" playsInline onError={()=>setVideoError(true)} style={{objectPosition:`${previewCrop*100}% center`}} onSeeked={e=>setCurrentTime(e.currentTarget.currentTime)} onTimeUpdate={e=>{setCurrentTime(e.currentTarget.currentTime);if(e.currentTarget.currentTime>=end&&end>start&&!e.currentTarget.paused)e.currentTarget.pause();}} onPlay={e=>{if(e.currentTarget.currentTime<start||e.currentTarget.currentTime>=end)e.currentTarget.currentTime=start;}}/>{withCaptions&&caption&&<span className={`preview-caption ${style}`} aria-hidden="true">{caption}</span>}</>:<div className="video-wait"><LoaderCircle className="spin" size={30}/><p>Preparing your source video…</p></div>}
        </div></div><div className="preview-bottom"><span><span className="dot"/> {framingUsable?'Automatic crop + caption overlay':framingMode!=='manual'?'Manual preview · analyze framing to activate':'Source preview + caption overlay'}</span><button className="text-link" disabled={!project.source} onClick={()=>{if(video.current){video.current.currentTime=start;void video.current.play().catch(()=>{});}}}><Play size={13}/> Play selection</button></div>
        {videoError&&<p className="field-error">The preview could not load. Re-import this source to create a compatible preview, or check that its local file still exists.</p>}
      </div>
      <section className="panel trim-panel"><div className="panel-heading"><Scissors size={18}/><h2>Make the cut</h2><span className="muted small-text">Up to 3 minutes</span></div><label htmlFor="clip-title">Clip title</label><input id="clip-title" value={title} maxLength={180} disabled={blocked} onChange={e=>setTitle(e.target.value)}/><div className="range-fields"><label>Start <span>seconds</span><input aria-label="Clip start in seconds" type="number" step="0.1" min="0" max={project.duration} value={start} disabled={blocked} onChange={e=>{invalidateFraming();setStart(Number(e.target.value));}}/></label><span className="range-arrow"><ArrowRight size={17}/></span><label>End <span>seconds</span><input aria-label="Clip end in seconds" type="number" step="0.1" min="0" max={project.duration} value={end} disabled={blocked} onChange={e=>{invalidateFraming();setEnd(Number(e.target.value));}}/></label></div>{!valid&&<p className="field-error">Choose start and end times within the video, with a clip length of 0.1–180 seconds.</p>}
        <div className="range-track" aria-hidden="true"><span style={{left:`${start/Math.max(project.duration,1)*100}%`,width:`${Math.max(0,(end-start)/Math.max(project.duration,1)*100)}%`}}/></div><div className="range-labels"><span>00:00</span><span>{time(project.duration)}</span></div>
      </section>
      <section className="panel analysis-panel"><AnalysisPanel project={project} status={intelligence} textModel={textModel} onModel={onTextModel} blocked={blocked} dirty={dirty} onAnalyze={analyze}/></section>
      <section className="panel transcript-panel"><div className="panel-heading"><FileText size={18}/><h2>Transcript</h2><span className="muted small-text">{draft.length} segments {dirty?'· Unsaved edits':''}</span></div><div className="transcript-actions"><input className="sr-only" type="file" ref={srt} accept=".srt" aria-label="Import SRT captions" onChange={e=>void importSrt(e.target.files?.[0])}/><button className="button ghost small" onClick={()=>srt.current?.click()} disabled={blocked}><Upload size={14}/> Import SRT</button><button className="button ghost small" disabled={!draft.length} onClick={exportSrt}><Download size={14}/> SRT</button><button className="button dark small" disabled={blocked||!dirty} onClick={()=>void save()}>{pending==='save'?<LoaderCircle className="spin" size={14}/>:<Save size={14}/>} Save edits</button></div>
        {draft.length?<div className="transcript-scroll">{draft.map((s,i)=><div className={`transcript-row ${segment===s?'speaking':''}`} key={i}><button className="segment-time" onClick={()=>{if(video.current)video.current.currentTime=s.start;}} aria-label={`Seek to ${time(s.start)}`}>{time(s.start)}</button><textarea aria-label={`Caption ${i+1}`} rows={2} value={s.text} disabled={blocked} onChange={e=>setDraft(d=>d.map((v,j)=>j===i?{...v,text:e.target.value}:v))}/></div>)}</div>:<div className="transcript-empty"><Captions size={26}/><h3>Give your video a voice.</h3><p>Transcribe locally, import an SRT file, or add a caption for the selected range.</p></div>}
        <button className="text-link add-caption" disabled={blocked||!valid||draft.some(s=>start<s.end&&end>s.start)} onClick={()=>{setDraft(d=>[...d,{start,end,text:'Your caption here.'}].sort((a,b)=>a.start-b.start));notify('Caption added. Edit the text and save your transcript.');}}><Plus size={14}/> Add caption for this selection</button>
      </section>
    </section>
    <aside className="studio-sidebar">
      <section className="panel moments-panel"><div className="sidebar-tabs" role="tablist" aria-label="Clip lists"><button role="tab" aria-selected={tab==='moments'} className={tab==='moments'?'selected':''} onClick={()=>setTab('moments')}><Sparkles size={15}/> Moments <span>{project.candidates.length}</span></button><button role="tab" aria-selected={tab==='exports'} className={tab==='exports'?'selected':''} onClick={()=>setTab('exports')}><Download size={15}/> Exports <span>{project.renders.length}</span></button></div>
        {tab==='moments'?<><p className="sidebar-note">A starting point, not a prediction. Pick a thought and make it yours.</p>{project.candidates.length?<div className="candidate-list">{project.candidates.map((c,i)=><button className={`candidate ${start===c.start&&end===c.end?'selected':''}`} key={`${c.start}-${c.end}`} disabled={blocked} onClick={()=>select(c.start,c.end,c.title)}><div><span className="candidate-number">{String(i+1).padStart(2,'0')}</span><span>{time(c.start)} — {time(c.end)}</span><span className="candidate-duration">{Math.round(c.end-c.start)}s</span></div><strong>{c.title}</strong><small><Sparkles size={11}/> {c.reason}</small><CandidateEvidence candidate={c} status={intelligence}/></button>)}</div>:<div className="sidebar-empty"><Sparkles size={24}/><strong>The good bits are in there.</strong><p>Run local transcription to find moments, or set your own start and end times.</p></div>}
        <button className="button ghost analyze" disabled={blocked||!project.source||!health?.models[model]} onClick={()=>void action('transcribe',()=>api<Project>(`/projects/${project.id}/transcribe`,json({model})))}>{blocked?<LoaderCircle className="spin" size={16}/>:<Sparkles size={16}/>} {project.transcript.length?'Transcribe again':'Transcribe locally'}</button>{!health?.models[model]&&<p className="sidebar-note">Speech model unavailable. <a href="#settings">Set it up in Settings ↗</a></p>}</>:<div className="export-list">{project.renders.length?project.renders.map(r=><div className="export-item" key={r.id}><span className="export-icon"><Film size={19}/></span><div><strong>{r.title}</strong><span>{time(r.duration)} · {r.width} × {r.height} · MP4</span></div><a className="icon-button" href={`/api/projects/${project.id}/exports/${r.id}`} download aria-label={`Download ${r.title}`}><Download size={18}/></a></div>):<div className="sidebar-empty"><Download size={24}/><strong>Your finished clips go here.</strong><p>Choose a range and export your first MP4.</p></div>}</div>}
      </section>
      <section className="panel export-panel"><div className="panel-heading"><SettingsIcon/><h2>The finishing touches</h2></div><label>Frame</label><div className="aspect-picker">{[['vertical','9:16','Vertical'],['square','1:1','Square'],['original','↔','Original']].map(([v,ratio,name])=><button className={aspect===v?'selected':''} onClick={()=>{invalidateFraming();setAspect(v);}} disabled={blocked} key={v} aria-pressed={aspect===v}><span>{ratio}</span>{name}</button>)}</div><FramingPanel mode={framingMode} onMode={mode=>{if(mode==='manual')invalidateFraming();setFramingMode(mode);}} track={project.framing} usable={framingUsable} status={framingStatus} blocked={blocked} valid={valid&&!!project.source} aspect={aspect} onAnalyze={()=>void analyzeFraming()} onSeek={seek}/>{aspect!=='original'&&<label className="crop-control">{framingMode==='manual'?'Horizontal crop':'Manual crop / analysis fallback'} <span>{Math.round(crop*100)}%</span><input aria-label="Horizontal crop position" type="range" min="0" max="1" step="0.01" value={crop} disabled={blocked} onChange={e=>{invalidateFraming();setCrop(Number(e.target.value));}}/></label>}<label className="caption-toggle"><span><Captions size={16}/> Burn in captions</span><input type="checkbox" checked={withCaptions} disabled={blocked} onChange={e=>setWithCaptions(e.target.checked)}/></label>{withCaptions&&<><label className="sr-only" htmlFor="caption-style">Caption style</label><select id="caption-style" disabled={blocked} value={style} onChange={e=>setStyle(e.target.value)}><option value="plain">The classic · white</option><option value="bold">The bold one · warm yellow</option><option value="karaoke">The highlight · approximate word timing</option></select>{!draft.length&&<p className="muted small-text">No transcript yet. This clip will export without captions.</p>}</>}
        <button className="button primary export-button" disabled={blocked||!project.source||!valid||dirty||(framingMode!=='manual'&&!framingUsable)} onClick={()=>void render()}>{blocked?<LoaderCircle className="spin" size={17}/>:<Download size={17}/>} Export clip <span>{time(Math.max(0,end-start))}</span></button>{dirty?<p className="field-error">Save your transcript edits before exporting.</p>:<p className="local-note"><Check size={12}/> Clean MP4. No watermark. All yours.</p>}
      </section>
    </aside>
  </div>;
}
function SettingsIcon(){return <Scissors size={18}/>;}
