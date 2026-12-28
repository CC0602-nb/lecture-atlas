// CLI: config.json absolute-review.html section-id validation-directory [mirror.html]
const config=JSON.parse(require('node:fs').readFileSync(process.argv[2],'utf8').replace(/^\uFEFF/,''));
const {chromium}=require(config.playwright_module||'playwright');
const fs=require('node:fs/promises');
const path=require('node:path');
const {pathToFileURL,fileURLToPath}=require('node:url');
const {createHash}=require('node:crypto');
const [input,section,output,mirrorInput]=process.argv.slice(3);if(!input||!section||!output)throw new Error('Provide file, section and validation directory');const name=path.resolve(input),id='review',files=[[name,section,id]];const destination=path.resolve(output);
(async()=>{
 await fs.mkdir(destination,{recursive:true});
 const browser=await chromium.launch({channel:config.browser_channel||'msedge',headless:true,chromiumSandbox:true});
 const results=[];
 try{
  for(const [name,section,id] of files){
   const primary=name;
   const mirror=mirrorInput?path.resolve(mirrorInput):primary;
   const contents=await fs.readFile(primary);
   const mirrored=await fs.readFile(mirror);
   const page=await browser.newPage({offline:true,viewport:{width:1280,height:1000}});
   const errors=[];page.on('pageerror',e=>errors.push(e.message));
   await page.goto(pathToFileURL(primary).href,{waitUntil:'load'});
   await page.screenshot({path:path.join(destination,`top.png`)});
   await page.evaluate(id=>{const el=document.getElementById(id); if(!el)throw new Error('Unknown section ID'); el.scrollIntoView()},section);
   await page.screenshot({path:path.join(destination,`evidence.png`)});
   const controls=await page.evaluate(async()=>{
    const q=selector=>document.querySelector(selector);
    const all=selector=>Array.from(document.querySelectorAll(selector));
    const before=all('table.bilingual').map(x=>x.innerText).join('\n');
    const ids=all('[id]').map(e=>e.id);
    const result={duplicateIds:ids.length!==new Set(ids).size,questionsClosed:true,phrasesIntact:true,viewerWorks:true,untranslatedAudio:0};
    result.untranslatedAudio=all('.audio').filter(x=>x.innerText.includes('译文待核')||!x.querySelector('[lang="zh-CN"]')).length;
    for(const d of all('.review-question details.answer, .self-check details')){
     if(d.open || !d.querySelector('summary')){result.questionsClosed=false;continue}
     d.querySelector('summary').click();if(!d.open)result.questionsClosed=false;
     d.querySelector('summary').click();if(d.open)result.questionsClosed=false;
    }
    if(q('#toggle-focus')){
     const toggle=q('#toggle-focus');toggle.click();
     result.phrasesIntact=document.body.classList.contains('hide-focus') && before===all('table.bilingual').map(x=>x.innerText).join('\n');
     toggle.click();if(document.body.classList.contains('hide-focus'))result.phrasesIntact=false;
    }
    const show=q('#show-slides');
    if(show&&all('figure.evidence img').length){
     show.click();const dlg=q('#slide-viewer');
     if(!dlg||!dlg.open)result.viewerWorks=false;
     else{
      const img=()=>dlg.querySelector('img');
      await img().decode();
      const start=img().src;
      if(all('figure.evidence img').length>1){
       dlg.querySelector('[data-action=next]').click();await img().decode();
       dlg.querySelector('[data-action=prev]').click();await img().decode();
       if(img().src!==start)result.viewerWorks=false;
      }
      dlg.querySelector('[data-action=zoom]').click();
      dlg.querySelector('[data-action=close]').click();if(dlg.open)result.viewerWorks=false;
     }
    }
    return result;
   });
   const desktopOverflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth);
   const audio=await page.locator('audio').evaluateAll(items=>Promise.all(items.map(el=>new Promise(resolve=>{
    const timer=setTimeout(()=>resolve({ok:false,reason:'timeout'}),12000);
    el.addEventListener('loadedmetadata',()=>{clearTimeout(timer);resolve({ok:Math.abs(el.duration-Number(el.dataset.expected))<0.15,duration:el.duration,expected:Number(el.dataset.expected)})},{once:true});
    el.addEventListener('error',()=>{clearTimeout(timer);resolve({ok:false,reason:'audio-error'})},{once:true});
    el.preload='metadata';el.load();
   }))));
   const playback=await page.locator('audio').evaluateAll(items=>Promise.all(items.map(async el=>{try{el.muted=true;el.currentTime=0;await el.play();await new Promise(r=>setTimeout(r,250));const ok=el.currentTime>0;el.pause();return ok}catch{return false}})));
   if(playback.some(x=>!x))throw new Error('Audio playback failed');
   await page.evaluate(()=>{for(const d of document.querySelectorAll('details'))d.open=true;for(const i of document.images)if(i.getAttribute('src'))i.loading='eager'});
   const images=await page.locator('img[src]:not(dialog img)').evaluateAll(items=>Promise.all(items.map(async el=>{
    try{await Promise.race([el.decode(),new Promise((_,reject)=>setTimeout(()=>reject(new Error('timeout')),10000))]);return {ok:el.naturalWidth>0,width:el.naturalWidth}}
    catch{return {ok:false}}
   })));
   const missingAnchors=await page.locator('a[href^="#"]').evaluateAll(items=>items.map(x=>x.hash).filter(x=>!document.getElementById(decodeURIComponent(x.slice(1)))));
   const localLinks=await page.locator('a[href^="file:"]').evaluateAll(items=>[...new Set(items.map(x=>x.href))]);
   const relativeLinks=await page.locator('a[href]').evaluateAll(items=>items.filter(a=>! /^(#|https?:|file:|javascript:)/.test(a.getAttribute('href'))).map(a=>a.href));
   localLinks.push(...relativeLinks);
   const linkChecks=[];
   for(const href of localLinks){try{const u=new URL(href);u.hash='';await fs.access(fileURLToPath(u));linkChecks.push({ok:true,href})}catch{linkChecks.push({ok:false,href})}}
   await page.setViewportSize({width:390,height:844});
   const mobileOverflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth);
   await page.locator('#source-guide').scrollIntoViewIfNeeded();
   await page.screenshot({path:path.join(destination,`mobile.png`)});
   const sections=await page.locator('article.section').count();
   const tables=await page.locator('table').count();
   const result={file:primary,bytes:contents.length,sha256:createHash('sha256').update(contents).digest('hex'),mirrorIdentical:contents.equals(mirrored),sections,tables,imageCount:images.length,allImagesLoaded:images.every(x=>x.ok),audio,controls,localLinks:linkChecks,missingAnchors,desktopOverflow,mobileOverflow,errors};
   result.passed=!controls.duplicateIds&&controls.questionsClosed&&controls.phrasesIntact&&controls.viewerWorks&&result.mirrorIdentical&&result.allImagesLoaded&&audio.every(x=>x.ok)&&linkChecks.every(x=>x.ok)&&!missingAnchors.length&&!desktopOverflow&&!mobileOverflow&&!errors.length;
   results.push(result);
   await page.close();
  }
 }finally{await browser.close()}
 await fs.writeFile(path.join(destination,`validation.json`),JSON.stringify(results,null,2));
 process.stdout.write(JSON.stringify(results.map(({file,bytes,sections,tables,imageCount,allImagesLoaded,audio,passed,desktopOverflow,mobileOverflow})=>({file,bytes,sections,tables,imageCount,allImagesLoaded,audioCount:audio.length,allAudioValid:audio.every(x=>x.ok),desktopOverflow,mobileOverflow,passed})))+'\n');
 if(results.some(x=>!x.passed))process.exitCode=1;
})().catch(e=>{process.stderr.write(e.name+': '+e.message+'\n');process.exitCode=1});
