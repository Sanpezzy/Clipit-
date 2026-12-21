import { makeWorld } from "./world.js";
import forestArt from "./moonwood.png";
import * as T from "three";
import { interpolate, Easing } from "remotion";

window.setup = async (shots, fps) => {
  const { sin, cos, PI } = Math;
  const scene = new T.Scene(),
    camera = new T.PerspectiveCamera(43, 9 / 16, 0.05, 65);
  const renderer = new T.WebGLRenderer({
    alpha: true,
    antialias: true,
    preserveDrawingBuffer: true,
  });
  renderer.setSize(540, 960);
  const plate = new Image();
  plate.src = forestArt;
  await plate.decode();
  const back = document.createElement("canvas");
  back.width = 540;
  back.height = 960;
  const bg = back.getContext("2d");
  bg.filter = "blur(2px) brightness(.74)";
  bg.drawImage(plate, -5, -5, 550, 970);
  const sphere = new T.SphereGeometry(1, 24, 16),
    cone = new T.ConeGeometry(1, 1, 9);
  function group(parent, x = 0, y = 0, z = 0) {
    const g = new T.Group();
    parent.add(g);
    g.position.set(x, y, z);
    return g;
  }
  function mesh(p, color, x, y, z, a, b, c, geo = sphere, lit = true) {
    const m = new T.Mesh(
      geo,
      lit
        ? new T.MeshPhongMaterial({ color, shininess: 26, specular: 0x141419 })
        : new T.MeshBasicMaterial({ color }),
    );
    m.position.set(x, y, z);
    m.scale.set(a, b, c);
    p.add(m);
    return m;
  }
  const sky = new T.HemisphereLight(0xb5d9ff, 0x58355e, 1.22);
  scene.add(sky);
  const rim = new T.DirectionalLight(0x86faff, 4);
  rim.position.set(-4, 6, -5);
  scene.add(rim);
  const key = new T.PointLight(0xffad64, 11, 6);
  key.position.set(1.5, 2, 1.6);
  scene.add(key);
  const edge = new T.DirectionalLight(0x56e8ff, 4.5);
  edge.position.set(-3, 1, -3);
  scene.add(edge);
  const glow = document.createElement("canvas");
  glow.width = glow.height = 128;
  const gc = glow.getContext("2d"),
    g = gc.createRadialGradient(64, 64, 0, 64, 64, 64);
  for (const [at, c] of [
    [0, "#fff"],
    [0.4, "#ffffff80"],
    [1, "#ffffff00"],
  ])
    g.addColorStop(at, c);
  gc.fillStyle = g;
  gc.fillRect(0, 0, 128, 128);
  const lightMap = new T.CanvasTexture(glow);
  function shine(parent, x, y, z, size, color) {
    const sprite = new T.Sprite(
      new T.SpriteMaterial({
        map: lightMap,
        color,
        transparent: true,
        depthWrite: false,
        blending: T.AdditiveBlending,
      }),
    );
    sprite.position.set(x, y, z);
    sprite.scale.setScalar(size);
    parent.add(sprite);
    return sprite;
  }
  function shadow(size) {
    const s = new T.Mesh(
      new T.PlaneGeometry(size * 3, size * 2),
      new T.MeshBasicMaterial({
        map: lightMap,
        color: 0x000311,
        transparent: true,
        depthWrite: false,
      }),
    );
    s.rotation.x = -PI / 2;
    scene.add(s);
    return s;
  }
  const footShade = shadow(0.65),
    ballShade = shadow(0.25);
  function actor(species = "rabbit", gold = 0xf29718, wrap = 0xbb2233) {
    const bunny = group(scene),
      head = group(bunny, 0, 1.22, 0);
    const fur =
        species === "fox"
          ? 0xff8945
          : species === "bear"
            ? 0xa75d39
            : species === "cat"
              ? 0xada5bb
              : 0xffe5c9,
      black = 0x140e20;
    mesh(bunny, gold, 0, 0.61, 0, 0.41, 0.51, 0.34);
    mesh(bunny, 0xa02c24, 0, 0.94, 0, 0.45, 0.135, 0.38);
    mesh(head, gold, 0, 0, -0.06, 0.609, 0.604, 0.53);
    mesh(head, fur, 0, -0.02, 0.09, 0.54, 0.49, 0.46);
    // Padded collar, swinging scarf, brass toggles and double stitched cuffs.
    const scarf = group(bunny, 0, 0.846, 0);
    for (let j = 0; j < 3; j++)
      mesh(scarf, wrap, 0, -j * 0.054, 0, 0.455, 0.083, 0.425);
    const tail = group(scarf, -0.24, -0.03, 0.34);
    mesh(tail, wrap, 0, -0.205, 0, 0.101, 0.294, 0.048);
    for (const y of [-0.36, -0.402])
      mesh(tail, 0xffae60, 0, y, 0.032, 0.087, 0.013, 0.015);
    for (let j = 0; j < 3; j++) {
      const y = 0.605 - j * 0.115,
        z = 0.34 - j * j * 0.009;
      mesh(bunny, 0x512438, 0, y, z, 0.064, 0.018, 0.019);
      mesh(bunny, 0xffbf64, 0.037, y, z + 0.012, 0.022, 0.023, 0.017);
    }
    for (const d of [-1, 1]) {
      mesh(head, 0xfff3de, d * 0.061, -0.115, 0.53, 0.096, 0.067, 0.045);
      for (let i = 0; i < 3; i++)
        mesh(
          head,
          0x8e4936,
          d * (0.247 + i * 0.031),
          -0.112 + 0.02 * (i % 2),
          0.495 - i * 0.018,
          0.009,
          0.009,
          0.009,
        );
    }
    mesh(head, 0x632834, 0, -0.062, 0.576, 0.051, 0.034, 0.033);
    mesh(head, 0xffb4a4, -0.009, -0.048, 0.604, 0.018, 0.006, 0.006);
    const mouth = mesh(head, black, 0, -0.185, 0.518, 0.046, 0.046, 0.018);
    const limbs = [];
    for (const d of [-1, 1]) {
      const ear = group(head, 0.23 * d, 0.36, 0);
      mesh(ear, fur, 0, 0.38, 0, 0.155, 0.51, 0.13);
      mesh(ear, 0xe57970, 0, 0.4, 0.093, 0.083, 0.36, 0.052);
      const eye = group(head, 0.205 * d, 0.032, 0.463);
      eye.rotation.y = d * 0.32;
      mesh(eye, 0x54283a, 0, 0.011, -0.005, 0.131, 0.158, 0.077);
      mesh(eye, 0xfff8ec, 0, 0, 0, 0.125, 0.155, 0.083);
      const iris = group(eye, 0, 0, 0.032);
      mesh(iris, 0x492236, 0, 0, 0, 0.108, 0.137, 0.07);
      mesh(iris, 0x99502c, 0, -0.02, 0.016, 0.096, 0.111, 0.06);
      mesh(iris, 0x0c1024, 0, 0.011, 0.034, 0.087, 0.109, 0.052);
      mesh(
        iris,
        0xfffbe8,
        -0.036,
        0.059,
        0.081,
        0.031,
        0.031,
        0.014,
        sphere,
        false,
      );
      mesh(
        iris,
        0xa0edff,
        0.042,
        -0.034,
        0.079,
        0.012,
        0.012,
        0.009,
        sphere,
        false,
      );

      mesh(head, 0xf39987, d * 0.32, -0.095, 0.425, 0.076, 0.032, 0.022);
      const brow = mesh(
        head,
        0x573538,
        0.217 * d,
        0.242,
        0.45,
        0.106,
        0.022,
        0.022,
      );
      const arm = group(bunny, 0.34 * d, 0.8, 0);
      mesh(arm, gold, 0, -0.14, 0, 0.121, 0.218, 0.13);
      mesh(arm, fur, 0, -0.32, 0, 0.105, 0.118, 0.11);
      const leg = group(bunny, 0.18 * d, 0.38, 0);
      mesh(leg, 0x422338, 0, -0.213, 0.04, 0.148, 0.176, 0.207);
      mesh(arm, 0xb94e1c, 0, -0.272, 0, 0.122, 0.047, 0.132);
      limbs.push({ iris, d, ear, eye, brow, arm, leg });
    }
    for (const { ear } of limbs) {
      if (species === "bear") ear.scale.set(1.43, 0.37, 1.5);
      if (["cat", "fox"].includes(species)) {
        ear.clear();
        mesh(ear, fur, 0, 0.17, 0, 0.24, 0.6, 0.18, cone);
        mesh(ear, 0xffa39d, 0, 0.16, 0.066, 0.137, 0.45, 0.135, cone);
      }
    }
    return { bunny, head, tail, limbs, mouth };
  }
  const world =
    shots[0].style === "world"
      ? await makeWorld({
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
        })
      : null;
  const { bunny, head, tail, limbs, mouth } = actor();
  const beast = group(scene);
  const sparks = [];
  for (const d of [-1, 1]) {
    sparks.push(shine(beast, d * 0.29, 3.19, 0.735, 0.72, 0xff3207));
    for (let j = 0; j < 9; j++) {
      mesh(
        beast,
        0x020513,
        d * (0.59 + 0.02 * j),
        2.67 - 0.17 * j,
        0,
        0.18,
        0.58,
        0.18,
        cone,
      ).rotation.z = PI + d * 0.35;
    }
  }
  for (let j = 0; j < 14; j++)
    mesh(
      beast,
      0x030312,
      (j - 6.5) * 0.089,
      2.47 + cos(j) * 0.09,
      0.41,
      0.112,
      0.57,
      0.14,
      cone,
    ).rotation.z = PI + 0.2 * sin(j);

  mesh(beast, 0x040516, 0, 1.4, 0, 0.89, 1.64, 0.6);
  mesh(beast, 0x040312, 0, 3.15, 0, 0.81, 0.84, 0.68);
  for (const d of [-1, 1]) {
    mesh(beast, 0x060514, d * 0.48, 4.18, 0, 0.19, 0.84, 0.18).rotation.z =
      -d * 0.29;
    mesh(beast, 0x050514, d * 0.97, 1.39, 0, 0.203, 1.47, 0.27).rotation.z =
      d * 0.16;
    mesh(
      beast,
      0xff4616,
      d * 0.29,
      3.19,
      0.645,
      0.105,
      0.153,
      0.055,
      sphere,
      false,
    );
    mesh(
      beast,
      0xfff7bd,
      d * 0.29,
      3.19,
      0.698,
      0.046,
      0.08,
      0.02,
      sphere,
      false,
    );
  }
  for (let i = -6; i <= 6; i++)
    mesh(
      beast,
      0xffc898,
      i * 0.069,
      2.81 + i * i * 0.004,
      0.608,
      0.031,
      0.093 + cos(i * 5) * 0.035,
      0.024,
      cone,
      false,
    ).rotation.z = PI;
  const clue = group(beast, 0, 2.47, 0.08);
  clue.visible = shots.some((s) => /blue scarf/i.test(s.text));
  for (let i = 0; i < 3; i++)
    mesh(clue, 0x118cf9, 0, -0.103 * i, 0, 0.895, 0.139, 0.727);
  const end = group(clue, 0.43, -0.12, 0.64);
  mesh(end, 0x108eff, 0, -0.58, 0, 0.17, 0.7, 0.102);
  for (const y of [-0.95, -1.02])
    mesh(end, 0xa0edff, 0, y, 0.081, 0.145, 0.026, 0.028);
  const ball = group(scene);
  mesh(ball, 0xf31820, 0, 0, 0, 0.22, 0.22, 0.22);
  mesh(
    ball,
    0xffdda6,
    0,
    0,
    0,
    1,
    1,
    1,
    new T.TorusGeometry(0.216, 0.013, 6, 32),
  ).rotation.x = 1.3;
  const out = document.createElement("canvas");
  out.width = 540;
  out.height = 960;
  const ctx = out.getContext("2d"),
    v = ctx.createRadialGradient(270, 420, 110, 270, 456, 560);
  v.addColorStop(0, "transparent");
  v.addColorStop(1, "rgba(1,3,18,.84)");
  window.draw = (n) => {
    const s = shots.find((a) => a.end > n),
      f = n - s.start,
      t = n / fps;
    const u = interpolate(f, [0, s.end - s.start], [0, 1], {
      easing: Easing.inOut(Easing.sin),
    });
    let background = back;
    if (world) {
      bunny.visible = footShade.visible = beast.visible = false;
      background = world({ s, t, u, f, ball, ballShade });
    } else {
      const run = s.action === "run",
        scared = s.emotion === "scared",
        solo = s.actors[0] === "ghost";
      const beat = t * (run ? 16 : 3),
        stride = sin(beat);
      bunny.visible = footShade.visible = s.actors.includes("rabbit");
      beast.visible = s.actors.includes("ghost");
      beast.position.set(
        solo ? 0 : 0.39,
        0.04 * sin(t * 4),
        solo ? -1 + u * 1.5 : -5 + u * 3.6,
      );
      end.rotation.z = 0.24 + 0.17 * sin(t * 3);
      beast.rotation.z = 0.06 * sin(t * 2);
      bunny.position.set(
        beast.visible ? -0.24 : 0.03,
        run ? 0.17 * Math.abs(stride) : 0.024 * sin(beat),
        0,
      );
      head.rotation.set(
        -0.08 + 0.1 * sin(beat * 0.5),
        run
          ? 0.32 * sin(t * 5)
          : beast.visible
            ? -1.7 * u
            : 0.21 * sin(t * 1.8),
        0.12 * cos(beat),
      );
      const speech = s.voice?.[f] || 0;
      const gaze = Math.tanh(4 * sin(t * 1.52));
      const listen = sin(PI * u);
      const toss = s.action === "throw";
      const pivot = interpolate(u, [0, 0.25, 0.52, 1], [0, -0.18, 2.66, 3.1]);
      if (toss) {
        bunny.rotation.y = pivot;
        head.rotation.y = -0.12;
      } else
        bunny.rotation.y = run
          ? 0.27 * sin(beat)
          : beast.visible
            ? -u * 0.92
            : 0.12 * gaze;
      if (s.prop === "ball" && !run && !toss && !beast.visible)
        head.rotation.x = 0.14 + 0.23 * listen;
      head.rotation.z *= 0.68;
      tail.rotation.z = -0.37 + 0.14 * sin(beat - 0.5) - (run ? 0.91 : 0);
      mouth.scale.y = 0.017 + speech * 0.065;
      mouth.scale.x = 0.031 + 0.025 * (1 - speech);
      for (const sp of sparks) sp.material.opacity = 0.6 + 0.25 * sin(beat);

      for (const { iris, d, ear, eye, brow, arm, leg } of limbs) {
        ear.rotation.z = -d * (0.24 + 0.17 * cos(beat - 0.45) + 0.1 * d);
        ear.rotation.x = run ? -0.8 + 0.24 * stride : 0.13 * stride;
        eye.scale.y =
          (scared ? 1.06 : 0.95) *
          Math.min(1, 0.07 + Math.abs(((t + 0.44) % 3.13) - 0.16) * 9);
        iris.position.x = gaze * 0.017;
        iris.position.y = s.prop === "ball" ? -0.017 : 0.008;
        ear.rotation.x += 0.14 * sin(t * 4 + d) - 0.18 * listen;
        ear.rotation.z += d * 0.18 * listen;

        brow.rotation.z = d * (scared ? -0.52 : -0.18);
        arm.rotation.z = d * (scared ? 1.07 : 0.34);
        arm.rotation.x = run
          ? d * stride * 1.15
          : s.action === "throw"
            ? -PI * (1 - u)
            : -0.22;
        leg.rotation.x = run ? -d * stride * 0.92 : 0;
      }
      if (scared && !run) {
        for (const { arm, d } of limbs) {
          arm.rotation.z = d * (0.39 - 0.99 * listen);
          arm.rotation.x = -0.62 - 1.08 * listen;
        }
      }
      footShade.position.x = bunny.position.x;
      ball.visible = ballShade.visible = s.prop === "ball";
      if (ball.visible) {
        const toss = s.action === "throw";
        ball.position.set(
          toss ? 0.43 * cos(pivot) : bunny.visible ? 0.41 : 0,
          toss ? 0.98 + 1.13 * sin(PI * u) : s.height[f],
          toss ? -0.7 * sin(pivot) - 10 * Math.max(0, u - 0.44) : 0.84,
        );
        ball.rotation.z = t * 5;
        ballShade.position.set(ball.position.x, 0.011, ball.position.z);
      }
      const empty = !bunny.visible && !solo;
      const distance = solo
        ? 5 - u * 1.68
        : empty
          ? 3.48 - 0.61 * u
          : beast.visible
            ? 5.6
            : ball.visible
              ? 4.85
              : run
                ? 3.65
                : 2.95 - 0.65 * u;
      const focus = solo
        ? 3.14
        : empty
          ? 0.83 - 0.35 * u
          : beast.visible
            ? 1.93
            : ball.visible
              ? 1.12
              : 1.34;
      camera.position.set(
        (u - 0.5) * (solo ? 0.18 : 1.05),
        empty ? 0.47 : solo ? 2.6 : 1.12 + 0.13 * sin(t),
        distance,
      );
      camera.lookAt(0, focus, 0);
      if (!solo && !beast.visible && !empty && !run && s.prop === "none") {
        camera.position.x += shots.indexOf(s) % 2 ? 0.56 : -0.55;
        camera.lookAt(0, 1.27, 0);
      }
      if (run) camera.rotation.z = 0.034 * sin(beat);
      if (solo) camera.rotation.z = 0.12 * u;
      key.intensity = solo ? 2 : 8 + 0.6 * sin(4 * t);
    }
    const run = s.action === "run";
    renderer.render(scene, camera);
    ctx.drawImage(background, 0, 0);
    ctx.drawImage(renderer.domElement, 0, 0);
    ctx.globalCompositeOperation = "lighter";
    for (let i = 0; i < 52; i++) {
      const x = ((i * 139 + 20 * sin(i + t * 0.6)) % 580) - 20,
        y = 910 - ((i * 227 + t * (run ? 57 : 9)) % 935);
      if (x > 145 && x < 395 && y > 225 && y < 700) continue;
      const r = 1.2 + (i % 5) * 0.31;
      ctx.globalAlpha = 0.25 + 0.22 * sin(i + t * 2);
      ctx.drawImage(glow, x - r * 6, y - r * 6, r * 12, r * 12);
      ctx.fillStyle = "#ffae33";
      ctx.fillRect(x - r, y - r, r * 2, r * 2);
    }
    ctx.globalAlpha = 1;
    ctx.globalCompositeOperation = "source-over";

    ctx.fillStyle = v;
    ctx.fillRect(0, 0, 540, 960);
    return out.toDataURL("image/jpeg", 0.94).split(",")[1];
  };
};
