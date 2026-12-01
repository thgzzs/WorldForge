import fs from 'node:fs/promises';
import path from 'node:path';
import { parseArgs } from 'node:util';
import { chromium } from 'playwright';
import { startServer } from './browser.mjs';

const { positionals:[command], values:a } = parseArgs({
  allowPositionals:true, options:{ job:{type:'string'}, source:{type:'string'}, image:{type:'string'},
    cameras:{type:'string'}, view:{type:'string'}, views:{type:'string'}, atlas:{type:'string'}, style:{type:'string'} },
});
const asData = (bytes) => `data:application/octet-stream;base64,${bytes.toString('base64')}`;
const unpack = (data) => Buffer.from(data.split(',')[1],'base64');

async function run() {
  if (!['init','next','apply','export','status'].includes(command) || !a.job) {
    throw new Error('Usage: scripts/texture.sh <init|next|apply|export|status> --job DIR [--source mesh.glb] [--image FILE --view N]');
  }
  const dir = path.resolve(a.job);
  const file = (basename) => path.join(dir,basename);
  const read = (name) => fs.readFile(file(name));
  const write = async (name, payload) => {
    await fs.writeFile(file(`.${name}.tmp`),payload);
    await fs.rename(file(`.${name}.tmp`),file(name));
  };
  const readState = async () => {
    const state = JSON.parse(await read('state.json'));
    if (state.version !== 1) throw new Error('Unsupported texture job format');
    return state;
  };
  if (command === 'status') return console.log(JSON.stringify(await readState(),null,2));
  if (command === 'init') await fs.mkdir(dir,{recursive:true});
  await fs.mkdir(file('.lock')).catch((err)=>{
    if (err.code === 'EEXIST') throw new Error('Texture job locked. Check for a running process before removing .lock.');
    throw err;
  });
  let server,browser;
  try {
    let state;
    if (command === 'init') {
      try {
        await fs.access(file('state.json'));
        throw new Error('Job already exists. Use next.');
      } catch (err) {
        if (err.code !== 'ENOENT') throw err;
      }
      const views = Number(a.views ?? 2);
      const atlas = Number(a.atlas ?? 512);
      if (!a.source || !Number.isInteger(views) || views < 1 || views > 32 || ![256,512,1024,2048].includes(atlas)) {
        throw new Error('Init requires --source, 1–32 views, and a 256/512/1024/2048 atlas');
      }
      state = {version:1,views,atlas,resolution:512,steps:[],pending:null,
        style:a.style ?? 'sage limewash, aged oak, antique brass, and natural woven linen in subdued diffuse daylight'};
      await write('source.glb',await fs.readFile(a.source));
    } else {
      state = await readState();
    }
    const checkpoint = () => write('state.json',JSON.stringify(state,null,2)+'\n');
    const packet = (index) => console.log(`View ${index} awaits a square ChatGPT edit. Use view-${index}-{reference.png,mask.png,prompt.txt} in ${dir}.`);
    if (command==='next' && state.pending!==null) return packet(state.pending);
    if (command==='next' && state.steps.length===state.plan.length) return console.log('All planned views processed.');
    if (command==='apply' && (state.pending===null || !a.image || !/^\d+$/.test(a.view ?? '') || +a.view!==state.pending)) {
      throw new Error(`Apply requires --view ${state.pending} and --image FILE`);
    }
    if (command==='export' && !state.steps.some(step=>step.comp)) throw new Error('Apply a view before export.');
    let url;
    ({server,url} = await startServer());
    const executablePath = process.env.TROMPE_CHROME || undefined;
    const software = process.env.TROMPE_SOFTWARE !== '0';
    browser = await chromium.launch({executablePath,headless:true,
      args: software ? ['--use-angle=swiftshader','--enable-unsafe-swiftshader'] : ['--enable-gpu','--ignore-gpu-blocklist']});
    const context = await browser.newContext({ serviceWorkers:'block' });
    await context.route('**/*',async route=>{
      const target=new URL(route.request().url());
      if (target.origin!==new URL(url).origin || target.pathname.startsWith('/api/fal')) return route.abort();
      if (target.pathname==='/__worldforge_source.glb') return route.fulfill({path:file('source.glb'),contentType:'model/gltf-binary'});
      return route.continue();
    });
    const page = await context.newPage();
    await page.goto(`${url}?headless`);
    await page.waitForFunction(()=>!!window.trompe,null,{timeout:60_000});
    console.log(await page.evaluate(()=>{
      const gl=document.createElement('canvas').getContext('webgl2');
      if (!gl) throw new Error('WebGL2 unavailable');
      const d=gl.getExtension('WEBGL_debug_renderer_info');
      return gl.getParameter(d ? d.UNMASKED_RENDERER_WEBGL : gl.RENDERER);
    }));
    await page.evaluate(async()=>{ window.worldforge = (await import('/src/worldforge.ts')).worldforge; });
    const call = (method,...args)=>page.evaluate(({method,args})=>window.worldforge[method](...args),{method,args});
    const manualPlan = command === 'init' && a.cameras
      ? JSON.parse(await fs.readFile(a.cameras,'utf8')) : null;
    if (manualPlan && (!Array.isArray(manualPlan) || !manualPlan.length || manualPlan.length > 32 ||
      !manualPlan.every(c => Array.isArray(c.position) && c.position.length === 3 &&
        [...c.position,c.yaw,c.pitch,c.fov].every(Number.isFinite) && c.fov >= 20 && c.fov <= 120))) {
      throw new Error('Cameras must contain one to 32 finite positions, yaw, pitch and FOV values');
    }
    const automatic = await call('load',state.atlas,state.resolution,command==='init' && !manualPlan ? state.views : 0);
    const plan = manualPlan ? manualPlan.map((c,id)=>({...c,id})) : automatic;
    if (command==='init') {
      if (!plan.length) throw new Error('No walkable view found');
      state.plan=plan;
      state.views=plan.length;
      await checkpoint();
    }
    for (const step of state.steps) {
      if (step.comp) await call('replay',state.plan[step.index],asData(await read(step.comp)));
    }
    if (command==='export') {
      await write('textured.glb',unpack(await call('export')));
      state.exportedSteps = state.steps.length;
      await checkpoint();
      return console.log(file('textured.glb'));
    }
    const first = !state.steps.some(step=>step.comp);
    if (command==='apply') {
      const index=state.pending;
      const bytes=await fs.readFile(a.image);
      const result=await call('apply',state.plan[index],state.style,first,asData(bytes));
      const comp=`view-${index}-projection.png`;
      const input=`view-${index}-generated${['.png','.jpg','.jpeg','.webp'].includes(path.extname(a.image).toLowerCase()) ? path.extname(a.image).toLowerCase() : '.image'}`;
      await write(comp,unpack(result.comp));
      await write(input,bytes);
      state.steps.push({index,comp,input,coverage:result.coverage,resolution:result.size});
      state.pending=null;
      await checkpoint();
      return console.log(`Applied view ${index}. Atlas coverage ${(result.coverage*100).toFixed(2)}%.`);
    }
    for (let index=state.steps.length;index<state.plan.length;index++) {
      const req=await call('request',state.plan[index],state.style,first);
      if (req.skip) {
        state.steps.push({index,skipped:true});
        continue;
      }
      await write(`view-${index}-reference.png`,unpack(req.reference));
      await write(`view-${index}-mask.png`,unpack(req.mask));
      await write(`view-${index}-prompt.txt`,req.prompt+'\n');
      state.pending=index;
      await checkpoint();
      return packet(index);
    }
    await checkpoint();
    console.log('All planned views processed.');
  } finally {
    try { await browser?.close(); }
    finally {
      try { await server?.close(); }
      finally { await fs.rmdir(file('.lock')); }
    }
  }
}
run().catch(err=>{console.error(err.message);process.exitCode=1;});
