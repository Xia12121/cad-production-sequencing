const pw=require('playwright-core'),fs=require('fs'),path=require('path'),assert=require('node:assert/strict');
const base=path.resolve(__dirname,'..');
process.chdir(base);
const scratch=fs.mkdtempSync(path.join(require('os').tmpdir(),'sequence-test-'));
async function main(){
  const browser=await pw.chromium.launch({channel:'chrome',headless:true});
  try {
    const page=await browser.newPage({viewport:{width:1420,height:900},acceptDownloads:true});
    page.setDefaultTimeout(5000);
    const errors=[];
    page.on('pageerror',e=>{console.log(e);errors.push(String(e))});
    page.on('request',r=>{if(r.url().startsWith('http'))errors.push('Unexpected network request')});
    page.on('console',m=>{if(m.type()==='error')console.log(m.text().slice(0,150))});
    await page.goto(require('url').pathToFileURL(base+'/planner.html').href);
    assert.equal(await page.title(),'Production sequence');
    const click=id=>page.click('#'+id);
    const info=()=>page.locator('#partInfo').innerText();
    const phase=name=>page.waitForSelector('#grid[data-phase="'+name+'"]',{state:'attached'});
    const currentPhase=()=>page.locator('#grid').getAttribute('data-phase');
    const verifyMaterial=async colored=>{
      await page.waitForFunction(()=>document.querySelector('#model').width>0);
      const state=await page.evaluate(()=>{
        // Read actual raster values. A grayscale filter on colored models fails this test.
        const ranges=[...document.querySelectorAll('#grid canvas,#model')].map(c=>{
          const px=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
          let range=-1;
          for(let i=0;i<px.length;i+=4) {
            if(px[i+3])range=Math.max(range,Math.abs(px[i]-px[i+1]),Math.abs(px[i+1]-px[i+2]));
          }
          return range;
        });
        return {ranges, count:document.querySelectorAll('#grid .tile').length,
          dots:document.querySelectorAll('#partInfo .dot,#legend .dot,#rows .dot').length,
          titles:[...document.querySelectorAll('#grid .tile')].map(t=>t.title).join(' '),
          compares:document.querySelectorAll('#legend button').length};
      });
      assert.equal(state.ranges.length,state.count+1);
      // The shared studio light adds a small blue highlight to neutral silver.
      assert.ok(state.ranges.every(gap=>colored?gap>20:gap>=0&&gap<=6),JSON.stringify(state.ranges));
      if(!colored){
        assert.equal(state.dots,0);
        assert.equal(state.compares,0);
        assert.doesNotMatch(state.titles+' '+await info(),/Cup lid|Phone stand|Bottle|Desk tray|Drawer pull|Group \d/);
      }
    };
    const downloadText=async(format,mode)=>{
      await click('exportButton');
      const pending=page.waitForEvent('download');
      await click('export'+format);
      const file=await pending;
      assert.equal(file.suggestedFilename(),mode+(format==='Json'?'-plan.json':'-sequence.csv'));
      return fs.readFileSync(await file.path(),'utf8');
    };
    await page.waitForSelector('#grid .tile:nth-child(35)');
    await phase('original');
    await click('compareOrders');
    const methods=page.locator('#profiles .profile:not(.head)');
    assert.equal(await methods.count(),4);
    assert.deepEqual(await methods.locator('strong').allTextContents(),['56.96 min','26.95 min','23.92 min','21.81 min']);
    assert.deepEqual(await methods.locator('.switchCount').allInnerTexts(),['25','4','5','4']);
    for(const row of await methods.all())assert.equal(await row.locator('button').count(),34);
    assert.match(await page.locator('#orderInsight').innerText(),/5\.14/);
    await methods.nth(2).locator('button').first().click();
    await page.keyboard.press('ArrowRight');
    assert.match(await page.locator('#edgeDetail').innerText(),/02 → 03/);
    await page.keyboard.press('Escape');
    await phase('original');
    // A mismatched reference label must leave the inferred groups and their
    // colors untouched. Only the mixed group's display name should change.
    const groups=await page.evaluate(()=>{
      const parts=JSON.parse(document.getElementById('demo').textContent).parts;
      const before=annotate(parts);
      const altered=parts.map((p,i)=>i===0?{...p,label:'Bottle'}:p);
      const after=annotate(altered);
      const group=after.get(altered[0]);
      return {
        stable:parts.every((p,i)=>before.get(p).color===after.get(altered[i]).color),
        reference:parts.every(p=>before.get(p).label===p.label),
        mixed:group.label,
        count:altered.filter(p=>after.get(p).label===group.label).length
      };
    });
    assert.ok(groups.stable&&groups.reference);
    assert.match(groups.mixed,/^Group \d+$/);
    assert.equal(groups.count,7);
    await verifyMaterial(false);
    assert.match(await info(),/P-001/);
    await click('listButton');
    assert.doesNotMatch(await page.locator('#table').innerText(),/Cup lid|Phone stand|Bottle|Desk tray|Drawer pull/);
    await verifyMaterial(false);
    await click('gridButton');
    const original=JSON.parse(await downloadText('Json','original'));
    assert.deepEqual(original.parts.map(p=>p.originalPosition),Array.from({length:35},(_,i)=>i+1));
    await click('optimized');
    await phase('moving');
    await verifyMaterial(false);
    await phase('revealing');
    const timing=await page.evaluate(()=>[...document.querySelectorAll('#grid canvas+canvas')].map(c=>{
      const timing=c.getAnimations()[0]?.effect.getTiming();
      return [timing?.delay,timing?.duration];
    }));
    assert.equal(timing.length,35);
    assert.equal(new Set(timing.map(t=>t[0])).size,5);
    assert.equal(await page.locator('#legend button').count(),0);
    await phase('optimized');
    await verifyMaterial(true);
    assert.match(await info(),/P-007/);
    assert.match(await page.locator('#metrics').innerText(),/Family changes\s+25\s+4/);
    const lids=page.locator('#legend button',{hasText:'Cup lid'});
    await lids.click();
    assert.equal(await page.locator('#familyStrip button').count(),7);
    assert.equal(await page.locator('#pairRating').innerText(),'96.0%');
    assert.equal(await page.locator('#referenceName').innerText(),'Flip top');
    assert.equal(await page.locator('#comparisonName').innerText(),'Carry loop');
    await page.locator('#familyStrip button',{hasText:'Angled straw'}).click();
    assert.equal(await page.locator('#pairRating').innerText(),'95.4%');
    await click('swapPair');
    assert.equal(await page.locator('#referenceName').innerText(),'Angled straw');
    await click('locate');
    assert.match(await info(),/Flip top/);
    await click('exportButton');
    const archive=page.waitForEvent('download',{timeout:12000});
    await click('exportZip');
    const zip=await archive;
    assert.equal(zip.suggestedFilename(),'optimized-models.zip');
    assert.ok(fs.readFileSync(await zip.path()).includes('001_P-005.step'));
    await click('original');
    await verifyMaterial(false);
    // Interrupt both the travel and the paint pass. Neither may repopulate the old legend.
    await click('optimized');await phase('moving');
    await page.keyboard.press('ArrowRight');
    assert.match(await page.locator('#position').innerText(),/12 \/ 35/);
    await click('original');await phase('original');await verifyMaterial(false);
    await click('optimized');await phase('revealing');
    await click('original');await phase('original');await verifyMaterial(false);
    assert.match(await info(),/P-001/);
    await page.screenshot({path:path.join(scratch,'original.png')});
    await page.emulateMedia({reducedMotion:'reduce'});
    await click('optimized');
    assert.equal(await currentPhase(),'optimized');
    await verifyMaterial(true);
    await page.locator('#grid .tile:nth-child(31)').click();
    await click('pair');await page.locator('#costDialog button.close').click();
    await click('expand');await page.waitForTimeout(190);
    await page.mouse.move(700,400); await page.mouse.down();await page.mouse.move(775,480,{steps:7});await page.mouse.up();
    await page.keyboard.press('Escape');
    await click('prev');await click('next');await click('listButton');
    assert.equal(await page.locator('#rows tr').count(),35);
    await click('gridButton');await click('play');await page.waitForTimeout(920);await click('play');
    assert.match(await page.locator('#position').innerText(),/32/);
    await click('settings');
    await page.locator('[name="rate"]').fill('60');
    await page.locator('#costForm button[type=submit]').click();
    assert.match(await page.locator('#metrics').innerText(),/21\.81/);
    await click('compareOrders');
    assert.equal(await methods.last().locator('.orderCost').innerText(),'$21.81');
    await page.keyboard.press('Escape');
    const csv=(await downloadText('Csv','optimized')).trim().split('\n');
    const result=JSON.parse(await downloadText('Json','optimized'));
    assert.equal(csv.length,36);
    assert.equal(result.parts[0].source,'P-005.step');
    assert.equal(result.selected.displayGroupChanges,4);
    assert.deepEqual(csv.slice(1).map(row=>row.split(',')[1]),result.parts.map(p=>p.id));
    await click('batch');await click('processBatch');
    assert.equal(await page.locator('#compareOrders').isVisible(),false);
    assert.match(await info(),/Material/);
    await verifyMaterial(false);
    await click('settings');await page.locator('#costForm button[type=submit]').click();
    assert.equal(await currentPhase(),'original');
    await click('optimized');await verifyMaterial(true);
    await click('importButton');
    await page.locator('#files').setInputFiles('samples/batch.json');
    await page.waitForSelector('#importDialog',{state:'hidden'});
    await phase('original');await verifyMaterial(false);
    assert.equal(await page.locator('#envelope').isVisible(),true);
    await click('importButton');
    await page.locator('#files').setInputFiles(['samples/step/P-001.step','samples/step/P-005.step','samples/step/P-004.step']);
    await page.waitForSelector('#importDialog',{state:'hidden',timeout:12000}).catch(async e=>{console.log(await page.locator('#progress').innerText());throw e});
    assert.equal(await page.locator('#grid .tile').count(),3);
    await phase('original');await verifyMaterial(false);
    console.log('3 STEP files',await info());
    await click('importButton');
    await page.locator('#folder').setInputFiles('samples/step');
    await page.waitForSelector('#importDialog',{state:'hidden',timeout:65000}).catch(async e=>{console.log(await page.locator('#progress').innerText());throw e});
    await phase('original');await verifyMaterial(false);
    await click('optimized');await verifyMaterial(true);
    console.log('35 STEP files',await page.locator('#metrics').innerText());
    assert.equal(await page.locator('#grid .tile').count(),35);
    assert.match(await page.locator('#metrics').innerText(),/21\.8/);
    assert.match(await page.locator('#metrics').innerText(),/Group changes\s+25\s+4/);
    await page.screenshot({path:path.join(scratch,'reimport.png')});
    const dir=fs.mkdtempSync(path.join(scratch,'mock-'));
    for(const [i,p] of ['001','005','004'].entries()){
      const id='case_'+i,root=dir+'/tasks/'+id;
      for(const t of ['01','02']) {
        fs.mkdirSync(root+'/attempt_'+t,{recursive:true});
        fs.copyFileSync('samples/step/P-'+(t==='01'?'032':p)+'.step',root+'/attempt_'+t+'/model.step');
      }
      fs.writeFileSync(root+'/check.json',JSON.stringify({strict_success:i!==2}));
      fs.writeFileSync(root+'/result.json',JSON.stringify({task_id:id,final:{step_file:'/old/tasks/'+id+'/attempt_02/model.step'}}));
    }
    await click('importButton');await page.locator('#folder').setInputFiles(dir+'/tasks');
    await page.waitForSelector('#importDialog',{state:'hidden',timeout:12000});
    assert.equal(await page.locator('#grid .tile').count(),2);
    assert.match(await page.locator('#notice').textContent(),/Skipped case_2/);
    assert.match(await info(),/case_0/);
    assert.match(await info(),/132 × 22 × 40/);
    await click('importButton');await page.locator('#files').setInputFiles({name:'bad.csv',mimeType:'text/csv',buffer:Buffer.from('hello')});
    await page.waitForSelector('#progress.error');await page.keyboard.press('Escape');
    assert.equal(await page.locator('#grid .tile').count(),2);
    await click('batch');await click('resetBatch');
    await phase('original');await verifyMaterial(false);
    assert.deepEqual(errors,[]);
    console.log('Browser E2E passed.');
  } finally {await browser.close();fs.rmSync(scratch,{recursive:true,force:true})}
}
main().catch(e=>{console.error(e);process.exit(1)})
