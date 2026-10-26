import { useRef, useState } from 'react';
import { ArrowRight, Check, FileVideo, Link2, LoaderCircle, Upload, X } from 'lucide-react';
import type { Health, Project } from '../types';
import { api, json } from '../api';

export default function ImportCard({ health, onImport, onError }: { health: Health | null; onImport: (project: Project) => void | Promise<void>; onError: (message: string) => void }) {
  const [mode, setMode] = useState<'file'|'url'>('file');
  const [file, setFile] = useState<File|null>(null);
  const [url, setUrl] = useState('');
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  function choose(selected?: File) {
    if (!selected) return;
    if (!/\.(mp4|mov|webm|mkv)$/i.test(selected.name)) { onError('Choose an MP4, MOV, WebM, or MKV video.'); return; }
    if (selected.size > (health?.maxUploadMB ?? 2048)*1024*1024) { onError('This file exceeds the upload limit. Try a smaller video.'); return; }
    setFile(selected);
  }
  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (mode==='file' && !file) { input.current?.click(); return; }
    if (!health?.ffmpeg || !health.ffprobe) { onError('FFmpeg and ffprobe are required. Check Settings for setup instructions.'); return; }
    setUploading(true);
    try {
      const project = mode==='file'
        ? await api<Project>('/projects/upload', { method:'POST', headers:{'x-filename':encodeURIComponent(file!.name)}, body:file })
        : await api<Project>('/projects/url', json({url}));
      await onImport(project);
    } catch (error) { onError((error as Error).message); }
    finally { setUploading(false); }
  }
  return <form className="import-card" onSubmit={submit} aria-label="Create a clip project">
    <div className="card-eyebrow"><span className="dot"/> YOUR NEXT GOOD CLIP STARTS HERE <span className="step-number">01</span></div>
    <div className="import-tabs" role="tablist" aria-label="Video source">
      <button type="button" role="tab" aria-selected={mode==='file'} className={mode==='file'?'selected':''} onClick={()=>setMode('file')} disabled={uploading}><Upload size={16}/> Upload a video</button>
      <button type="button" role="tab" aria-selected={mode==='url'} className={mode==='url'?'selected':''} onClick={()=>setMode('url')} disabled={uploading}><Link2 size={16}/> Paste a link</button>
    </div>
    {mode==='file' ? <div className={`drop-area ${dragging?'dragging':''} ${file?'has-file':''}`}
      onDragOver={e=>{e.preventDefault(); if (!uploading) setDragging(true);}} onDragLeave={()=>setDragging(false)} onDrop={e=>{e.preventDefault();setDragging(false);if(!uploading)choose(e.dataTransfer.files[0]);}}>
      <input ref={input} className="sr-only" type="file" accept=".mp4,.mov,.webm,.mkv" aria-label="Choose source video" disabled={uploading} onChange={e=>choose(e.target.files?.[0])}/>
      <button type="button" className="drop-target" onClick={()=>input.current?.click()} disabled={uploading}>
        <span className="upload-icon">{file?<FileVideo size={27}/>:<Upload size={27}/>}</span>
        <strong>{file?file.name:<>Drop your video here, <span>or browse</span></>}</strong>
        <span>{file?`${(file.size/1024/1024).toFixed(1)} MB · Ready to make something good`:`MP4, MOV, WebM, MKV · Up to ${(health?.maxUploadMB??2048)/1024} GB`}</span>
      </button>
      {file && <button type="button" className="icon-button remove-file" aria-label="Remove selected video" onClick={()=>setFile(null)} disabled={uploading}><X size={16}/></button>}
    </div> : <div className="url-area"><label htmlFor="source-url">Public YouTube video URL</label><div className="input-icon"><Link2 size={18}/><input id="source-url" type="url" required placeholder="https://youtube.com/watch?v=…" value={url} onChange={e=>setUrl(e.target.value)} disabled={uploading}/></div><p>Use a public video you own or have permission to repurpose. You can also upload a file.</p></div>}
    <div className="import-detail"><span><Check size={14}/> No watermark</span><span><Check size={14}/> No subscription</span><span><Check size={14}/> Yours to keep</span></div>
    <button className="button primary generate" type="submit" disabled={uploading || !health}>{uploading?<><LoaderCircle className="spin" size={19}/> Importing your video…</>:<>Find my clips <ArrowRight size={19}/></>}</button>
    <p className="local-note"><span className="dot"/> Processed on your computer. Your videos stay with you.</p>
  </form>;
}
