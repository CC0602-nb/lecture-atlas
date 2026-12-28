"""Local course ASR: continuous enhanced review, optional VAD index, and dual-model windows."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import time
import wave

os.environ['HF_HUB_OFFLINE']='1'
os.environ['HF_HUB_DISABLE_TELEMETRY']='1'

def digest(path):
 with open(path,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def atomic(path,data):
 temp=path.with_suffix(path.suffix+'.tmp')
 temp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8');temp.replace(path)

def encode_mp3(samples,rate,path):
 import av
 from fractions import Fraction
 with av.open(str(path),'w',format='mp3') as out:
  stream=out.add_stream('libmp3lame',rate=rate);stream.layout='mono';stream.bit_rate=64000;stream.codec_context.format='s16p'
  for start in range(0,len(samples),1152):
   frame=av.AudioFrame.from_ndarray(samples[start:start+1152].reshape(1,-1),format='s16p',layout='mono')
   frame.sample_rate=rate;frame.pts=start;frame.time_base=Fraction(1,rate)
   for packet in stream.encode(frame):out.mux(packet)
  for packet in stream.encode(None):out.mux(packet)

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('audio',type=Path);p.add_argument('--output-dir',type=Path,required=True)
 p.add_argument('--sense-model',type=Path,required=True);p.add_argument('--whisper-model',type=Path)
 p.add_argument('--mode',choices=['full','vad','windows'],default='full')
 p.add_argument('--jobs',type=Path);p.add_argument('--language',default='zh');p.add_argument('--threads',type=int,default=4)
 p.add_argument('--timeline-offset',type=float,default=0)
 a=p.parse_args()
 if a.mode=='windows' and not a.jobs:p.error('windows requires --jobs')
 if a.mode=='vad' and a.timeline_offset!=0:p.error('VAD gap manifests require a complete, zero-origin lecture audio')
 if not 1<=a.threads<=8:p.error('threads must be 1..8')
 import numpy as np
 import sherpa_onnx
 out=a.output_dir.resolve();out.mkdir(parents=True,exist_ok=True)
 model=a.sense_model/'model.int8.onnx';tokens=a.sense_model/'tokens.txt'
 for f in [a.audio,model,tokens]:
  if not f.is_file():raise FileNotFoundError(f.name)
 with wave.open(str(a.audio),'rb') as source:
  rate=source.getframerate()
  if (rate,source.getnchannels(),source.getsampwidth())!=(16000,1,2):raise ValueError('Expected completed 16 kHz mono PCM16 WAV')
  duration=source.getnframes()/rate
  if duration<=0:raise ValueError('Audio has no samples; verify extraction before transcription')
  def read(start,end):
   source.setpos(round(start*rate));count=round(end*rate)-round(start*rate)
   samples=np.frombuffer(source.readframes(count),dtype='<i2').copy()
   if len(samples)!=count:raise ValueError('Incomplete window read')
   return samples
  identity={'source':str(a.audio.resolve()),'sha256':digest(a.audio),'mode':a.mode,'language':a.language,'offset':a.timeline_offset,
            'sense_model':str(model.resolve()),'model_bytes':model.stat().st_size,'model_mtime_ns':model.stat().st_mtime_ns,
            'whisper_model':str(a.whisper_model.resolve()) if a.whisper_model else None,'version':1,
            'jobs_sha256':digest(a.jobs) if a.jobs else None}
  result_path=out/'transcript.json'
  result=json.loads(result_path.read_text(encoding='utf-8')) if result_path.exists() else {'identity':identity,'duration':duration,'complete':False,'raw_machine_unverified':True,'segments':[],'jobs':[]}
  if result['identity']!=identity:raise ValueError('Output belongs to a different source/settings; use a separate output directory')
  if result.get('complete'):print(json.dumps({'already_complete':True,'output':str(result_path)}));return
  recognizer=sherpa_onnx.OfflineRecognizer.from_sense_voice(model=str(model),tokens=str(tokens),provider='cpu',num_threads=a.threads,language=a.language,use_itn=True)
  whisper=None
  def decode(raw,enhance,second=False):
   nonlocal whisper
   values=raw.astype(np.float32)/32768
   rms=float(np.sqrt(np.mean(values.astype(np.float64)**2)));peak=float(np.max(np.abs(values)))
   db=20*math.log10(rms) if rms else -120
   gain=max(0,min(24,-23-db,20*math.log10(.98/peak) if peak else 24)) if enhance else 0
   amplified=np.clip(values*10**(gain/20),-.98,.98)
   stream=recognizer.create_stream();stream.accept_waveform(rate,amplified);recognizer.decode_stream(stream)
   data={'text':stream.result.text.strip(),'rms_dbfs':round(db,2),'gain_db':round(gain,2),'whisper':[]}
   if second:
    if not a.whisper_model:raise ValueError('Dual-model window requires --whisper-model')
    if whisper is None:
     from faster_whisper import WhisperModel
     whisper=WhisperModel(str(a.whisper_model),device='cpu',compute_type='int8',cpu_threads=a.threads,local_files_only=True)
    language=None if a.language=='auto' else a.language
    segments,_=whisper.transcribe(amplified,language=language,beam_size=3,vad_filter=False,condition_on_previous_text=False,temperature=0)
    data['whisper']=[{'start':s.start,'end':s.end,'text':s.text,'no_speech_prob':s.no_speech_prob} for s in segments]
   return data
  if a.mode=='vad':
   from faster_whisper.vad import VadOptions,get_speech_timestamps
   raw=read(0,duration).astype(np.float32)/32768
   regions=get_speech_timestamps(raw,vad_options=VadOptions(min_speech_duration_ms=250,max_speech_duration_s=28,min_silence_duration_ms=500,speech_pad_ms=200),sampling_rate=rate)
   del raw
   plan=[];cursor=0
   for r in regions:
    left,right=r['start']/rate,r['end']/rate
    if left>cursor:plan.append((cursor,left,'not_selected_by_vad'))
    for start in np.arange(left,right,28):plan.append((float(start),min(right,float(start)+28),'speech_candidate'))
    cursor=right
   if cursor<duration:plan.append((cursor,duration,'not_selected_by_vad'))
   result['detector_covered_full_audio']=True
   result['notice']='VAD selection is not effective teaching time; gaps can contain quiet speech.'
   for index,(start,end,kind) in enumerate(plan):
    if index<len(result['segments']):continue
    row={'start':start,'end':end,'kind':kind,'text':''}
    if kind=='speech_candidate':row.update(decode(read(start,end),False))
    result['segments'].append(row)
    if index%25==0:atomic(result_path,result);print(json.dumps({'mode':'vad','segments':index+1,'total':len(plan)}),flush=True)
  else:
   jobs=json.loads(a.jobs.read_text(encoding='utf-8-sig')) if a.jobs else [dict(id=f'continuous-{s:04}',title='连续增强复核',start=max(0,s-2),end=min(duration,s+600),dual=False,retain=False) for s in range(0,math.ceil(duration),600)]
   if len({j['id'] for j in jobs})!=len(jobs):raise ValueError('Duplicate job IDs')
   for job in jobs:
    if not re.fullmatch(r'[A-Za-z0-9_-]+',job['id']) or not 0<=job['start']<job['end']<=duration:raise ValueError('Invalid job/window')
    if any(j['id']==job['id'] for j in result['jobs']):continue
    begin=time.monotonic();samples=read(job['start'],job['end']);rows=[]
    for at in range(0,len(samples),20*rate):
     part=samples[at:at+20*rate];start=a.timeline_offset+job['start']+at/rate
     row={'start':start,'end':start+len(part)/rate,'kind':'continuous_window','vad_filter':False,**decode(part,True,job.get('dual',a.mode=='windows'))}
     for w in row['whisper']:w['start']+=start;w['end']+=start
     rows.append(row)
    saved={**job,'rows':rows,'elapsed_seconds':round(time.monotonic()-begin,2)}
    if job.get('retain'):
     clips=out/'clips';clips.mkdir(exist_ok=True);mp3=clips/(job['id']+'.mp3');encode_mp3(samples,rate,mp3)
     saved['clip']={'id':job['id'],'title':job.get('title',job['id']),'start':a.timeline_offset+job['start'],'end':a.timeline_offset+job['end'],'path':str(mp3),'volume_processing':'none'}
    result['jobs'].append(saved);result['segments'].extend(rows);atomic(result_path,result)
    lines=[]
    for r in rows:
     lines.append(f"{r['start']:.3f}-{r['end']:.3f} gain={r['gain_db']} SV: {r['text']}")
     lines.extend(f" WH {w['start']:.3f}-{w['end']:.3f}: {w['text']}" for w in r['whisper'])
    (out/(job['id']+'.txt')).write_text('\n'.join(lines),encoding='utf-8')
    print(json.dumps({'mode':a.mode,'job':job['id'],'elapsed':saved['elapsed_seconds']}),flush=True)
  result['complete']=True;atomic(result_path,result)
  if a.mode=='vad':(out/'transcript.txt').write_text('\n'.join(f"{s['start']:.3f}-{s['end']:.3f} {s['kind']}: {s['text']}" for s in result['segments']),encoding='utf-8')
  atomic(out/'clips.json',[j['clip'] for j in result['jobs'] if j.get('clip')])
  print(json.dumps({'complete':True,'mode':a.mode,'duration':duration,'output':str(result_path)}),flush=True)

if __name__=='__main__':main()
