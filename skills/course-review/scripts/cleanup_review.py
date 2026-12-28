"""Preview or remove only a verified, task-created full lecture WAV after review."""
import argparse
import hashlib
import json
from pathlib import Path

def sha(path):
 with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--work-dir',type=Path,required=True);p.add_argument('--report',type=Path,required=True)
 p.add_argument('--audit',type=Path,required=True);p.add_argument('--validation',type=Path,required=True)
 p.add_argument('--execute',action='store_true');a=p.parse_args()
 root=a.work_dir.resolve();report_path=a.report.resolve();report_path.relative_to(root)
 report=json.loads(report_path.read_text(encoding='utf-8'));audit=json.loads(a.audit.read_text(encoding='utf-8'));validation=json.loads(a.validation.read_text(encoding='utf-8'))
 if isinstance(validation,list):
  if len(validation)!=1:raise ValueError('Use this lecture validation only')
  validation=validation[0]
 for flag in ['content_reviewed','gaps_reviewed','key_clips_saved','frames_sources_checked','rendered_pages_inspected']:
  if audit.get(flag) is not True:raise ValueError('Missing review attestation: '+flag)
 if not report.get('complete') or not validation.get('passed'):raise ValueError('Extraction or document validation incomplete')
 doc=Path(validation['file']).resolve()
 if sha(doc)!=validation['sha256'] or audit.get('document_sha256')!=validation['sha256']:raise ValueError('Document changed since review/validation')
 if audit.get('report_sha256')!=sha(report_path):raise ValueError('Audit does not refer to this extraction report')
 audio=Path(report['audio']['path']).resolve();audio.relative_to(root)
 if audio.parent!=report_path.parent or audio.name!='audio.wav':raise ValueError('Only this extractor-generated audio.wav is eligible')
 if report.get('local_source') and audio==Path(report['local_source']).resolve():raise ValueError('Never remove the original local source')
 if not audio.exists():print(json.dumps({'already_removed':True,'path':str(audio)}));return
 if sha(audio)!=report['audio']['sha256']:raise ValueError('Audio differs from the verified extraction')
 record={'audio':str(audio),'bytes':audio.stat().st_size,'sha256':report['audio']['sha256'],'document':str(doc),'document_sha256':validation['sha256'],'deleted':False}
 if a.execute:audio.unlink();record['deleted']=True;(report_path.parent/'cleanup.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps(record,ensure_ascii=False))

if __name__=='__main__':main()
