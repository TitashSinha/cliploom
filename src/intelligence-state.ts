import type { AnalysisOptions, CropPoint, FramingMode, FramingTrack, Project } from './types';

export type FramingSelection = {start: number; end: number; mode: FramingMode; aspect: string; invalidatedId: string | null};
type Source = Pick<Project,'source'|'width'|'height'|'duration'>;

/** Same absolute source-time piecewise linear interpolation used by FFmpeg export. */
export function interpolateCrop(points: CropPoint[], time: number): number {
  if (!points.length) return .5;
  if (time <= points[0].time) return points[0].crop;
  for (let i=1;i<points.length;i++) {
    const left=points[i-1], right=points[i];
    if (time<=right.time) return left.crop+(right.crop-left.crop)*(time-left.time)/(right.time-left.time);
  }
  return points[points.length-1].crop;
}

export function usableFraming(track: FramingTrack | undefined, selection: FramingSelection, source: Source): boolean {
  if (!track || track.version!==1 || track.analysisVersion!=='landmarks-motion-v2' || track.interpolation!=='linear' || !track.id || selection.invalidatedId===track.id) return false;
  if (track.start!==selection.start || track.end!==selection.end || track.mode!==selection.mode || track.aspect!==selection.aspect) return false;
  if (track.source.filename!==source.source || track.source.width!==source.width || track.source.height!==source.height || track.source.duration!==source.duration) return false;
  const points=track.points;
  return points.length>=2 && points.length<=96 && points[0].time===track.start && points[points.length-1].time===track.end && points.every((point,i)=>Number.isFinite(point.time)&&Number.isFinite(point.crop)&&point.crop>=0&&point.crop<=1&&(i===0||point.time>points[i-1].time));
}

/** Fail closed: selecting automatic framing must never produce a manual export. */
export function renderFraming(track: FramingTrack | undefined, selection: FramingSelection, source: Source): {framingId?: string} {
  if (selection.mode==='manual') return {};
  if (!usableFraming(track,selection,source)) throw new Error('Analyze framing for this selection before exporting, or choose Manual.');
  return {framingId:track!.id};
}

export function validateAnalysis(options: AnalysisOptions, context: {dirty: boolean; hasTranscript: boolean; localReady: boolean; apiReady: boolean}): string | null {
  if (context.dirty) return 'Save your transcript edits before analyzing.';
  if (!context.hasTranscript) return 'Add or transcribe captions before analyzing moments.';
  if (![options.minDuration,options.maxDuration].every(n=>Number.isFinite(n)&&n>=1&&n<=180)||options.minDuration>options.maxDuration) return 'Choose minimum and maximum durations from 1–180 seconds, with minimum first.';
  if (options.goal.length>1000) return 'Keep the content goal within 1,000 characters.';
  if (options.engine==='local'&&!context.localReady) return 'Choose an installed local text model, or use Basic suggestions.';
  if (options.engine==='api'&&!context.apiReady) return 'Configure the optional API in the server environment first.';
  if (options.engine==='api'&&!options.apiConsent) return 'Give explicit consent for this API analysis.';
  return null;
}
