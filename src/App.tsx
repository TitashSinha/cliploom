import { useCallback, useEffect, useState } from 'react';
import { ArrowLeft, ArrowRight, Check, CircleAlert, FolderOpen, HardDrive, LoaderCircle, Plus, Settings2, ShieldCheck, Video, X } from 'lucide-react';
import { api, json } from './api';
import { busy, time, type Health, type Project, type ProjectSummary, type IntelligenceStatus, type FramingStatus } from './types';
import Landing from './components/Landing';
import Studio from './components/Studio';
import IntelligenceSettings from './components/IntelligenceSettings';
import { acceptProject } from './project-state';

function readRoute() { const hash=window.location.hash.slice(1); return hash.startsWith('studio/')||['library','settings'].includes(hash)?hash:'home'; }
export default function App() {
  const [route,setRoute] = useState(readRoute);
  const [health,setHealth] = useState<Health|null>(null);
  const [intelligence,setIntelligence] = useState<IntelligenceStatus|null>(null);
  const [framing,setFraming] = useState<FramingStatus|null>(null);
  const [textModel,setTextModel] = useState(()=>localStorage.getItem('cliploom-text-model')||'');
  const [project,setProject] = useState<Project|null>(null);
  const [library,setLibrary] = useState<ProjectSummary[]>([]);
  const [error,setError] = useState('');
  const [notice,setNotice] = useState('');
  const [loading,setLoading] = useState(false);
  const [model,setModel] = useState(()=>localStorage.getItem('cliploom-model')||'tiny');
  const updateProject = useCallback((incoming:Project)=>setProject(current=>acceptProject(current,incoming,readRoute())),[]);
  const onError = useCallback((message:string)=>{setError(message);setNotice('');},[]);
  const refreshHealth = useCallback(()=>api<Health>('/health').then(setHealth).catch(()=>onError('The local processor is unavailable. Start Cliploom with scripts/start.ps1, then refresh.')),[onError]);
  const refreshIntelligence = useCallback(()=>{
    void api<IntelligenceStatus>('/intelligence/status').then(status=>{setIntelligence(status);setTextModel(current=>status.local.models.includes(current)?current:status.local.models.includes(status.local.defaultModel)?status.local.defaultModel:status.local.models[0]||'');}).catch(()=>setIntelligence(null));
    void api<FramingStatus>('/framing/status').then(setFraming).catch(()=>setFraming(null));
  },[]);
  useEffect(()=>{refreshIntelligence();},[refreshIntelligence]);
  useEffect(()=>{localStorage.setItem('cliploom-text-model',textModel);},[textModel]);
  useEffect(()=>{void refreshHealth(); const change=()=>{setRoute(readRoute());setError('');};window.addEventListener('hashchange',change);return()=>window.removeEventListener('hashchange',change);},[refreshHealth]);
  useEffect(()=>{localStorage.setItem('cliploom-model',model);},[model]);
  const projectId=route.startsWith('studio/')?route.slice(7):null;
  useEffect(()=>{
    let cancelled=false;
    if (projectId) {setLoading(true);api<Project>(`/projects/${projectId}`).then(p=>{if(!cancelled)updateProject(p);}).catch(e=>{if(!cancelled){setProject(null);onError(e.message);}}).finally(()=>{if(!cancelled)setLoading(false);});}
    if (route==='library') {setLoading(true);api<ProjectSummary[]>('/projects').then(p=>{if(!cancelled)setLibrary(p);}).catch(e=>onError(e.message)).finally(()=>{if(!cancelled)setLoading(false);});}
    if(route==='settings'){void refreshHealth();refreshIntelligence();}
    return()=>{cancelled=true;};
  },[route,projectId,onError,refreshHealth,refreshIntelligence]);
  useEffect(()=>{
    if(!project||!busy(project)||project.id!==projectId)return;
    const timer=window.setInterval(()=>{api<Project>(`/projects/${projectId}`).then(updateProject).catch(e=>onError(e.message));},1200);
    return()=>clearInterval(timer);
  },[project?.id,project?.status,projectId,onError]);
  useEffect(()=>{
    if(project?.job?.kind==='importing'&&project.status==='completed'&&!project.transcript.length&&health?.models[model]) {
      api<Project>(`/projects/${project.id}/transcribe`,json({model})).then(updateProject).catch(e=>onError(e.message));
    }
  },[project?.job?.id,project?.status,health,model,onError]);
  async function imported(value:Project) {
    let latest=value;
    if(value.source&&!busy(value)&&health?.models[model]) {
      try{latest=await api<Project>(`/projects/${value.id}/transcribe`,json({model}));}catch(e){onError((e as Error).message);}
    }else if(value.source)setNotice('Your video is ready. Import captions, trim manually, or set up local transcription in Settings.');
    window.location.hash=`studio/${value.id}`;setProject(latest);window.scrollTo({top:0});
  }
  async function cancel(){if(!project)return;try{await api(`/projects/${project.id}/cancel`,{method:'POST'});setNotice('Cancellation requested. The current step will stop shortly.');}catch(e){onError((e as Error).message);}}
  const notify=(message:string)=>{setNotice(message);setError('');};
  return <>
    <a className="skip-link" href="#main">Skip to content</a>
    <div className="announcement"><span className="dot"/> YOUR CONTENT, ON YOUR TERMS. <span className="announcement-light">A little studio. Entirely yours.</span><ShieldCheck size={13}/></div>
    <header className="nav-wrap shell"><nav className="main-nav" aria-label="Main navigation"><a className="brand" href="#new-project" aria-label="Cliploom home"><span className="brand-mark"><i/><i/><i/></span>cliploom<span className="brand-star">✳</span></a><div className="nav-links"><a className={route==='home'?'current':''} href="#new-project">Create clips</a><a href="#library" className={route==='library'?'current':''}>My library</a><a href="#how-it-works">How it works</a></div><div className="nav-actions"><a className={`settings-link ${route==='settings'?'current':''}`} href="#settings" aria-label="Settings"><Settings2 size={18}/></a><a className="button small dark" href="#new-project"><Plus size={16}/> New project</a></div></nav></header>
    {(error||notice)&&<div className={`message shell ${error?'error':'notice'}`} role={error?'alert':'status'}><span>{error?<CircleAlert size={17}/>:<Check size={17}/>} {error||notice}</span><button className="icon-button" aria-label="Dismiss message" onClick={()=>{setError('');setNotice('');}}><X size={17}/></button></div>}
    {route==='home'&&<Landing health={health} onImport={imported} onError={onError}/>}
    {projectId&&<main className="shell app-page" id="main">{loading?<div className="empty-state"><LoaderCircle className="spin"/>Opening your studio…</div>:project?<>
      <div className="page-top"><div><a className="back-link" href="#library"><ArrowLeft size={14}/> My library</a><h1>{project.name}</h1><p>{time(project.duration)} source · {project.width} × {project.height} · Your personal edit</p></div><span className="pill"><span className="dot"/> LOCAL PROJECT</span></div>
      {busy(project)&&<div className="job-panel" role="status"><LoaderCircle className="spin" size={20}/><div><strong>{project.job?.message||'Working on your video'}</strong><span>{project.job?.kind==='analyzing'?'Analyzing with your selected engine. Video stays local.':'Processing locally. You can browse your library while this runs.'}</span><progress max={1} value={project.job?.progress||.01}/></div><button className="button ghost small" onClick={cancel}>Cancel</button></div>}
      {project.status==='failed'&&<div className="inline-alert" role="alert"><CircleAlert size={18}/><span>{project.job?.message||'Processing failed. Try another file or retry.'}</span></div>}
      <Studio key={project.id} project={project} health={health} model={model} intelligence={intelligence} framingStatus={framing} textModel={textModel} onTextModel={setTextModel} onUpdate={updateProject} onError={onError} notify={notify}/>
    </>:<div className="empty-state"><FolderOpen size={40}/><h2>We couldn’t open that project.</h2><a className="button primary" href="#library">Back to library</a></div>}</main>}
    {route==='library'&&<main className="shell app-page" id="main"><div className="page-top"><div><div className="eyebrow">A HOME FOR YOUR GOOD MOMENTS</div><h1>My library<span className="heading-dot">.</span></h1><p>Your videos, works in progress, and finished little stories.</p></div><a href="#new-project" className="button primary"><Plus size={17}/> New project</a></div>{loading?<div className="empty-state"><LoaderCircle className="spin"/>Loading your projects…</div>:library.length?<div className="library-grid">{library.map((p,i)=><a className="project-card" key={p.id} href={`#studio/${p.id}`}><div className={`project-art palette-${i%3}`}><Video size={40}/><span>{time(p.duration)}</span><i>CLIPLOOM / {String(i+1).padStart(2,'0')}</i></div><div className="project-card-body"><span className="feature-step">{new Date(p.createdAt).toLocaleDateString(undefined,{month:'short',day:'numeric',year:'numeric'})} · {p.status}</span><h2>{p.name}</h2><div><span>{p.clips} export{p.clips!==1?'s':''}</span><span className="circle-arrow"><ArrowRight size={16}/></span></div></div></a>)}</div>:<div className="empty-state"><span className="empty-icon"><FolderOpen size={38}/></span><h2>A little room for your next idea.</h2><p>Import your first video. Your projects and clips will live here.</p><a className="button primary" href="#new-project">Create your first project <ArrowRight size={17}/></a></div>}</main>}
    {route==='settings'&&<main className="shell app-page settings-page" id="main"><div className="page-top"><div><div className="eyebrow">YOUR STUDIO, YOUR SETUP</div><h1>Keep it local<span className="heading-dot">.</span></h1><p>A few essentials that keep your editing on your computer.</p></div><button className="button ghost" onClick={()=>{void refreshHealth();refreshIntelligence();}}>Refresh status</button></div><div className="settings-grid"><section className="panel"><div className="panel-heading"><HardDrive size={20}/><h2>Your local tools</h2></div>{[['Video processing',health?.ffmpeg],['Video inspection',health?.ffprobe],['YouTube import',health?.downloader]].map(([name,ready])=><div className="setting-status" key={String(name)}><span>{name}</span><span className={`status-tag ${ready?'ready':''}`}>{ready?<Check size={13}/>:<CircleAlert size={13}/>} {ready?'Ready':'Unavailable'}</span></div>)}<p className="muted small-text">Install FFmpeg and yt-dlp if unavailable, then restart the app so it can find them.</p><div className="storage-note"><FolderOpen size={18}/><div><strong>Your project folder</strong><code>{health?.dataDirectory||'Waiting for the local processor'}</code><span>Uploads up to {health?.maxUploadMB??2048} MB · Source videos up to 2 hours</span></div></div></section><section className="panel"><div className="panel-heading"><Video size={20}/><h2>Local transcription</h2></div><label htmlFor="model-select">Speech model</label><select id="model-select" value={model} onChange={e=>setModel(e.target.value)}><option value="tiny">Tiny — fastest, lighter accuracy</option><option value="base">Base — a little more detail</option><option value="small">Small — better accuracy, slower</option></select><div className="setting-status"><span>Selected model</span><span className={`status-tag ${health?.models[model]?'ready':''}`}>{health?.models[model]?'Installed':'Setup needed'}</span></div><p className="muted small-text">To install this model, run the command below from the Cliploom folder. This downloads model files once. Transcription then runs locally.</p><code className="command">.venv\Scripts\python.exe -m backend.setup_model --model {model}</code><p className="muted small-text">Refresh status after setup. You can always trim manually or import SRT captions without a model.</p></section><IntelligenceSettings status={intelligence} framing={framing} textModel={textModel} onModel={setTextModel}/><section className="panel privacy-panel"><ShieldCheck size={26}/><div><h2>A personal workspace.</h2><p>Source videos and exports stay in your local project folder. Speech, local text analysis, and framing run on your computer. Optional API analysis sends your saved transcript and goal to the configured provider only with consent each time; provider charges may apply. YouTube imports contact YouTube, and model setup downloads files. Caption timing and speaker framing are estimates; moment scores are editorial suggestions, not predictions.</p></div></section></div></main>}
    {route!=='home'&&<footer className="shell app-footer"><a className="brand" href="#new-project">cliploom<span>✳</span></a><span>YOUR STORIES. YOUR STUDIO.</span></footer>}
  </>;
}
