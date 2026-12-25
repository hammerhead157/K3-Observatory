const {chromium}=require('playwright');
const {pathToFileURL}=require('url'),path=require('path'),fs=require('fs'),assert=require('assert/strict'),crypto=require('crypto');
const D=JSON.parse(fs.readFileSync(path.join(__dirname,'DATA.json'),'utf8'));
// Select a suitable regression case from authorized local DATA.json only; no observed identity or per-event value is bundled.
const selectedMatch=D.crossmatch?.matches?.find(m=>m.v01_split==='evaluation'&&m.v01_frozen_dm_flag==='low'&&m.ra_residual_exceeds_catalog_axis_error);
assert.ok(selectedMatch,'local fixture must contain a suitable held-out match with residual warning');
const target=D.events.find(e=>e.name===selectedMatch.name);
assert.ok(target&&target.eval&&target.eligible,'selected regression event must be in the frozen evaluation set');
const H=pathToFileURL(path.join(__dirname,'K3-Observatory-0.2.html')).href;
(async()=>{const b=await chromium.launch({headless:true,...(process.env.K3_CHROME_PATH?{executablePath:process.env.K3_CHROME_PATH}:{}),args:['--disable-background-networking']});
let passed=[],errors=[],remote=[];
function ok(cond,label){assert.ok(cond,label);passed.push(label)}
try{const page=await b.newPage({viewport:{width:1440,height:900},acceptDownloads:true,reducedMotion:'reduce'});page.on('pageerror',e=>errors.push(String(e)));page.on('request',r=>{if(/^https?:/.test(r.url()))remote.push(r.url())});
await page.goto(H);await page.waitForSelector('#map');await page.waitForTimeout(200);
const T=async(id)=>await page.locator('#'+id).innerText();
ok((await T('visibleCount')).includes('4,509 mapped / 4,539'),'initial catalog counts');
ok((await T('stats')).includes('5,045'),'original row count');
await page.locator('#filter').selectOption('eval');ok((await T('visibleCount')).includes('740 mapped / 740'),'strict frozen eligible evaluation');
await page.locator('#filter').selectOption('tail');ok((await T('visibleCount')).includes('13 mapped / 13'),'exact frozen tail count');
await page.locator('#filter').selectOption('matched');ok((await T('visibleCount')).includes('5 mapped / 5'),'five exact matches');
await page.locator('#search').fill(target.name); await page.locator('#result-list button').click();
ok((await T('dossier-name'))===target.name,'select catalog identity');
const detail=await T('dossier-body');ok(detail.includes('Held-out evaluation')&&detail.includes('published '+selectedMatch.published_group),'frozen flag and published association separate');
ok(detail.includes('host z')&&detail.includes('uncertainty unavailable')&&detail.includes('unknown')&&detail.includes('Sky separation'),'host uncertainty/depth unavailable');
ok(detail.includes('RA residual exceeds quoted catalog coordinate error'),'discordant coordinate warning');
ok(await page.locator('#dossier a[href^="https://arxiv.org"]').count()>0,'published source link');
ok(await page.locator('#dossier a[href^="https://chime-frb.ca"]').count()>0,'catalog source link');
ok((await page.locator('#dossier dt').filter({hasText:'Upper 68% fluence threshold'}).count())===1,'no duplicate measurement rows');
const cap=async ()=>crypto.createHash('sha256').update(await page.locator('#map').screenshot()).digest('hex');
const withErr=await cap();await page.locator('#uncertainty').uncheck();const withoutErr=await cap();ok(withErr!==withoutErr,'coordinate error overlay toggles pixels');await page.locator('#uncertainty').check();
await page.locator('#zoomIn').click();ok((await T('mapOverlay')).includes('4.5'),'zoom button');
const save=async(name)=>{const pend=page.waitForEvent('download');await page.locator('#save').click();const f=await pend;const p=path.join(__dirname,name);await f.saveAs(p);return JSON.parse(fs.readFileSync(p,'utf8'))};
const stateBefore=await save('test-project-before.json');await page.locator('#map').scrollIntoViewIfNeeded();let box=await page.locator('#map').boundingBox();await page.mouse.move(box.x+box.width*.5,box.y+box.height*.5);await page.mouse.down();await page.mouse.move(box.x+box.width*.6,box.y+box.height*.55,{steps:8});await page.mouse.up();const stateAfter=await save('test-project-after.json');ok(stateBefore.cx!==stateAfter.cx||stateBefore.cy!==stateAfter.cy,'pointer drag pans');
await page.locator('#map').scrollIntoViewIfNeeded();box=await page.locator('#map').boundingBox();await page.mouse.move(box.x+box.width*.5,box.y+box.height*.5);await page.mouse.wheel(0,-120);await page.waitForTimeout(100);const wheel=await save('test-project-wheel.json');ok(wheel.zoom>stateAfter.zoom,'wheel zoom');
await page.locator('#reset').click();await page.locator('#footprint').uncheck();const fpOff=await cap();await page.locator('#footprint').check();ok(fpOff!==await cap(),'footprint toggle changes view');
await page.locator('#colorExposure').check();ok((await T('legendText')).includes('Exposure colors'),'exposure legend');await page.locator('#colorExposure').uncheck();
await page.locator('#search').fill('');await page.locator('#filter').selectOption('all');await page.locator('#exposure').selectOption('unknown');let u=D.events.filter(e=>e.exp_up==null),mapped=u.filter(e=>e.sky).length;ok((await T('visibleCount')).includes(mapped.toLocaleString()+' mapped / '+u.length.toLocaleString()),'unknown exposure not zero');
await page.locator('#exposure').selectOption('high');let high=D.events.filter(e=>e.exp_up!==null&&e.exp_up>=100);ok((await T('visibleCount')).includes(high.filter(e=>e.sky).length.toLocaleString()+' mapped / '+high.length.toLocaleString()),'reported exposure threshold');
await page.locator('#exposure').selectOption('any');const np=D.events.find(e=>!e.sky);await page.locator('#search').fill(np.name);await page.locator('#result-list button').click();ok((await T('dossier-body')).includes('not drawn on sky'),'unmapped source dossier');
// Saved state can be restored after changes.
await page.locator('#loadFile').setInputFiles(path.join(__dirname,'test-project-before.json'));await page.waitForFunction(()=>document.getElementById('status').textContent.includes('restored'));ok((await T('dossier-name'))===target.name,'project save and restore selected identity');
const download=async(id,name)=>{const pend=page.waitForEvent('download');await page.locator('#'+id).click();const f=await pend;const p=path.join(__dirname,name);await f.saveAs(p);return JSON.parse(fs.readFileSync(p,'utf8'))};
const selected=await download('export','test-dossier-export.json');ok(selected.rows.length===1&&selected.rows[0].event.name===target.name&&selected.rows[0].event.flag===target.flag&&selected.rows[0].crossmatch.host_z===selectedMatch.host_z&&selected.citation.sha256===D.result.input_sha256,'cited selected export exact data');
await page.locator('#search').fill('');await page.locator('#filter').selectOption('matched');const all=await download('exportFiltered','test-matches-export.json');ok(all.rows.length===5&&all.rows.every(x=>x.crossmatch&&x.catalog_source),'cited filtered export');
await page.locator('#dataset').selectOption('simulated');ok((await T('viewTitle')).includes('fictional')&&(await T('visibleCount')).includes('3 mapped / 3'),'simulated layer isolated');
const s=await download('exportFiltered','test-fictional-export.json');ok(s.rows.length===3&&s.rows.every(x=>x.crossmatch===null&&x.catalog_source===null)&&s.citation===null&&s.classification.includes('SIMULATED'),'fictional export contains no real links');
ok((await T('controlComparison')).includes('Matched null: 0')&&(await T('controlComparison')).includes('Recovered matched signal: 40'),'synthetic null vs planted comparison');
await page.locator('#dataset').selectOption('observed');await page.locator('#crossbody button').filter({hasText:target.name}).click();ok((await T('dossier-name'))===target.name,'crossmatch button opens map dossier');await page.locator('#reset').click();await page.locator('#map').scrollIntoViewIfNeeded();let clickbox=await page.locator('#map').boundingBox();const e=D.events.find(x=>x.name===target.name);await page.mouse.click(clickbox.x+clickbox.width*e.ra/360,clickbox.y+clickbox.height*(90-e.dec)/180);ok((await T('dossier-name'))===target.name,'map point selection');await page.locator('#result-list button').click();await page.evaluate(()=>window.scrollTo(0,0));await page.screenshot({path:path.join(__dirname,'preview-desktop.png'),fullPage:false});
await page.locator('#search').fill('');await page.locator('#reset').click();await page.screenshot({path:path.join(__dirname,'preview-full.png'),fullPage:true});
const mobile=await b.newPage({viewport:{width:390,height:844},isMobile:true,hasTouch:true,deviceScaleFactor:1});mobile.on('pageerror',e=>errors.push(String(e)));mobile.on('request',r=>{if(/^https?:/.test(r.url()))remote.push(r.url())});await mobile.goto(H);await mobile.waitForSelector('#map');await mobile.waitForTimeout(200);
ok(await mobile.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1),'mobile layout no horizontal overflow');
let mb=await mobile.locator('#map').boundingBox();await mobile.locator('#map').scrollIntoViewIfNeeded();mb=await mobile.locator('#map').boundingBox();const cdp=await mobile.context().newCDPSession(mobile);const midx=mb.x+mb.width/2,midy=mb.y+mb.height/2;
await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x:midx-30,y:midy,id:1},{x:midx+30,y:midy,id:2}]});
await cdp.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[{x:midx-65,y:midy,id:1},{x:midx+65,y:midy,id:2}]});
await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});await mobile.waitForTimeout(100);
ok(!(await mobile.locator('#mapOverlay').innerText()).includes('1.0x'),'two-touch pinch zoom');
await mobile.locator('#search').fill(target.name);await mobile.locator('#result-list button').click();ok((await mobile.locator('#dossier-name').innerText())===target.name,'mobile source selection');
await mobile.screenshot({path:path.join(__dirname,'preview-mobile.png'),fullPage:true});
ok(!errors.length,'zero browser page errors');ok(!remote.length,'zero remote requests');
let receipt={passed:passed.length,checks:passed,errors,remoteRequests:remote.length,scope:'Full real catalog desktop/mobile headless Chromium and touch emulation; not physical touchscreen.'};fs.writeFileSync(path.join(__dirname,'UI-TEST-0.2.json'),JSON.stringify(receipt,null,2));console.log(JSON.stringify(receipt))
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});



