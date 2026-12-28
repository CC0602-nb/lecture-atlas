"""Index course PPTX/PDF/DOCX without editing originals; slide numbers follow real deck order."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import posixpath
import xml.etree.ElementTree as ET
import zipfile

def text_xml(data):
 root=ET.fromstring(data)
 return '\n'.join(''.join(n.itertext()) for n in root.iter() if n.tag.rsplit('}',1)[-1]=='t')

def pptx(path):
 ns={'p':'http://schemas.openxmlformats.org/presentationml/2006/main','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
 with zipfile.ZipFile(path) as z:
  rels={r.attrib['Id']:r.attrib['Target'] for r in ET.fromstring(z.read('ppt/_rels/presentation.xml.rels'))}
  slides=ET.fromstring(z.read('ppt/presentation.xml')).find('p:sldIdLst',ns)
  pages=[]
  for page,slide in enumerate(slides if slides is not None else [],1):
   target=rels[slide.attrib['{'+ns['r']+'}id']]
   entry=target.lstrip('/') if target.startswith('/') else posixpath.normpath(posixpath.join('ppt',target))
   pages.append({'page':page,'text':text_xml(z.read(entry)),'part':entry,'notice':'Text only: visually inspect diagrams, images, animation and speaker annotations separately.'})
  return pages

def pdf(path):
 if importlib.util.find_spec('pypdf'):
  from pypdf import PdfReader
  r=PdfReader(path)
  return [{'page':i+1,'printed_label':r.page_labels[i],'text':p.extract_text() or ''} for i,p in enumerate(r.pages)]
 if importlib.util.find_spec('fitz'):
  import fitz
  with fitz.open(path) as r:return [{'page':i+1,'text':p.get_text()} for i,p in enumerate(r)]
 raise RuntimeError('PDF library unavailable in this Python; use an existing document runtime, not automatic installation')

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source-dir',type=Path,action='append',required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 files=set()
 for root in a.source_dir:
  if not root.is_dir():raise ValueError('Source directory does not exist: '+str(root))
  files.update(f.resolve() for f in root.rglob('*') if f.is_file() and f.suffix.lower() in {'.pptx','.pdf','.docx','.ppt'})
 items=[]
 for file in sorted(files):
  with file.open('rb') as f:sha=hashlib.file_digest(f,'sha256').hexdigest()
  row={'path':str(file),'sha256':sha,'bytes':file.stat().st_size,'status':'indexed'}
  try:
   if file.suffix.lower()=='.pptx':row['pages']=pptx(file)
   elif file.suffix.lower()=='.pdf':row['pages']=pdf(file)
   elif file.suffix.lower()=='.docx':
    with zipfile.ZipFile(file) as z:row['text']=text_xml(z.read('word/document.xml'))
    row['notice']='Locate by heading/task/table; no invented Word page numbers.'
   else:row.update(status='needs_format_conversion',notice='Legacy PPT: use an available presentation renderer; preserve original.')
  except Exception as e:row.update(status='needs_attention',error_class=type(e).__name__,notice=str(e) if isinstance(e,RuntimeError) else 'Inspect source with an appropriate document tool')
  items.append(row)
 a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps({'sources':items},ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps({'output':str(a.output.resolve()),'files':len(items),'pages':sum(len(i.get('pages',[])) for i in items),'attention':[{'path':i['path'],'status':i['status']} for i in items if i['status']!='indexed']},ensure_ascii=False))

if __name__=='__main__':main()
