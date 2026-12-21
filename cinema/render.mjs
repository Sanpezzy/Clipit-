import { build } from "esbuild";
import puppeteer from "puppeteer-core";
import R from "@dimforge/rapier3d-compat";
import fs from "node:fs";
import { once } from "node:events";
import { fileURLToPath } from "node:url";

const [timeline, chrome] = process.argv.slice(2);
const shots = JSON.parse(fs.readFileSync(timeline));
const fps = 18;
await R.init();
const hits = [];
for (const shot of shots) {
  if (shot.prop !== "ball" || shot.action === "throw") continue;
  if (shot.action === "roll") continue;
  if (shot.action === "play") {
    for (let f = 9; f < shot.end - shot.start; f += 18)
      hits.push((shot.start + f) / fps);
    continue;
  }
  const world = new R.World({ x: 0, y: -12, z: 0 });
  world.timestep = 1 / (fps * 6);
  world.createCollider(
    R.ColliderDesc.cuboid(10, 0.1, 10).setTranslation(0, -0.1, 0),
  );
  const body = world.createRigidBody(
    R.RigidBodyDesc.dynamic().setTranslation(0, 2.4, 0),
  );
  world.createCollider(
    R.ColliderDesc.ball(0.22)
      .setRestitution(0.69)
      .setRestitutionCombineRule(R.CoefficientCombineRule.Max),
    body,
  );
  shot.height = [];
  let count = /two bounces/i.test(shot.text) ? 2 : 1;
  for (let f = 0; f < shot.end - shot.start; f++) {
    shot.height.push(body.translation().y);
    for (let j = 0; j < 6; j++) {
      const falling = body.linvel().y < 0;
      world.step();
      if (falling && body.linvel().y >= 0 && count > 0) {
        hits.push((shot.start + f) / fps);
        if (!--count) {
          body.collider(0).setRestitution(0);
          body.setLinvel({ x: 0, y: 1.7, z: 0 }, true);
        }
      }
    }
  }
  world.free();
}
fs.writeFileSync(timeline + ".hits", JSON.stringify(hits));
const bundle = await build({
  entryPoints: [
    fileURLToPath(
      new URL(
        ["ai", "lift"].includes(shots[0].style) ? "film.js" : "scene.js",
        import.meta.url,
      ),
    ),
  ],
  bundle: true,
  loader: { ".png": "dataurl" },
  write: false,
  define: { "process.env.NODE_ENV": '"production"' },
});
const browser = await puppeteer.launch({
  executablePath: chrome,
  args: [
    "--no-sandbox",
    "--enable-unsafe-swiftshader",
    "--use-angle=swiftshader",
    "--disable-dev-shm-usage",
  ],
});
try {
  const page = await browser.newPage();
  await page.setOfflineMode(true);
  await page.addScriptTag({ content: bundle.outputFiles[0].text });
  await page.evaluate((s, f) => window.setup(s, f), shots, fps);
  for (let frame = 0; frame < 60 * fps; frame++) {
    if (frame % 90 === 0) console.error("Frame", frame);
    const data = await page.evaluate((n) => window.draw(n), frame);
    if (!process.stdout.write(Buffer.from(data, "base64")))
      await once(process.stdout, "drain");
  }
} finally {
  await browser.close();
}
