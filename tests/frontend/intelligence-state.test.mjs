import test from 'node:test';
import assert from 'node:assert/strict';
import { interpolateCrop, usableFraming, renderFraming, validateAnalysis } from '../../src/intelligence-state.ts';
import { busy } from '../../src/types.ts';
const track = {version:1,analysisVersion:'landmarks-motion-v2',id:'track',start:10,end:20,mode:'speaker',aspect:'vertical',interpolation:'linear',source:{filename:'source.mp4',width:1920,height:1080,duration:30},points:[{time:10,crop:.2,confidence:.8},{time:12,crop:.8,confidence:.7},{time:20,crop:.4,confidence:.1}]};
const selection={start:10,end:20,mode:'speaker',aspect:'vertical',invalidatedId:null};
const source={source:'source.mp4',width:1920,height:1080,duration:30};
test('preview uses exact source-time linear interpolation and endpoint clamps',()=>{
  assert.equal(interpolateCrop(track.points,0),.2);
  assert.equal(interpolateCrop(track.points,11),.5);
  assert.equal(interpolateCrop(track.points,12),.8);
  assert.ok(Math.abs(interpolateCrop(track.points,16)-.6)<1e-12);
  assert.equal(interpolateCrop(track.points,30),.4);
});
test('only matching current source, mode, exact range and aspect can use a track',()=>{
  assert.equal(usableFraming(track,selection,source),true);
  for(const change of [{start:10.00000001},{end:19},{mode:'face'},{mode:'manual'},{aspect:'square'},{invalidatedId:'track'}]) assert.equal(usableFraming(track,{...selection,...change},source),false);
  assert.equal(usableFraming(track,selection,{...source,source:'new.mp4'}),false);
  assert.equal(usableFraming(track,selection,{...source,width:1280}),false);
  assert.equal(usableFraming({...track,analysisVersion:'landmarks-motion-v1'},selection,source),false);
});
test('invalid knots cannot become preview or export paths',()=>{
  for(const points of [[],[{time:10,crop:NaN}], [{time:10,crop:.1},{time:10,crop:.2}], [{time:10,crop:2},{time:20,crop:.2}], [{time:11,crop:.2},{time:20,crop:.2}]]) assert.equal(usableFraming({...track,points},selection,source),false);
});
test('automatic export requires a valid track; manual export has no framing id',()=>{
  assert.deepEqual(renderFraming(track,selection,source),{framingId:'track'});
  assert.deepEqual(renderFraming(undefined,{...selection,mode:'manual'},source),{});
  assert.throws(()=>renderFraming(undefined,selection,source),/Analyze framing/);
  assert.throws(()=>renderFraming(track,{...selection,invalidatedId:'track'},source),/Analyze framing/);
});
test('analysis requires saved transcript, valid bounded durations and per-call API consent',()=>{
  const options={engine:'local',model:'qwen3.5:4b',goal:'Useful thoughts',minDuration:20,maxDuration:60,apiConsent:false};
  assert.equal(validateAnalysis(options,{dirty:false,hasTranscript:true,localReady:true,apiReady:false}),null);
  const context={dirty:false,hasTranscript:true,localReady:true,apiReady:true};
  assert.match(validateAnalysis(options,{...context,dirty:true}),/Save/);
  assert.match(validateAnalysis({...options,minDuration:NaN},context),/duration/i);
  assert.match(validateAnalysis({...options,maxDuration:181},context),/duration/i);
  assert.match(validateAnalysis({...options,minDuration:70},context),/duration/i);
  assert.match(validateAnalysis({...options,engine:'api'},context),/consent/i);
  assert.equal(validateAnalysis({...options,engine:'api',apiConsent:true},context),null);
});
test('analysis and tracking keep polling and editing locks active',()=>{
  assert.equal(busy({status:'analyzing'}),true);
  assert.equal(busy({status:'tracking'}),true);
});
