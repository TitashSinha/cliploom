import { useEffect, useState } from 'react';
import { LoaderCircle, Sparkles } from 'lucide-react';
import { validateAnalysis } from '../intelligence-state';
import type { AnalysisOptions, Candidate, IntelligenceStatus, Project } from '../types';

export default function AnalysisPanel({project,status,textModel,onModel,blocked,dirty,onAnalyze}:{project:Project;status:IntelligenceStatus|null;textModel:string;onModel:(model:string)=>void;blocked:boolean;dirty:boolean;onAnalyze:(options:AnalysisOptions)=>Promise<void>}) {
  const [engine,setEngine]=useState<'local'|'api'>('local');
  const [goal,setGoal]=useState('Find useful, complete standalone moments.');
  const [minDuration,setMin]=useState(20),[maxDuration,setMax]=useState(60),[consent,setConsent]=useState(false);
  useEffect(()=>{setConsent(false);},[JSON.stringify(project.transcript),dirty,status?.api.providerHost,status?.api.model]);
  const localReady=!!status?.local.available&&!!textModel&&!!status.local.models.includes(textModel);
  const options:AnalysisOptions={engine,model:engine==='local'?textModel:undefined,goal,minDuration,maxDuration,apiConsent:engine==='api'&&consent};
  const context={dirty,hasTranscript:project.transcript.length>0,localReady,apiReady:!!status?.api.configured};
  const issue=validateAnalysis(options,context);
  const basicIssue=validateAnalysis({...options,engine:'basic'},context);
  async function analyze(basic=false){
    const request=basic?{...options,engine:'basic' as const,model:undefined,apiConsent:false}:options;
    if(validateAnalysis(request,context))return;
    setConsent(false);
    await onAnalyze(request);
  }
  return <div className="analysis-controls">
    <div className="control-heading"><Sparkles size={15}/><h3>Find your next moment</h3><a href="#settings">Setup ↗</a></div>
    <p className="intelligence-note">Editorial suggestions, never a prediction of views. Review the source and make the final cut.</p>
    <fieldset disabled={blocked} className="intelligence-fields">
      <label htmlFor="analysis-engine">Analysis engine</label><select id="analysis-engine" value={engine} onChange={e=>{setEngine(e.target.value as 'local'|'api');setConsent(false);}}><option value="local">Local · Ollama</option><option value="api">Optional API · transcript text only</option></select>
      {engine==='local'?<><label htmlFor="analysis-model">Local text model</label><select id="analysis-model" value={textModel} onChange={e=>{onModel(e.target.value);setConsent(false);}}>{!status?.local.models.length&&<option value="">No installed model found</option>}{status?.local.models.map(model=><option key={model} value={model}>{model}</option>)}</select>{!localReady&&<p className="intelligence-note">{status?.local.error||'Local text analysis is unavailable. Set it up in Settings or use Basic suggestions below.'}</p>}</>:<div className="api-disclosure"><strong>{status?.api.configured?`${status.api.providerHost} · ${status.api.model}`:'API is not configured'}</strong><p>Each API analysis sends the saved transcript and your goal to this provider. Usage may incur charges. Source video stays local.</p><label className="consent-control"><input type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)} disabled={!status?.api.configured}/><span>I consent to this one API analysis and any provider charges.</span></label></div>}
      <label htmlFor="analysis-goal">Content goal <span className="muted">{goal.length}/1000</span></label><textarea id="analysis-goal" value={goal} maxLength={1000} rows={2} onChange={e=>{setGoal(e.target.value);setConsent(false);}}/>
      <div className="duration-fields"><label>Minimum seconds<input aria-label="Minimum suggestion duration" type="number" min={1} max={180} value={minDuration} onChange={e=>{setMin(Number(e.target.value));setConsent(false);}}/></label><label>Maximum seconds<input aria-label="Maximum suggestion duration" type="number" min={1} max={180} value={maxDuration} onChange={e=>{setMax(Number(e.target.value));setConsent(false);}}/></label></div>
      <button className="button dark analysis-action" disabled={!!issue} onClick={()=>void analyze()}>{project.status==='analyzing'?<LoaderCircle className="spin" size={15}/>:<Sparkles size={15}/>} {engine==='api'?'Analyze with API':'Analyze locally'}</button>
      {issue&&<p className="intelligence-note">{issue}</p>}
      <button className="button ghost analysis-action" disabled={!!basicIssue} onClick={()=>void analyze(true)}>Use Basic suggestions</button>
    </fieldset>
    <p className="intelligence-note">Basic uses transcript rules without a text model. Existing results stay visible if analysis fails.</p>
    {project.analysis&&<div className="analysis-provenance"><strong>{project.analysis.engine==='basic'?'Basic heuristic':project.analysis.engine==='api'?'API editorial analysis':'Local editorial analysis'}{project.analysis.model?` · ${project.analysis.model}`:''}</strong><span>{project.analysis.label}</span><span>Goal: {project.analysis.goal}</span><span>{project.analysis.minDuration}–{project.analysis.maxDuration}s · {new Date(project.analysis.createdAt).toLocaleString()}</span></div>}
  </div>;
}

export function CandidateEvidence({candidate,status}:{candidate:Candidate;status:IntelligenceStatus|null}) {
  const editorial=(candidate.engine==='local'||candidate.engine==='api')&&candidate.scores;
  const labels={hook:'Hook',clarity:'Clarity',payoff:'Payoff',completeness:'Completeness'};
  return <div className="candidate-evidence"><span className="candidate-origin">{editorial?`${candidate.engine==='local'?'Local':'API'} · ${candidate.model||'text model'} · Editorial ${candidate.score}/100`:'Basic heuristic'}</span>{editorial&&<span className="score-breakdown">{Object.entries(candidate.scores!).map(([key,value])=><span key={key}>{status?.rubric.find(r=>r.key===key)?.label||labels[key as keyof typeof labels]} <b>{value}/5</b></span>)}</span>}{!!candidate.sourceSegments?.length&&<span className="candidate-sources">Source segments {candidate.sourceSegments.map(i=>i+1).join(', ')}</span>}</div>;
}
