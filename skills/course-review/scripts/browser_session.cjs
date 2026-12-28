// Owned browser session. JSON-lines commands; no credential entry or desktop capture.
'use strict';
const fs=require('node:fs/promises');
const path=require('node:path');
const readline=require('node:readline');
const crypto=require('node:crypto');
const emit=value=>process.stdout.write(JSON.stringify(value)+'\n');
function safeUrl(value){try{const u=new URL(value);return u.origin+u.pathname+(/^#\/[\w/-]*$/.test(u.hash)?u.hash:'')}catch{return '[invalid URL]'}}
function identity(value){try{const u=new URL(value);return u.origin+u.pathname}catch{return value}}
function redact(text){return text.split('\n').map(line=>/\b(textbox|searchbox|combobox)\b/.test(line)?line.replace(/:\s*.*$/,': [value hidden]'):line).join('\n')}
async function main(){
 const config=JSON.parse(await fs.readFile(process.argv[2],'utf8'));
 if(!config.work_dir||!path.isAbsolute(config.work_dir)||!/^https?:\/\//.test(config.entry_url||''))throw new Error('Supply absolute work_dir and user-provided HTTP(S) entry_url');
 const work=path.resolve(config.work_dir), privateDir=path.join(work,'private'), profile=path.join(privateDir,'browser-profile');
 await fs.mkdir(privateDir,{recursive:true});
 const {chromium}=require(config.playwright_module||'playwright');
 if(process.argv.includes('--check')){emit({ok:true,module_available:true,work_dir:work,entry:safeUrl(config.entry_url)});return}
 const lock=path.join(privateDir,'browser-owner.json');
 let handle;
 try{handle=await fs.open(lock,'wx')}catch{throw new Error('Owned browser lock exists: inspect its PID/session and reuse it; do not launch another browser or delete a live lock')}
 const owner={pid:process.pid,nonce:crypto.randomUUID(),created_at:new Date().toISOString(),entry:safeUrl(config.entry_url)};
 await handle.writeFile(JSON.stringify(owner,null,2));await handle.close();
 let context,page;
 let links=[],observed=new Set([config.entry_url]);
 const net=[];
 async function state(){observed.add(page.url());return {url:safeUrl(page.url()),title:await page.title(),ui:redact(await page.locator('body').ariaSnapshot({timeout:12000}))}}
 async function save(name,value){const file=path.join(privateDir,name);await fs.writeFile(file,JSON.stringify(value,null,2));return file}
 async function mediaState(){const out=[];for(const [frameIndex,frame] of page.frames().entries()){
  const values=await frame.locator('video,audio').evaluateAll(items=>items.map((v,index)=>({index,tag:v.tagName,source:v.currentSrc||v.src,duration:Number.isFinite(v.duration)?v.duration:null,time:v.currentTime,paused:v.paused,muted:v.muted,volume:v.volume})));
  out.push(...values.map(v=>({...v,frameIndex,source:safeUrl(v.source)})));
 }return out}
 async function observeMedia(message){
  if(!/^[\w-]+$/.test(message.lesson_id||''))throw new Error('Supply a safe unique lesson_id and verify the current lesson identity first');
  const delivered=[],pending=[];
  const listener=response=>{
   pending.push((async()=>{
    const headers=await response.allHeaders(),type=headers['content-type']||'';
    if(response.status()!==206||!/(video|audio|octet-stream)/i.test(type))return;
    let request=response.request();const chain=[];
    while(request){chain.push(identity(request.url()));request=request.redirectedFrom()}
    delivered.push({url:response.url(),status:response.status(),content_range:headers['content-range'],content_type:type,chain});
   })().catch(()=>{}));
  };
  page.on('response',listener);
  try{
   if(message.reload!==false)await page.reload({waitUntil:'domcontentloaded',timeout:45000});
   // This waits only for this page's media delivery, not for foreground desktop pixels.
   const until=Date.now()+25000;
   while(!delivered.length&&Date.now()<until)await new Promise(r=>setTimeout(r,250));
   await new Promise(r=>setTimeout(r,1000));await Promise.allSettled(pending);
   const sources=[];
   for(const [frameIndex,frame] of page.frames().entries()){
    sources.push(...(await frame.locator('video,audio').evaluateAll(items=>items.map(v=>({source_url:v.currentSrc||v.src,duration:Number.isFinite(v.duration)?v.duration:null,tag:v.tagName})))).map(v=>({...v,frameIndex})));
   }
   const media=sources.filter(v=>v.source_url).map((v,index)=>{
    const match=delivered.find(d=>d.chain.includes(identity(v.source_url))||identity(d.url)===identity(v.source_url));
    const {chain,...info}=match||{};return {index,...v,...info};
   });
   const file=await save(`media-${message.lesson_id}.json`,{activity:message.lesson_id,name:message.name||'',page:safeUrl(page.url()),captured_at:new Date().toISOString(),media});
   return {manifest:file,media:media.map(({index,frameIndex,tag,duration,status,content_range,content_type})=>({index,frameIndex,tag,duration,status,content_range,content_type})),notice:media.some(x=>x.status===206)?'Observe a sample before selecting a source':'No usable range delivery observed; inspect player state and permitted alternate access, do not guess a media URL'};
  }finally{page.off('response',listener)}
 }
 async function command(m){
  if(m.action==='state')return state();
  if(m.action==='tabs')return Promise.all(context.pages().map(async(t,index)=>({index,title:await t.title(),url:safeUrl(t.url())})));
  if(m.action==='selectTab'){const next=context.pages()[m.index];if(!next)throw new Error('Unknown tab');page=next;return state()}
  if(m.action==='frames')return Promise.all(page.frames().map(async(f,index)=>({index,url:safeUrl(f.url()),ui:redact(await f.locator('body').ariaSnapshot({timeout:10000}).catch(()=>'(frame unavailable)'))})));
  if(m.action==='network')return net.slice(-40);
  if(m.action==='scroll'){const delta=Number(m.pixels||800);if(!Number.isFinite(delta)||Math.abs(delta)>3000)throw new Error('Use a bounded scroll');await page.mouse.wheel(0,delta);await new Promise(r=>setTimeout(r,400));return state()}
  if(m.action==='media')return mediaState();
  if(m.action==='observeMedia')return observeMedia(m);
  const target=Number.isInteger(m.frameIndex)?page.frames()[m.frameIndex]:page;
  if(!target)throw new Error('Inspect frames again');
  if(m.action==='click'){
   const locator=m.role?target.getByRole(m.role,{name:m.name,exact:true}):target.getByText(m.text,{exact:true});
   if(await locator.count()!==1)throw new Error('Target not unique; inspect state again');
   await locator.click({timeout:12000});observed.add(page.url());return state();
  }
  if(m.action==='links'){
   links=await target.getByRole('link').evaluateAll(items=>items.map(x=>({text:x.innerText,href:x.href})));
   for(const l of links)if(/^https?:/.test(l.href))observed.add(l.href);
   return links.map((l,index)=>({index,text:l.text,href:safeUrl(l.href)}));
  }
  if(m.action==='openObservedLink'||m.action==='navigateObserved'){
   const destination=m.action==='openObservedLink'?links[m.index]?.href:m.url;
   if(!destination||!observed.has(destination)||!/^https?:/.test(destination))throw new Error('URL must come from this session observed page/link or the user-provided entry');
   await page.goto(destination,{waitUntil:'domcontentloaded',timeout:45000});return state();
  }
  if(m.action==='saveCatalog'){
   // Save a snapshot for the AI to choose the authorized course/range; no course-specific regex.
   const data={page:safeUrl(page.url()),captured_at:new Date().toISOString(),text:await target.locator('body').innerText()};
   return {file:await save('catalog-observed.json',data),notice:'Inspect the saved catalog and make an explicit lesson queue'};
  }
  if(m.action==='pauseMedia')return target.locator('video,audio').evaluateAll(items=>items.map(v=>{v.pause();return {time:v.currentTime,paused:v.paused}}));
  if(m.action==='screenshot'){const file=path.join(work,`browser-${Date.now()}.png`);await page.screenshot({path:file});return {file,url:safeUrl(page.url())}}
  if(m.action==='close'){await context.close();return {closed:true}}
  throw new Error('Unsupported action; use observed UI locators, not credentials or arbitrary evaluation');
 }
 try{
  const options={channel:config.browser_channel||'msedge',chromiumSandbox:true,headless:config.headless===true,viewport:{width:1360,height:900},acceptDownloads:true};
  if(config.proxy)options.proxy={server:config.proxy};
  context=await chromium.launchPersistentContext(profile,options);
  context.on('response',r=>{net.push({status:r.status(),url:safeUrl(r.url())});if(net.length>200)net.shift()});
  context.on('requestfailed',r=>{net.push({error:r.failure()?.errorText,url:safeUrl(r.url())});if(net.length>200)net.shift()});
  page=context.pages()[0]||await context.newPage();
  if(!/^https?:/.test(page.url()))await page.goto(config.entry_url,{waitUntil:'domcontentloaded',timeout:45000}).catch(e=>emit({event:'navigation_pending',error_class:e.name}));
  emit({event:'ready',owner,profile,...await state()});
  for await(const line of readline.createInterface({input:process.stdin,crlfDelay:Infinity})){
   if(!line.trim())continue;
   try{emit({result:await command(JSON.parse(line))})}catch(e){emit({error_class:e.name,error:e.message.replace(/https?:\/\/[^\s)]+/g,'[URL hidden]')})}
   if(!context.pages().length)break;
  }
 }finally{
  // Never close another task's browser; this worker owns only this profile.
  if(context&&context.pages().length)await context.close();
  const value=JSON.parse(await fs.readFile(lock,'utf8').catch(()=>'{"nonce":null}'));
  if(value.nonce===owner.nonce)await fs.unlink(lock);
 }
}
main().catch(e=>{emit({fatal:e.name,message:e.message.replace(/https?:\/\/[^\s)]+/g,'[URL hidden]')});process.exitCode=1});
