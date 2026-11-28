"""Render the offline preview, verify all live visemes, and measure playback."""
import base64
import io
import json
import os
from pathlib import Path
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

DIST = Path(__file__).resolve().parents[2] / "dist"
VISUAL = """
async () => {
  const rt = window.qartonCinematicRuntime, renderer = window.qartonCinematicRenderer;
  const scene = window.__runtimeLastFrame.scene, turn = scene.textScene.turns[0];
  const data = {}, rotations = new Set(), sway = new Set(), camera = new Set();
  const layer = role => renderer.metrics.lastDraw.characterGeometry.ryan.layers.find(l => l.role === role);
  for (const event of turn.animation.events) {
    await rt.seek(event.atMs + 5);
    const frame = window.__runtimeLastFrame;
    const mouth = layer('mouth'), head = layer('head');
    if (!renderer.metrics.lastDraw.faceRigValid.ryan || mouth.variant !== (event.viseme==='rest'?'closed':event.viseme))
      throw Error('Dialogue/viseme mismatch at ' + event.atMs);
    if (head.rotation!==mouth.rotation || layer('eye_left').rotation!==head.rotation || layer('eye_right').rotation!==head.rotation)
      throw Error('Head attachment mismatch');
    rotations.add(head.rotation); sway.add(layer('body').rotation); camera.add(JSON.stringify(frame.camera));
    if (event.viseme !== 'rest' && !data[event.viseme] && rt.getState().visibleText.length)
      data[event.viseme] = {ms: frame.timeMs, text: rt.getState().visibleText};
  }
  if (Object.keys(data).length !== 5 || rotations.size < 2 || sway.size < 2 || camera.size < 2)
    throw Error('Missing viseme or motion');
  let blink;
  for (let ms=3650;ms<3760;ms+=10) {
    await rt.seek(ms);
    if (layer('eye_left').variant==='closed' && layer('eye_right').variant==='closed') { blink=ms; break; }
  }
  if (!blink) throw Error('No blink in live scene');
  // Fixed camera for inspection of facial pixels at the same scale.
  const c = document.createElement('canvas'); c.width=720;c.height=1280;
  const preview = new renderer.constructor(c);
  for (const [name, sample] of Object.entries({...data, blink:{ms:blink}})) {
    await rt.seek(sample.ms);
    const frame = window.__runtimeLastFrame;
    preview.render({...frame,camera:{x:0,y:0,zoom:1,rotation:0},direction:null});
    const ctx = c.getContext('2d');
    const tile=document.createElement('canvas');tile.width=170;tile.height=270;
    tile.getContext('2d').drawImage(c,288,320,170,270,0,0,170,270);
    sample.png=tile.toDataURL();
    if (name==='blink') data.blink=sample;
  }
  preview.dispose();
  return {poses:data, rotations:rotations.size, bodySwaySamples:sway.size, cameraSamples:camera.size};
}
"""

STABILITY = """
async seconds => {
  const rt = window.qartonCinematicRuntime;
  await rt.replay();
  const start = performance.now(), first = window.__runtimeFrameCount;
  let loops = 0, lastFrame = first, lastTime = start;
  const stamps = [], leases = [], decoded = [], heap = [];
  while (performance.now()-start < seconds*1000) {
    await new Promise(requestAnimationFrame);
    if (rt.getState().transport==='ended') { await rt.replay(); loops++; }
    const count = window.__runtimeFrameCount;
    if (count > lastFrame) { stamps.push(performance.now()-lastTime); lastTime=performance.now(); lastFrame=count; }
    if (!heap.length || performance.now()-heap.at(-1).ms>=5000) {
      heap.push({ms:performance.now(), bytes:performance.memory?.usedJSHeapSize??null});
      decoded.push(rt.decodedAssetBytes); leases.push(rt.assetLeaseCount);
    }
  }
  await rt.pause();
  stamps.sort((a,b)=>a-b);
  const elapsed=(performance.now()-start)/1000, frames=window.__runtimeFrameCount-first;
  return {elapsed,frames,fps:frames/elapsed,p95Ms:stamps[Math.floor(stamps.length*.95)],loops,
          decodedMax:Math.max(...decoded),leasesMax:Math.max(...leases),heapBytes:heap.map(sample=>sample.bytes)};
}
"""

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
    page = browser.new_page(offline=True, is_mobile=True, has_touch=True, viewport={"width":390,"height":844})
    errors, network = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("request", lambda req: network.append(req.url) if req.url.startswith(("http:", "https:")) else None)
    page.add_init_script("""window.audioCalls=0; for(const key of ['AudioContext','webkitAudioContext','MediaRecorder'])
      if(window[key]) window[key]=class {constructor(){window.audioCalls++;throw Error(key)}};""")
    page.goto((DIST / "qarton-ryan-caps09b15.html").as_uri())
    page.wait_for_function("window.__runtimeLastFrame")
    result = page.evaluate(VISUAL)
    order = ("closed", "open", "round", "wide", "teeth", "blink")
    sheet = Image.new("RGB", (170*len(order),294), "#271a17")
    draw = ImageDraw.Draw(sheet)
    images = []
    for i, name in enumerate(order):
        data = result["poses"][name]
        tile = Image.open(io.BytesIO(base64.b64decode(data.pop("png").split(",")[1]))).convert("RGB")
        images.append(tile.tobytes())
        sheet.paste(tile,(i*170,24))
        draw.text((i*170+7,5),f"{name}  {data['ms']} ms",fill="#fff0ce")
    assert len(set(images)) == 6
    sheet.save(DIST / "qarton-ryan-caps09b15-visual.png")
    stats = page.evaluate(STABILITY, int(os.environ.get("QARTON_RYAN_SECONDS", "300")))
    assert not errors and not network and page.evaluate("window.audioCalls") == 0, (errors, network)
    assert stats["fps"] >= 30 and stats["leasesMax"] == 1
    result.update(stability=stats, httpRequests=len(network), browser=browser.version)
    (DIST / "qarton-ryan-caps09b15-results.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
    print(json.dumps(result,ensure_ascii=False,indent=2))
