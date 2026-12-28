"""Build an offline course review from explicitly reviewed notes and evidence paths."""
import argparse
import base64
from html import escape
import json
import mimetypes
import os
import re
from tempfile import NamedTemporaryFile
from urllib.parse import quote, urlsplit
from pathlib import Path

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('notes',type=Path);p.add_argument('--output',type=Path,required=True);p.add_argument('--mirror',type=Path)
 p.add_argument('--include-gap-locator',action='store_true',help='Link the explicitly requested gap list from coverage.locator_path')
 a=p.parse_args();notes=json.loads(a.notes.read_text(encoding='utf-8-sig'));base=a.notes.resolve().parent
 h=lambda x:escape(str(x),quote=True)
 def resolve(value):
  path=Path(value);return path.resolve() if path.is_absolute() else (base/path).resolve()
 # Compute all highlighted intervals independently. Overlaps keep all evidence types.
 labels=(('focus','key-phrase','课堂重点'),('past_focus','past-phrase','往年题相关'),('blank_focus','blank-phrase','原词填空练习'))
 def marked(text,scope):
  text=str(text)
  spans=[];edges={0,len(text)}
  for field,style,label in labels:
   for phrase in set(scope.get(field,[])):
    if not phrase.strip():continue
    left=r'(?<![A-Za-z0-9_])' if phrase[0].isascii() and phrase[0].isalnum() else ''
    right=r'(?![A-Za-z0-9_])' if phrase[-1].isascii() and phrase[-1].isalnum() else ''
    for m in re.finditer(left+re.escape(phrase)+right,text,re.IGNORECASE):
     spans.append((*m.span(),style,label));edges.update(m.span())
  if not spans:return h(text)
  parts=[];edges=sorted(edges)
  for start,end in zip(edges,edges[1:]):
   styles={style:label for lo,hi,style,label in spans if lo<=start<hi}
   part=h(text[start:end])
   if styles:
    part='<strong class="'+' '.join(styles)+'" title="'+' · '.join(styles.values())+'">'+part+'</strong>'
   parts.append(part)
  return ''.join(parts)
 def paragraphs(items,scope=None):return ''.join('<p>'+marked(v,scope or {})+'</p>' for v in items)
 def table(headers,rows):return '<table><thead><tr>'+''.join('<th>'+h(v)+'</th>' for v in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+h(v)+'</td>' for v in row)+'</tr>' for row in rows)+'</tbody></table>'
 def datauri(file):
  path=resolve(file);mime=mimetypes.guess_type(path.name)[0]
  if not path.is_file() or not (mime or '').startswith(('image/','audio/')):raise ValueError('Missing/non-media evidence: '+str(path))
  return 'data:'+mime+';base64,'+base64.b64encode(path.read_bytes()).decode('ascii')
 def figure(item):return '<figure class="evidence"><img loading="lazy" src="'+datauri(item['path'])+'" alt="'+h(item['caption'])+'"><figcaption>'+h(item['caption'])+'</figcaption></figure>'
 def figures(items,first_visible=False):
  result=[]
  for index,item in enumerate(items):
   source_only=item.get('kind')=='source' or ('kind' not in item and item['caption'].startswith('原件清晰页'))
   content=figure(item)
   if source_only and not (first_visible and index==0):
    content='<details><summary>查看对应原课件页</summary>'+content+'</details>'
   result.append(content)
  return ''.join(result)
 def audio(item):
  if isinstance(item,str):
   item=clips[item]
  expected=item['end']-item['start']
  if not 0<=item['start']<item['end']<float('inf'):raise ValueError('Invalid audio clip interval')
  result=['<div class="audio"><strong>'+h(item['title'])+'</strong><span>原录像 '+tc(item['start'])+'–'+tc(item['end'])+' · '+h(item.get('processing_note','原音量'))+'</span>',
          '<audio controls preload="metadata" data-expected="'+str(expected)+'" src="'+datauri(item['path'])+'"></audio>']
  if item.get('quote'):
   result.append('<p><b>原声节录</b>　<q>'+h(item['quote'])+'</q></p>')
  if (item.get('translation') or '').strip():
   result.append('<p lang="zh-CN"><b>原声中文</b>　'+h(item['translation'])+'</p>')
  else:
   result.append('<p class="uncertain" lang="zh-CN">中文译文待核</p>')
  result.append('</div>')
  return ''.join(result)
 def local_link(path,label,page=None):
  path=resolve(path)
  if not path.exists():raise ValueError('Source link does not exist: '+str(path))
  # Preserve identical mirrors. Use a file URI only when a shared relative URL is impossible.
  try:
   rel=Path(os.path.relpath(path,a.output.resolve().parent))
   shared=not a.mirror or (a.mirror.resolve().parent/rel).resolve()==path
   url=quote(rel.as_posix()) if shared else path.as_uri()
  except ValueError:
   url=path.as_uri()  # Different Windows drives
  if page is not None:
   if type(page) is not int or page<1:raise ValueError('source_page must be a positive integer')
   if path.suffix.lower()=='.pdf':url+=f'#page={page}'
  return '<a href="'+h(url)+'">'+h(label)+'</a>'
 def notices(section):
  result=[]
  for item in section.get('assignment_tips',[]):
   rule=item['rule'].strip();source=item.get('source','').strip();time=item.get('time','').strip()
   if not rule or not (source or time):raise ValueError('Assignment tip needs a rule and a source or recording time')
   label=item.get('label','作业要求')
   result.append('<aside class="assignment-tip"><strong>'+h(label)+'</strong><p><b>'+h(rule)+'</b></p>')
   if item.get('detail'):result.append('<p>'+h(item['detail'])+'</p>')
   result.append('<small>'+h(' · '.join(x for x in (time,source) if x))+'</small></aside>')
  for tip in section.get('exam_tips',[]):
   statement=tip['statement'].strip();seconds=tip['seconds']
   if not statement or type(seconds) not in (int,float) or not 0<=seconds<float('inf'):
    raise ValueError('Exam tip requires a statement and nonnegative recording time')
   scope=(tip.get('scope') or '').strip() or '所指位置待核'
   result.append('<aside class="exam-tip"><strong>老师明确的考试提示</strong>'
                 f'<p>{h(statement)}</p><small>原录像 {tc(seconds)} · {h(scope)}</small></aside>')
  return ''.join(result)
 def clarification(value,seen):
  if not value:return ''
  if isinstance(value,str):
   body=[value.strip()] if value.strip() else []
   heading='<h4>难点解析</h4>'
  else:
   if not isinstance(value,dict):raise ValueError('Clarification requires text or a question and body')
   items=value.get('body',[])
   if not isinstance(items,list) or any(not isinstance(v,str) for v in items):raise ValueError('Clarification body requires a list of paragraphs')
   body=[v.strip() for v in items if v.strip()]
   question=value.get('question','')
   if body and not (isinstance(question,str) and question.strip()):raise ValueError('Clarification requires a question heading')
   heading='<small>难点解析</small><h4>'+h(question)+'</h4>'
  key=tuple(body)
  if not body or key in seen:return ''
  seen.add(key)
  return '<aside class="clarification">'+heading+paragraphs(body)+'</aside>'
 ids={'top','coverage','source-guide','self-check','toggle-focus','show-slides','slide-viewer','question-index'}
 def register(value):
  if not isinstance(value,str) or not re.fullmatch(r'[\w.:-]+',value) or value in ids:
   raise ValueError('Duplicate, invalid or reserved ID: '+repr(value))
  ids.add(value)
  return value
 question_index=[]
 def questions(scope,owner,rows=()):
  out=[];back={}
  for pos,item in enumerate(scope.get('questions',[]),1):
   qid=register(item.get('id',f'{owner}-q{pos}'))
   source=item['source'].strip()
   if not source:raise ValueError('Each question needs its source or practice label')
   label=item.get('label',f'第 {len(question_index)+1} 题')
   question_index.append(f'<a href="#{h(qid)}">{h(label)} · {h(source)}</a>')
   targets=[]
   for num in dict.fromkeys(item.get('rows',[])):
    if type(num) is not int or not 1<=num<=len(rows):raise ValueError('Question refers to a missing bilingual row')
    targets.append(f'<a href="#{h(owner)}-r{num}">查看讲义 · 第 {num} 行</a>')
    back.setdefault(num,[]).append(f'<a href="#{h(qid)}">回到{h(label)}</a>')
   links='　'.join(targets) if targets else f'<a href="#{h(owner)}">回到讲义</a>'
   out.append(f'<div class="review-question" id="{h(qid)}"><h4>{h(label)}</h4><div class="source-match">{h(source)}　{links}</div>')
   out.append('<p>'+h(item['q'])+'</p>')
   if item.get('zh'):out.append('<p lang="zh-CN">'+h(item['zh'])+'</p>')
   if item.get('options'):out.append(table(['原选项','中文'],item['options']))
   out.extend(audio(clip) for clip in item.get('clips',[]))
   out.append(figures(item.get('figures',[]),first_visible=True))
   out.append('<details class="answer"><summary>核对答案</summary><p>'+h(item['a'])+'</p>')
   if item.get('a_zh'):out.append('<p lang="zh-CN">'+h(item['a_zh'])+'</p>')
   if item.get('basis'):out.append('<p class="source">答案依据　'+h(item['basis'])+'</p>')
   out.append('</details></div>')
  return ''.join(out),back
 def teaching_page(page,page_id):
  rows=page.get('lines',[]);focus=page.get('focus',[])
  register(page_id)
  exercises,back=questions(page,page_id,rows)
  result=[f'<section class="teaching-page" id="{h(page_id)}"><h3>'+h(page['heading'])+'</h3>']
  if page.get('bridge'):
   result.append('<aside class="bridge"><small>先想一想 · 辅助讲解</small><p>'+h(page['bridge'])+'</p></aside>')
  seen=set();explanations=[]
  if page.get('teacher'):
   result.append('<div class="teacher"><h4>老师的课堂讲解 <small>课堂转述</small></h4>')
   for para in page['teacher']:
    text=para['text'] if isinstance(para,dict) else para
    result.append('<p>'+marked(text,page)+'</p>')
    if isinstance(para,dict) and para.get('rows'):
     links=[]
     for num in dict.fromkeys(para['rows']):
      if type(num) is not int or not 1<=num<=len(rows):raise ValueError('Teaching note refers to a missing bilingual row')
      original=rows[num-1][0]
      phrase=next((p for p in focus if p.strip() and p.casefold() in original.casefold()),None)
      link_text=phrase or (original if len(original)<=65 else f'课件第 {num} 行')
      links.append(f'<a href="#{h(page_id)}-r{num}">'+h(link_text)+'</a>')
     result.append('<div class="source-match">对照本页课件英文　'+'　'.join(links)+'</div>')
    if isinstance(para,dict):explanations.append(clarification(para.get('clarification'),seen))
   result.append('</div>')
  source=local_link(page['source_path'],page['source_note'],page.get('source_page')) if page.get('source_path') else h(page['source_note'])
  result.append('<p class="source">'+source+' · '+h(page['time'])+'</p>')
  result.append(notices(page))
  result.extend(audio(item) for item in page.get('clips',[]))
  result.append(figures(page.get('figures',[]),first_visible=True))
  if rows:
   result.append('<h4>课件原文与中文对照</h4><table class="bilingual"><thead><tr><th>English</th><th>中文</th></tr></thead><tbody>')
   for num,(english,chinese) in enumerate(rows,1):
    rid=register(f'{page_id}-r{num}')
    links='<div class="source-match">'+'　'.join(back[num])+'</div>' if num in back else ''
    result.append(f'<tr id="{h(rid)}"><td lang="en">{marked(english,page)}</td><td>{marked(chinese,page)}{links}</td></tr>')
   result.append('</tbody></table>')
  result.extend(explanations)
  result.append(clarification(page.get('clarification'),seen))
  result.append(exercises)
  result.append('</section>')
  return ''.join(result)
 frames={};clips={}
 if notes.get('report'):
  report=json.loads(resolve(notes['report']).read_text(encoding='utf-8'));frames={i+1:f for i,f in enumerate(report['candidate_frames'])}
 if notes.get('clip_index'):
  clips={c['id']:c for c in json.loads(resolve(notes['clip_index']).read_text(encoding='utf-8'))}
 assets=Path(__file__).resolve().parent.parent/'assets'
 css=(assets/'review.css').read_text(encoding='utf-8')
 js=(assets/'review.js').read_text(encoding='utf-8')
 for section in notes['sections']:register(section['id'])
 scopes=[s for s in notes['sections']]+[page for s in notes['sections'] for page in s.get('teaching_pages',[])]
 legend=[f'<strong class="{style}">{label}</strong>' for field,style,label in labels if any(s.get(field) for s in scopes)]
 controls='<div class="study-controls"><button type="button" id="toggle-focus" aria-pressed="false">隐藏重点</button><button type="button" id="show-slides" hidden>只看原图</button>'+'　'.join(legend)+'</div>'
 parts=['<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+h(notes['title'])+'</title><style>'+css+'</style></head><body><main id="top">',
        '<div class="eyebrow">'+h(notes.get('course','课程复习'))+' · '+h(notes['date'])+'</div><h1>'+h(notes['title'])+'</h1><p class="sub">'+h(notes.get('subtitle',''))+'</p>',
        '<section class="intro"><h2>这讲的复习主线</h2>'+paragraphs(notes['summary'])+controls+'<nav class="contents">']
 parts+=['<a href="#'+h(s['id'])+'">'+h(s['heading'])+'</a>' for s in notes['sections']]
 parts+=['<a href="#source-guide">原文件位置总表</a><a href="#self-check">复习自测</a>']
 if any(scope.get('questions') for scope in scopes):parts+=['<a href="#question-index">按题复习</a>']
 if notes.get('coverage'):parts+=['<a href="#coverage">课堂时段与漏检复核</a>']
 parts+=['</nav></section>']
 if notes.get('priority'):parts+=['<section class="check"><h2>课程作业与考试提示</h2>'+paragraphs(notes['priority'])+'</section>']
 for s in notes['sections']:
  parts+=['<article class="section" id="'+h(s['id'])+'"><a class="top" href="#top">回到目录 ↑</a><h2>'+h(s['heading'])+'</h2>']
  if s.get('body'):parts+=['<div class="teacher"><h3>课堂讲解与案例</h3>'+paragraphs(s['body'],s)+'</div>']
  parts.append(notices(s))
  for pos,page in enumerate(s.get('teaching_pages',[]),1):
   parts.append(teaching_page(page,page.get('id',f'{s["id"]}-page-{pos}')))
  if s.get('source_note'):parts+=['<p class="source">'+h(s['source_note'])+'</p>']
  for t in s.get('tables',[]):parts+=[table(t['headers'],t['rows'])]
  if s.get('terms'):parts+=['<p class="terms">'+h(' · '.join(s['terms']))+'</p>']
  parts.extend(audio(item) for item in s.get('clips',[]))
  parts+=['<p class="uncertain">'+h(v)+'</p>' for v in s.get('uncertain',[])]
  images=list(s.get('figures',[]))+list(s.get('extra_frames',[]))
  for item in s.get('frames',[]):
   f=frames[item['number']];images.append({'kind':'recording','path':f['path'],'caption':'原录像 '+tc(f['seconds'])+' · '+item['caption']})
  parts.append(figures(images))
  parts.append(questions(s,s['id'])[0])
  if s.get('evidence'):parts+=['<details><summary>核对记录</summary>'+paragraphs(s['evidence'])+'</details>']
  parts+=['</article>']
 if question_index:parts+=['<section id="question-index" class="intro"><h2>按题复习</h2><nav class="contents">'+''.join(question_index)+'</nav></section>']
 if notes.get('coverage'):
  c=notes['coverage'];parts+=['<section class="intro" id="coverage"><h2>课堂时段与低声漏检复核</h2>'+paragraphs(c.get('body',[]))]
  if c.get('rows'):parts+=[table(c['headers'],c['rows'])]
  parts+=[paragraphs(c.get('findings',[]))]
  if a.include_gap_locator and c.get('locator_path'):parts+=['<p>'+local_link(c['locator_path'],c.get('locator_label','查看未选中片段位置'))+'</p>']
  parts+=['</section>']
 parts+=['<section class="intro" id="source-guide"><h2>原文件位置总表</h2><p>页码按原文件顺序，截图编号不作页码。缺失原件和录像独有内容单独标明。</p>']
 for source in notes.get('sources',[]):parts+=['<p>'+local_link(source['path'],source.get('label',Path(source['path']).name))+'</p>'+paragraphs([source.get('scope','')])]
 if notes.get('source_rows'):parts+=[table(['内容','原文件位置／缺失说明','录像位置'],notes['source_rows'])]
 parts+=['</section>']
 parts+=['<section class="intro" id="self-check"><h2>复习自测</h2><p>以下各题为自拟练习。</p>']
 for item in notes.get('self_check',[]):parts+=['<div class="self-check"><h3>'+h(item['q'])+'</h3><details><summary>参考要点</summary><p>'+h(item['a'])+'</p></details></div>']
 parts+=['</section><section class="intro"><h2>核对范围与材料差异</h2>'+paragraphs(notes.get('limitations',[]))]
 for item in notes.get('related_reviews',[]):
  if item.get('path'):parts+=['<p>'+local_link(item['path'],item['label'])+'</p>']
 if notes.get('lecture_url'):
  u=urlsplit(notes['lecture_url'])
  if u.scheme not in ['https','http'] or not u.hostname or u.username is not None or u.query or '?' in u.fragment or '=' in u.fragment:raise ValueError('Use a non-secret ordinary lecture page link without query tokens')
  parts+=['<p><a href="'+h(notes['lecture_url'])+'" rel="noreferrer">打开本讲课程页</a></p>']
 parts+=['</section><p class="footer">图片与短原声随网页保存。原文件链接依赖原文件位置。</p></main>',
         '<dialog id="slide-viewer" aria-label="课堂原图"><div class="viewer-tools">',
         '<button type="button" data-action="prev">← 上一张</button><span aria-live="polite"></span>',
         '<button type="button" data-action="next">下一张 →</button>',
         '<button type="button" data-action="zoom" aria-pressed="false">放大</button>',
         '<button type="button" data-action="close">关闭</button></div>',
         '<div class="viewer-image"></div><p></p></dialog><script>'+js+'</script></body></html>']
 content=''.join(parts)
 for destination in [a.output,a.mirror]:
  if destination:
   destination=destination.resolve()
   if destination==a.notes.resolve():raise ValueError('Choose an output separate from your input notes')
   destination.parent.mkdir(parents=True,exist_ok=True)
   with NamedTemporaryFile('w',encoding='utf-8',dir=destination.parent,delete=False) as stream:
    tmp=Path(stream.name)
    stream.write(content)
   try:tmp.replace(destination)
   finally:tmp.unlink(missing_ok=True)
 print(json.dumps({'file':str(a.output.resolve()),'bytes':a.output.stat().st_size,'sections':len(notes['sections'])},ensure_ascii=False))

def tc(seconds):
 value=round(seconds);return f'{value//3600:02}:{value//60%60:02}:{value%60:02}'

if __name__=='__main__':main()
