import type { makeApi } from './api';
import { colorCorrect, featherComposite, keepOnly, maskImage, untouched } from './core/composite';
import { bitmapToRGBA, toDataUrl } from './core/image';
import { DEFAULT_PIPELINE, prepareView } from './core/pipeline';
import { prompts } from './providers/models';
import type { ViewSpec } from './core/views';

declare global { interface Window { trompe: ReturnType<typeof makeApi> } }

const trompe = () => window.trompe;
const engine = () => trompe().session.engine!;
const png = (pixels: Uint8ClampedArray) => toDataUrl(pixels, engine().size, engine().size);
const prepare = (spec: ViewSpec, style: string, first: boolean) =>
  prepareView(engine(), spec, { ...DEFAULT_PIPELINE, style }, first);

async function decode(url: string, projection = false) {
  const size = engine().size;
  const image = await createImageBitmap(await (await fetch(url)).blob());
  try {
    if (image.width !== image.height || (projection && image.width !== size)) {
      throw new Error('The image must be square and use the original framing');
    }
    return { pixels: bitmapToRGBA(image, size, size), size: image.width };
  } finally {
    image.close();
  }
}

export const worldforge = {
  async load(atlas: number, view: number, count: number) {
    await trompe().load('/__worldforge_source.glb', { name:'WorldForge Study', lighting:'overcast', atlasSize:atlas, viewSize:view });
    if (!count) return [];
    return trompe().session.makePlan({ maxViews:count, maxParallel:1, roofs:0, aerial:0, holes:0 }).views;
  },
  request(spec: ViewSpec, style: string, first: boolean) {
    const p = prepare(spec,style,first);
    return {
      skip:p.skip,
      reference:png(p.state), mask:png(maskImage(p.edit)),
      prompt:[
        'Edit image 1 as a square, pixel-aligned texture pass for the same 3D room. Image 2 is a guide only: paint white areas and preserve black areas.',
        'Do not move edges, change the camera, crop the image, or introduce objects. Keep the existing shapes, silhouettes, and depth order. Use neutral diffuse light, with minimal baked shadows.',
        prompts.instruction(p.prompt),
      ].join('\n\n'),
    };
  },
  async replay(spec: ViewSpec, url: string) {
    engine().paint(spec,(await decode(url,true)).pixels);
  },
  async apply(spec: ViewSpec, style: string, first: boolean, url: string) {
    const { pixels:gen, size } = await decode(url);
    const p = prepare(spec,style,first);
    const s = engine().size;
    const corrected = colorCorrect(p.state,gen,p.masks,s,s,{band:6*s/1024,blur:Math.round(8*s/1024),falloff:120*s/1024});
    const mask = p.masks.geometry.map((g,i)=>g && !p.masks.known[i] ? 1 : 0);
    const unchanged = untouched(p.state,gen,mask,s,s);
    if (!mask.some((m,i)=>m && !unchanged[i])) throw new Error('Image did not change any editable area');
    const comp = keepOnly(featherComposite(p.state,corrected,p.masks,s,s,10*s/1024),
      p.geometry.map((g,i)=>g && !unchanged[i] ? 1 : 0), p.geometry);
    engine().paint(spec,comp);
    const coverage = engine().atlas.coverage();
    if (!coverage) throw new Error('Image yielded no projectable paint');
    return { comp:png(comp), coverage, size };
  },
  async export() {
    const bytes = await trompe().session.exportGlb();
    return new Promise<string>((resolve,reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result as string);
      reader.onerror = () => reject(reader.error);
      reader.readAsDataURL(new Blob([bytes]));
    });
  },
};
