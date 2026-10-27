import { ArrowDown, ArrowRight, AudioLines, Captions, Check, Crop, Download, Film, Play, Scissors, Sparkles } from 'lucide-react';
import type { Health, Project } from '../types';
import ImportCard from './ImportCard';

export default function Landing({health, onImport, onError}: {health:Health|null;onImport:(project:Project)=>void;onError:(message:string)=>void}) {
  return <>
    <main id="main">
      <section className="hero shell" id="new-project">
        <div className="hero-copy">
          <div className="eyebrow"><span className="tiny-spark">✳</span> A LITTLE LESS EDITING. A LOT MORE CREATING.</div>
          <h1>Good stories.<br/><span>Great little clips.</span></h1>
          <p className="hero-description">There’s a short worth sharing in every long video.<br className="desktop-break"/> Find your moments, add your style, and make the cut.</p>
          <div className="format-chips"><span><Film size={14}/> Podcasts</span><span><AudioLines size={14}/> Interviews</span><span><Play size={13}/> Your next idea</span></div>
          <div className="mini-workflow"><div className="mini-video"><div className="mini-bars">{Array.from({length:15},(_,i)=><i key={i} style={{height:`${12+(i*17%30)}px`}}/>)}</div><span>ONE LONG VIDEO</span></div><ArrowRight size={22}/><div className="mini-clips"><i><span>01</span></i><i><span>02</span></i><i><span>03</span></i></div><span className="hand-note">a few good moments ↗</span></div>
        </div>
        <ImportCard health={health} onImport={onImport} onError={onError}/>
      </section>
      <section className="benefit-strip shell" aria-label="Benefits"><span><Scissors size={18}/> Less timeline. More story.</span><span><Captions size={18}/> Captions with character.</span><span><Crop size={18}/> Made for every feed.</span><span><Download size={18}/> Clean MP4s. All yours.</span></section>
      <section className="workflow-section shell" id="how-it-works">
        <div className="section-heading"><div><div className="eyebrow">FROM LONG-FORM TO LITTLE GEMS</div><h2>Your content. A shorter story.</h2></div><p>Keep the good bits.<br/>We’ll help with the busywork.</p></div>
        <div className="feature-grid">
          <article className="feature-card peach"><div className="feature-art art-import"><div className="fake-file"><Film size={25}/><div><strong>the-full-conversation.mp4</strong><span>Big ideas. Plenty of possibilities.</span></div><Check size={16}/></div><div className="dashed-line"/><div className="art-pill"><UploadMark/> Drop it in. Start here.</div></div><span className="feature-step">01 / BRING YOUR VIDEO</span><h3>A long video.<br/>An easy beginning.</h3><p>Drop in a recording or paste a public YouTube link. Your next project starts with what you already have.</p></article>
          <article className="feature-card lavender"><div className="feature-art art-moments"><div className="quote-line"><span>00:24</span> “The thing nobody tells you…”</div><div className="moment-wave">{Array.from({length:35},(_,i)=><i key={i} style={{height:`${8+(i*23%49)}px`}}/>)}</div><div className="moment-highlight"><Sparkles size={13}/> A thought worth sharing <span>00:24—00:58</span></div></div><span className="feature-step">02 / FIND YOUR MOMENTS</span><h3>Less scrubbing.<br/>More “that’s the one.”</h3><p>Local speech recognition builds your transcript. Analyze moments with a local text model or use basic suggestions. You make the call.</p></article>
          <article className="feature-card sage"><div className="feature-art art-exports"><div className="portrait-card"><span className="portrait-orbit"/><Play size={24}/><strong>MAKE<br/><em>THE CUT.</em></strong><span className="portrait-time">00:32</span></div><div className="export-label"><Check size={14}/> Ready for your feed</div><div className="aspect-tags"><span>9:16</span><span>1:1</span><span>Original</span></div></div><span className="feature-step">03 / MAKE IT YOURS</span><h3>A little polish.<br/>A clip that feels like you.</h3><p>Tweak the cut, choose manual or local automatic framing, and style your captions. Preview your edit, then download a clean MP4.</p></article>
        </div>
      </section>
      <section className="caption-section shell" id="caption-styles"><div className="caption-copy"><div className="eyebrow">SAY IT WITH A LITTLE STYLE</div><h2>Words that<br/><em>look the part.</em></h2><p>Clean and quiet. Big and bold. A little movement. Pick a caption style, then make the words your own.</p><a className="text-link" href="#new-project">Give your video a new voice <ArrowRight size={16}/></a></div><div className="caption-samples"><div><span className="sample-caption clean">a thought worth sharing.</span><label>THE CLASSIC <span>Simple. Clear. Always in style.</span></label></div><div><span className="sample-caption bold">MAKE <em>IT COUNT.</em></span><label>THE BOLD ONE <span>A little louder, in a good way.</span></label></div><div><span className="sample-caption kinetic">one <em>word</em> at a time.</span><label>THE HIGHLIGHT <span>Approximate word-by-word timing.</span></label></div></div></section>
      <section className="faq-section shell"><div><div className="eyebrow">A FEW THINGS TO KNOW</div><h2>Small clips.<br/>Straight answers.</h2></div><div className="faq-list">
        <details><summary>Does my video leave my computer?</summary><p>Video, speech recognition, local moment analysis, framing, and exports stay on your computer. Optional API moment analysis sends your saved transcript and content goal to the configured provider only with your consent each time; usage may incur charges. Importing a YouTube link contacts YouTube. Model setup downloads files once.</p></details>
        <details><summary>What do the suggested moments mean?</summary><p>Local or optional API text analysis suggests complete moments with editorial scores for hook, clarity, payoff, and completeness. Basic mode uses transcript rules. Scores and speaker framing are estimates to review, not predictions of views or guarantees.</p></details>
        <details><summary>Can I edit without automatic transcription?</summary><p>Yes. Import SRT captions, write a transcript, or trim and export without captions. Local speech recognition is optional.</p></details>
        <details><summary>Are there watermarks or export credits?</summary><p>No watermarks or export credits. Local processing time and storage depend on your computer. Optional API text analysis uses your configured provider and may incur charges.</p></details>
      </div></section>
      <section className="bottom-cta shell"><span className="tiny-spark">✳</span><div><h2>Your next clip is already in there.</h2><p>Let’s find it.</p></div><a className="button primary" href="#new-project">Make the first cut <ArrowRight size={18}/></a></section>
    </main>
    <footer className="shell"><a href="#new-project" className="brand">cliploom<span>✳</span></a><p>A personal space for your next good story.</p><span>MADE TO MAKE MORE.</span></footer>
  </>;
}
function UploadMark(){return <ArrowDown size={14}/>;}
