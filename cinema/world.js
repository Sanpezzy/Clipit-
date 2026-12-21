import * as T from "three";
import kitchen from "./kitchen.png";
import orchard from "./orchard.png";
import river from "./river.png";
import house from "./house.png";

const { sin, cos, PI } = Math;
const clamp = (x) => Math.min(1, Math.max(0, x));
const art = { kitchen, river, orchard, house };

export async function makeWorld({
  shots,
  scene,
  camera,
  actor,
  shadow,
  mesh,
  shine,
  group,
  sphere,
  cone,
  key,
  rim,
  back,
}) {
  const sets = { forest: back };
  for (const name of new Set(shots.map((s) => s.setting))) {
    if (sets[name]) continue;
    const image = new Image();
    image.src = art[name];
    await image.decode();
    const plate = document.createElement("canvas");
    plate.width = 540;
    plate.height = 960;
    plate.getContext("2d").drawImage(image, 0, 0, 540, 960);
    sets[name] = plate;
  }
  const cast = shots[0].cast;
  const lead = actor(cast.lead, cast.coat),
    friend = actor(cast.companion, 0x326898, cast.scarf);
  lead.shade = shadow(0.7);
  friend.shade = shadow(0.6);
  // A knotted scarf and a folded ear identify the younger sibling even in silhouette.
  mesh(friend.bunny, cast.scarf, -0.23, 0.81, 0.355, 0.136, 0.113, 0.12);
  const wood = 0x532720,
    brass = 0xda8c30;
  const ferry = group(scene),
    guide = group(ferry, 0.68, 0.02, 0);
  const box = new T.BoxGeometry();
  for (let j = 0; j < 4; j++)
    mesh(
      ferry,
      j % 2 ? wood : 0x753f29,
      0,
      -0.22 + j * 0.13,
      0.6,
      3.5 + j * 0.18,
      0.127,
      0.15,
      box,
    );
  mesh(ferry, 0xba7943, 0, 0.255, 0.6, 4.22, 0.074, 0.18, box);
  mesh(guide, 0x192138, 0, 1.02, 0, 0.77, 2.94, 0.52, cone);
  const hood = group(guide, 0, 2.21, 0);
  mesh(hood, 0x242439, 0, 0, 0, 0.54, 0.68, 0.49);
  mesh(hood, 0x070819, 0, -0.05, 0.208, 0.45, 0.54, 0.359);
  for (const d of [-1, 1]) {
    mesh(
      hood,
      0xffcb55,
      d * 0.141,
      0,
      0.553,
      0.028,
      0.06,
      0.022,
      sphere,
      false,
    );
    shine(hood, d * 0.141, 0, 0.58, 0.28, 0xff8e31);
    mesh(guide, 0x39273a, d * 0.41, 1.18, 0.1, 0.2, 0.62, 0.24).rotation.z =
      d * 0.36;
  }
  const staff = group(guide, 0.59, 1, 0.29);
  mesh(staff, wood, 0, 0.13, 0, 0.043, 2, 0.043);
  for (let i = 0; i < 3; i++)
    mesh(guide, brass, 0.59, 0.97 + i * 0.07, 0.314, 0.1, 0.04, 0.088);
  const lamp = group(scene);
  mesh(lamp, 0xffba44, 0, 0, 0, 0.15, 0.258, 0.15, sphere, false);
  for (const d of [-1, 1]) {
    mesh(lamp, brass, 0, d * 0.24, 0, 0.207, 0.07, 0.207);
    mesh(lamp, wood, d * 0.151, 0, 0, 0.02, 0.29, 0.02);
  }
  shine(lamp, 0, 0, 0.17, 1.5, 0xff780e);
  const bell = group(scene);
  mesh(bell, brass, 0, 0, 0, 0.35, 0.447, 0.35);
  mesh(
    bell,
    brass,
    0,
    -0.224,
    0,
    1,
    1,
    1,
    new T.CylinderGeometry(0.34, 0.49, 0.25, 24),
  );
  mesh(bell, 0x623311, 0, -0.417, 0, 0.11, 0.14, 0.11);
  mesh(bell, wood, 0, 0.92, 0, 0.046, 0.73, 0.046);
  const wisp = group(scene);
  for (let i = 0; i < 23; i++) shine(wisp, 0, 0, 0, 0.19 - i * 0.006, 0x60fbff);
  const shade = group(scene);
  for (const d of [-1, 1]) {
    mesh(
      shade,
      0x09051a,
      d * 0.15,
      0.43,
      0,
      0.104,
      0.43,
      0.1,
      sphere,
      false,
    ).rotation.z = -d * 0.25;
    shine(shade, d * 0.124, 0.034, 0.42, 0.064, 0xffb01f);
  }
  mesh(shade, 0x09051a, 0, 0, 0, 0.41, 0.36, 0.34, sphere, false);
  mesh(shade, 0x09051a, 0, -0.47, 0, 0.53, 0.33, 0.28, sphere, false);
  // Build framing trees in world space so a moving camera changes the sight lines.
  const grove = group(scene);
  for (const d of [-1, 1]) {
    for (let i = 0; i < 4; i++) {
      const tree = group(grove, d * (1.53 + i * 0.31), 0, -2 - i * 1.7);
      mesh(tree, wood, 0, 1, 0, 0.086, 1.54, 0.086);
      for (let j = 0; j < 4; j++) {
        const radius = 0.82 - j * 0.12;
        mesh(tree, 0x0b3941, 0, 1.3 + j * 0.61, 0, radius, 1.9, radius, cone);
        mesh(
          tree,
          0xb3d9f2,
          0,
          1.53 + j * 0.61,
          0,
          radius * 0.81,
          1.48,
          radius * 0.81,
          cone,
        ).name = "snow";
      }
    }
  }
  const stage = document.createElement("canvas");
  stage.width = 540;
  stage.height = 960;
  const ctx = stage.getContext("2d");
  return ({ s, t, u, f, ball, ballShade }) => {
    const act = s.action,
      pair = s.actors.includes("lead") && s.actors.includes("companion");
    const play = act === "play",
      cross = act === "cross",
      pay = act === "sacrifice",
      sink = act === "sink";
    const reveal = act === "reveal",
      call = act === "call",
      roll = act === "roll",
      run = act === "run";
    const h = f / 18,
      speech = s.voice[f],
      last = shots.indexOf(s) === shots.length - 1;
    const wet = ["river", "orchard", "house"].includes(s.setting);
    const warm = s.setting === "kitchen";
    ctx.drawImage(sets[s.setting], 0, 0);
    grove.visible = !!s.trees && s.setting !== "kitchen";
    if (grove.visible)
      grove.traverse((m) => {
        if (m.name === "snow") m.visible = s.snow;
      });
    if (s.dusk) {
      ctx.fillStyle = "rgba(234,85,29,.24)";
      ctx.fillRect(0, 0, 540, 960);
    }
    if (s.snow && !warm) {
      ctx.fillStyle = "#dffaff";
      for (let j = 0; j < 170; j++) {
        ctx.beginPath();
        ctx.arc(
          (j * 97 + 560 + 18 * cos(j + t)) % 540,
          (j * 53 + t * (38 + (j % 50))) % 960,
          1 + (j % 3),
          0,
          PI * 2,
        );
        ctx.fill();
      }
    } else if (wet || (s.weather === "rain" && !warm)) {
      ctx.strokeStyle = "#99f6ff";
      ctx.lineWidth = 1;
      for (let i = 1; i < 125; i++) {
        const y = (i * 89 + t * 610) % 960,
          x = (i * 147 + 1000 - t * 54) % 540;
        ctx.globalAlpha = 0.09 + 0.08 * sin(i);
        ctx.beginPath();
        ctx.moveTo(x, y);
        ctx.lineTo(x - 2, y + 20);
        ctx.stroke();
        const ry = wet && call ? 776 : 556;
        ctx.beginPath();
        ctx.ellipse(
          (i * 163) % 540,
          ry + ((i * 71) % (960 - ry)),
          2 + 14 * ((t + i * 0.19) % 1),
          1.7,
          0,
          0,
          2 * PI,
        );
        ctx.stroke();
      }
      ctx.globalAlpha = 1;
    }
    key.color.setHex(warm || cross || sink ? 0xffae59 : 0xffc391);
    rim.color.setHex(warm ? 0xffaf62 : 0x63efff);
    key.position.set(warm ? -1.8 : 1.55, pay ? 0.42 : 1.86, 1.9);
    key.intensity = warm ? 12 + sin(12 * t) : pay ? 9 - 8 * u : 8;
    ferry.visible = cross || pay;
    guide.visible = cross;
    ferry.position.y = 0.06 * sin(2.7 * t);
    ferry.rotation.z = 0.03 * sin(t * 2);
    hood.rotation.set(
      0.12 * sin(4 * t) + 0.22,
      -0.42 - 0.26 * u,
      0.16 * cos(t * 2),
    );
    staff.rotation.z = 0.16 * sin(t * 2);
    bell.visible = sink;
    bell.position.set(-0.49, 2.55, 0);
    bell.rotation.z = sin(4.6 * h) * 0.56 * (1 - u);
    lamp.visible = cross || sink;
    lamp.position.set(
      cross ? 0.17 : 0.26,
      sink ? 1.53 - 2.75 * u : 0.96 + 0.12 * sin(t * 3),
      0.48,
    );
    lamp.rotation.z = 0.2 * cos(t * 3);
    shade.visible = call;
    shade.position.set(last ? 0 : 0.11 * (1 - u), 0.07 + 0.024 * sin(t * 3), 0);
    shade.rotation.z = 0.23 * sin(h * 1.3);
    shade.scale.setScalar(last ? 0.48 : 0.48 * clamp(u * 2));
    if (call)
      for (const light of shade.children.filter((x) => x.isSprite)) {
        light.material.opacity = last ? clamp(u * 5) * (0.75 + speech) : 0;
        light.scale.setScalar(0.127);
      }
    wisp.visible = pay;
    for (const [i, p] of wisp.children.entries()) {
      const a = clamp((u - i * 0.008) * 1.28);
      p.position.set(
        0.07 + 0.27 * sin(a * 9),
        1.02 - a * 1.43,
        0.63 + a * 0.83,
      );
      p.material.opacity = sin(PI * a);
    }
    for (const [id, rig] of [
      ["lead", lead],
      ["companion", friend],
    ]) {
      const { bunny, head, limbs, tail, mouth } = rig,
        other = rig === friend,
        d = other ? 1 : -1;
      bunny.visible = s.actors.includes(id);
      rig.shade.visible = bunny.visible && !ferry.visible;
      if (!bunny.visible) continue;
      const step = t * (run ? 15 : 7),
        walk = run || (reveal && other);
      const x = pair ? d * 0.54 : cross ? -0.67 : roll ? -0.4 : 0;
      const z = other && reveal ? -4 * (1 - u) : 0;
      const bob = walk ? 0.12 * Math.abs(sin(step)) : 0.024 * sin(t * 3 + d);
      bunny.position.set(x, bob + (ferry.visible ? ferry.position.y : 0), z);
      rig.shade.position.set(x, 0.006, z);
      bunny.scale.setScalar(other ? 0.83 : 1);
      bunny.rotation.y = pair
        ? -d * (reveal && !other ? 1.15 + u : 0.68)
        : cross
          ? 0.96
          : pay
            ? 0.32
            : roll
              ? 0.48
              : -0.17;
      head.rotation.set(
        pay ? 0.67 * u : roll ? 0.44 * u : play ? 0.27 : 0.07 * sin(t * 4),
        0.18 * sin(2 * t + d),
        0.13 * cos(t * 2 + d),
      );
      tail.rotation.z = -0.38 + 0.19 * sin(t * 3);
      mouth.scale.y =
        0.014 +
        ((other && act === "speak") || (!other && pay)
          ? speech * 0.068
          : 0.008);
      for (const limb of limbs) {
        const sign = limb.d;
        limb.eye.scale.y = Math.min(
          1,
          0.08 + Math.abs(((t + d + 4) % 3) - 1.44) * 10,
        );
        limb.iris.position.x = pair ? -d * 0.016 : 0.014 * cos(t * 2);
        limb.brow.rotation.z = -sign * (play ? 0.08 : 0.36 + 0.16 * sin(h * 3));
        limb.ear.rotation.z =
          -sign *
          (0.22 + 0.11 * cos(step * 0.5) + Number(other && sign === 1) * 0.68);
        limb.ear.rotation.x = 0.17 * sin(step - 0.6) - 0.18;
        limb.arm.rotation.z = sign * (0.32 + 0.08 * sin(t * 4));
        limb.arm.rotation.x = walk
          ? sign * sin(step)
          : play
            ? -1 + 0.64 * sin(h * 4 + d)
            : pay
              ? -1.21
              : other && act === "speak"
                ? -0.92 * sign * sin(PI * u)
                : -0.21;
        limb.leg.rotation.x = walk ? -sign * sin(step) : 0;
      }
    }
    ball.visible = ballShade.visible = s.prop === "ball";
    if (ball.visible) {
      const x = play ? 0.49 * cos(PI * h) : roll ? 1.14 - 1.04 * u : 0.42;
      ball.position.set(
        x,
        play ? 0.22 + 0.54 * Math.abs(cos(PI * h)) : roll ? 0.22 : s.height[f],
        roll ? -1 + 2 * u : 0.72,
      );
      ball.rotation.z = roll ? u * 10 : t * 4;
      ballShade.position.set(x, 0.01, ball.position.z);
    }
    const distance = call
      ? 6.75
      : cross
        ? 6.55 - u
        : pair
          ? 5.92 - u * 0.7
          : sink
            ? 5.25
            : pay
              ? 3.78 - u * 0.85
              : roll
                ? 4.87 - u
                : ball.visible
                  ? 4.93
                  : 3.22 - 0.76 * u;
    camera.position.set(
      call ? 0 : (u - 0.5) * 0.91,
      call ? 0 : roll ? 0.36 : pay ? 1.94 : 1.14,
      distance,
    );
    camera.lookAt(
      0,
      call ? 0 : cross ? 1.43 : sink ? 1.51 : roll ? 0.88 : pay ? 0.87 : 1.1,
      0,
    );
    return stage;
  };
}
