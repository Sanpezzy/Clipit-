import { stride } from "./motion.mjs";
import * as T from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import { interpolate, Easing } from "remotion";
import lift from "./lift.png";
import hall from "./hall.png";
import lobby from "./lobby.png";

const { sin, cos, PI } = Math;
const colors = {
  brass: 0xd5802c,
  ivory: 0xffedce,
  amber: 0xffad29,
  red: 0xbb263b,
  rose: 0xff6972,
  indigo: 0x2f2a72,
  teal: 0x058688,
  blue: 0x286fc2,
  green: 0x147354,
  silver: 0xaac2cb,
  purple: 0x6f478d,
  black: 0x121427,
};
const sphere = new T.SphereGeometry(1, 30, 20),
  box = new RoundedBoxGeometry(2, 2, 2, 3, 0.35),
  cylinder = new T.CylinderGeometry(1, 1, 2, 36),
  ring = new T.TorusGeometry(1, 0.095, 8, 40),
  cone = new T.ConeGeometry(1, 2, 20);
const shapes = { sphere, box, cylinder, ring, cone };
const dark = 0x14172a,
  gold = 0xd5853a,
  trim = 0xffc980,
  red = 0x96152d;
function item(parent, color, x, y, z, w, h, d, geometry = sphere, lit = true) {
  const m = new T.Mesh(
    geometry,
    lit
      ? new T.MeshPhongMaterial({
          color,
          shininess: 35,
          specular: color === gold ? 0x705236 : 0x232333,
        })
      : new T.MeshBasicMaterial({ color }),
  );
  m.position.set(x, y, z);
  m.scale.set(w, h, d);
  parent.add(m);
  return m;
}
function group(p, x = 0, y = 0, z = 0) {
  const g = new T.Group();
  p.add(g);
  g.position.set(x, y, z);
  return g;
}
function rod(p, c, a, b, r) {
  const start = new T.Vector3(...a),
    dir = new T.Vector3(...b).sub(start);
  const m = item(p, c, 0, 0, 0, r, dir.length() / 2, r, cylinder);
  m.position.copy(start).addScaledVector(dir, 0.5);
  m.quaternion.setFromUnitVectors(new T.Vector3(0, 1, 0), dir.normalize());
  return m;
}
const clamp = (x) => Math.min(1, Math.max(0, x));
const smooth = (x) => clamp(x) ** 2 * (3 - 2 * clamp(x));
const tap = (t) =>
  Math.exp(-((t - 0.33) ** 2) / 0.002) + Math.exp(-((t - 0.62) ** 2) / 0.002);
function signature(s) {
  let h = 13;
  for (const ch of s) h = (h * 31 + ch.charCodeAt(0)) % 100003;
  return h / 100003;
}
function turnProfile(values) {
  const pts = [
    new T.Vector2(0, -1),
    ...values.map((v, i) => new T.Vector2(0.22 + 0.086 * v, i * 0.4 - 1)),
    new T.Vector2(0, 1),
  ];
  return new T.LatheGeometry(pts, 28);
}
function puppet(scene, design, role) {
  const root = group(scene),
    chest = group(root, 0, 0.49),
    head = group(chest, 0, 0.99);
  const custom = !!role,
    mum = role === "maker",
    broken = role === "lost";
  const coat = custom
    ? mum
      ? 0x287076
      : broken
        ? 0x375162
        : red
    : colors[design.body];
  const face = custom
    ? broken
      ? 0x7f6754
      : mum
        ? 0xc88763
        : 0xffd899
    : colors[design.face];
  const frame = custom ? gold : coat,
    joints = [];
  const wide = custom ? 1 : 0.72 + 0.32 * signature(design.kind);
  head.scale.x = wide;
  if (!custom)
    chest.scale.y = { round: 0.91, tall: 1.25, slim: 1.11, short: 0.82 }[
      design.build
    ];
  if (custom) item(chest, coat, 0, 0.22, 0, 0.368, 0.411, 0.302, box);
  else
    item(
      chest,
      coat,
      0,
      0.22,
      0,
      0.5,
      0.46,
      0.412,
      turnProfile(design.profile),
    );
  item(chest, dark, 0, 0.01, 0, 0.379, 0.058, 0.31, box);
  item(chest, gold, 0, 0.02, 0.31, 0.075, 0.057, 0.019, box);
  item(chest, gold, 0, 0.53, 0, 0.34, 0.088, 0.31, cylinder);
  for (let k = 0; k < 3; k++)
    item(chest, trim, 0.04, 0.15 + k * 0.121, 0.307, 0.032, 0.032, 0.018);
  item(
    head,
    mum ? 0x40212c : frame,
    0,
    0,
    -0.06,
    0.617,
    0.547,
    0.459,
    custom && !mum ? box : sphere,
  );
  if (!mum) item(head, dark, 0, -0.026, 0.181, 0.57, 0.459, 0.276, box);
  item(head, face, 0, -0.036, 0.213, 0.539, 0.45, 0.276, mum ? sphere : box);
  const mouth = item(head, 0x351522, 0, -0.211, 0.497, 0.062, 0.014, 0.012);
  for (const d of [-1, 1]) {
    const eye = group(head, d * 0.222, 0.006, mum ? 0.457 : 0.49);
    item(eye, 0x401b26, 0, 0, -0.006, 0.135, 0.161, 0.035);
    item(eye, 0xffefcc, 0, 0, 0.004, 0.121, 0.147, 0.038);
    const pupil = group(eye, 0, 0, 0.035);
    item(pupil, broken ? 0xaa280a : 0x19505a, 0, 0, 0, 0.097, 0.122, 0.028);
    item(pupil, 0x090e19, 0, 0.012, 0.014, 0.077, 0.094, 0.027);
    item(
      pupil,
      0xfffbda,
      -0.029,
      0.058,
      0.046,
      0.028,
      0.028,
      0.011,
      sphere,
      false,
    );
    item(
      pupil,
      0x76dcff,
      0.035,
      -0.031,
      0.04,
      0.011,
      0.011,
      0.008,
      sphere,
      false,
    );
    const brow = item(
      head,
      0x4c2322,
      0.228 * d,
      0.206,
      0.496,
      0.119,
      0.024,
      0.019,
    );
    item(
      head,
      0xad5337,
      d * 0.357,
      -0.133,
      mum ? 0.407 : 0.485,
      0.055,
      0.022,
      0.009,
    );
    if (custom && !mum) {
      item(head, dark, 0.612 * d, 0, 0, 0.138, 0.209, 0.187);
      item(head, gold, 0.68 * d, 0, 0, 0.086, 0.143, 0.151);
      for (const y of [-0.316, 0.255]) {
        item(head, gold, 0.442 * d, y, 0.46, 0.03, 0.031, 0.018);
        item(head, dark, 0.442 * d, y, 0.481, 0.02, 0.005, 0.004).rotation.z =
          d * 0.54;
      }
    }
    const arm = group(chest, 0.386 * d, 0.415, 0);
    item(arm, coat, 0, -0.136, 0, 0.115, 0.228, 0.125);
    item(arm, gold, 0, -0.284, 0, 0.123, 0.052, 0.132, cylinder);
    const elbow = group(arm, 0, -0.316, 0);
    item(elbow, dark, 0, -0.102, 0, 0.077, 0.161, 0.08);
    item(elbow, frame, 0, -0.27, 0, 0.127, 0.132, 0.113);
    item(elbow, frame, -d * 0.101, -0.239, 0.04, 0.06, 0.083, 0.059);
    const leg = group(root, 0.175 * d, 0.431, 0);
    const shin = item(leg, dark, 0, -0.13, 0, 0.106, 0.181, 0.098);
    const shoe = item(leg, 0x391d27, 0, -0.33, 0.052, 0.169, 0.109, 0.204, box);
    joints.push({ d, eye, pupil, brow, arm, elbow, leg, shin, shoe });
  }
  if (custom && !mum) {
    const cap = group(head, -0.064, 0.506, 0.007);
    cap.rotation.z = broken ? 0.37 : 0.13;
    item(cap, 0x291424, 0, -0.027, 0.14, 0.463, 0.049, 0.43);
    item(cap, coat, 0, 0.072, 0, 0.408, 0.158, 0.361, cylinder);
    for (const y of [0.019, 0.189])
      item(cap, gold, 0, y, 0, 0.419, 0.024, 0.37, cylinder);
    item(cap, gold, 0, 0.116, 0.368, 0.081, 0.081, 0.025);
    item(cap, 0x573633, 0, 0.116, 0.392, 0.036, 0.036, 0.009, box).rotation.z =
      PI / 4;
    // Copper stitches on the repair, a jagged open seam on the earlier model.
    for (let k = 0; k < 3; k++) {
      const x = 0.267 + k * 0.043,
        y = -0.164 - k * 0.048;
      rod(
        head,
        broken ? 0x230917 : gold,
        [x, y, 0.502],
        [x + 0.045, y - 0.048, 0.502],
        0.009,
      );
      if (!broken)
        rod(
          head,
          trim,
          [x - 0.008, y - 0.042, 0.517],
          [x + 0.037, y - 0.002, 0.516],
          0.008,
        );
    }
    if (broken) {
      for (const d of [-1, 1])
        rod(
          cap,
          d < 0 ? dark : 0xcb5036,
          [0, 0.19, 0],
          [0.16 * d, 0.42, 0],
          0.014,
        );
      for (let i = 0; i < 16; i++)
        item(
          head,
          0x46252a,
          -0.39 + sin(i * 4) * 0.064,
          0.08 + cos(i * 3) * 0.23,
          0.493,
          0.01,
          0.015,
          0.006,
        );
    }
  } else if (mum) {
    for (let k = 0; k < 6; k++)
      item(
        head,
        0x512434,
        -0.42 + k * 0.15,
        0.322 + 0.05 * sin(k),
        0.25,
        0.177,
        0.143,
        0.162,
      );
    item(head, 0xb96748, 0, -0.09, 0.495, 0.061, 0.055, 0.053);
    item(head, 0x40212c, 0, 0.33, -0.074, 0.69, 0.41, 0.53);
    item(head, 0x40212c, -0.24, 0.68, -0.24, 0.36, 0.33, 0.33);
    for (const d of [-1, 1]) {
      item(head, gold, d * 0.222, 0, 0.548, 0.181, 0.193, 0.181, ring);
      item(head, 0x492131, d * 0.556, 0.1, 0.109, 0.116, 0.355, 0.16);
      item(head, trim, d * 0.574, -0.221, 0.146, 0.048, 0.09, 0.05);
    }
    rod(head, gold, [-0.045, 0, 0.55], [0.045, 0, 0.55], 0.014);
  } else {
    for (const part of design.details) {
      const size = { tiny: 0.073, medium: 0.137, large: 0.204 }[part.size];
      const [parent, x, y, z] = {
        crown: [head, 0, 0.59, 0],
        ear: [head, 0.585, 0.305, 0],
        back: [chest, 0.4, 0.35, -0.22],
        cheek: [head, 0.4, -0.199, 0.48],
        chest: [chest, 0.17, 0.32, 0.318],
        shoulder: [chest, 0.39, 0.514, 0],
        foot: [root, 0.18, 0.14, 0.19],
        antenna: [head, 0.23, 0.76, 0],
      }[part.attach];
      for (const d of x ? [1, -1] : [1]) {
        if (part.attach === "antenna")
          rod(parent, frame, [0, 0.48, 0], [x * d, y, 0], 0.022);
        const r = part.attach === "cheek" ? size * 0.29 : size;
        item(
          parent,
          colors[part.color],
          x * d,
          y,
          z,
          r,
          r * (1 + signature(part.detail)),
          r,
          shapes[part.form],
        ).rotation.z = -d * 0.23;
      }
    }
  }
  return { root, chest, head, joints, mouth };
}
function perform(
  rig,
  t,
  u,
  {
    x = 0,
    y = 0,
    z = 0,
    scale = 1,
    yaw = 0,
    tilt = 0,
    look = 0,
    travel = 0,
    lift = 0,
    tapping = 0,
    fear = 0,
    speech = 0,
  },
) {
  const { root, chest, head, joints, mouth } = rig;
  const walk = travel > 0;
  const step = stride(travel, 1).weight;
  const shift = walk ? 0.068 * step : 0.026 * sin(t * 2.3) + 0.032 * look;
  const breathe = 0.014 * sin(t * 3.1);
  const flinch = fear * Math.exp(-((u - 0.22) ** 2) / 0.004);
  const blink = Math.min(1, 0.045 + Math.abs(((t + 0.3) % 3.48) - 0.21) * 10);

  root.visible = true;
  root.position.set(x, y, z);
  root.scale.setScalar(scale);
  root.rotation.y = yaw;
  chest.position.set(
    shift,
    0.49 + breathe + (walk ? 0.052 * step * step : 0) - 0.08 * flinch,
    -flinch * 0.075,
  );
  chest.rotation.set(
    (walk ? 0.105 : 0.04 * lift) - 0.16 * flinch,
    walk ? 0.13 * step : look * 0.32,
    -shift * 0.8 + 0.037 * sin(t * 1.9),
  );

  head.rotation.set(
    tilt + 0.041 * cos(3 * t) + 0.1 * speech - 0.13 * flinch,
    look + 0.068 * sin(2.3 * t - 0.52),
    0.062 * sin(t * 2) + fear * 0.079 + step * 0.025,
  );
  mouth.scale.y = 0.012 + 0.053 * speech + fear * 0.032;
  for (const { d, eye, pupil, brow, arm, elbow, leg, shin, shoe } of joints) {
    eye.scale.y = blink * (1 + 0.09 * fear);
    pupil.position.x = 0.023 * Math.tanh(look * 8 + 0.68 * sin(t * 3));
    pupil.position.y = -0.019 * Math.sin(tilt * 4);
    brow.rotation.z = -d * (0.125 + 0.45 * fear + 0.11 * sin(2 * t));
    brow.position.y = 0.209 + 0.044 * fear;
    arm.rotation.x = walk
      ? d * 0.79 * cos((travel * 2 * PI) / 0.72)
      : -0.15 - lift * 1.07 + 0.08 * sin(3 * t + d) - flinch * 0.41;
    elbow.rotation.z = 0;
    arm.rotation.z = d * (0.24 + 0.1 * sin(2 * t) - lift * 0.68);
    elbow.rotation.x = -0.19 - lift * 0.63;
    if (d === 1 && tapping) {
      arm.rotation.x = -1.08 - 0.16 * tapping;
      arm.rotation.z = -0.36;
      elbow.rotation.x = -1.68 - 0.44 * tapping;
      elbow.rotation.z = -0.82;
    }
    const foot = stride(travel, d);
    shoe.position.set(
      0,
      -0.322 + (walk ? foot.height : 0),
      0.052 + (walk ? foot.offset : 0),
    );
    shoe.rotation.x = walk ? foot.pitch : 0;
    shin.position.copy(shoe.position).multiplyScalar(0.5);
    shin.scale.y = shoe.position.length() * 0.56;
    shin.quaternion.setFromUnitVectors(
      new T.Vector3(0, -1, 0),
      shoe.position.clone().normalize(),
    );
  }
}
function setBuilder(scene, design) {
  const stage = group(scene);
  const h = signature(design.place + design.landmark);
  const floor = item(
    stage,
    colors[design.ground],
    0,
    -0.083,
    -2,
    22,
    0.076,
    24,
    box,
  );
  const material = colors[design.material];
  const profile = turnProfile(design.profile);
  for (const d of [-1, 1]) {
    for (let i = 0; i < 8; i++) {
      const height = 0.83 + 2.43 * signature(design.place + i);
      item(
        stage,
        material,
        d * (2.18 + 0.7 * h),
        height,
        -1.2 - i * 2,
        0.55,
        height,
        0.69,
        profile,
      );
      item(
        stage,
        0xffc169,
        d * (2.18 + 0.7 * h),
        height * 2,
        -1.2 - i * 2,
        0.12,
        0.12,
        0.12,
        sphere,
        false,
      );
    }
  }
  const celestial = item(
    stage,
    0xffefcc,
    0,
    4.26,
    -9,
    0.97,
    0.97,
    0.97,
    sphere,
    false,
  );
  celestial.material.fog = false;
  for (let j = 0; j < 32; j++) {
    item(
      stage,
      0xffdf8c,
      7 * sin(j * 8),
      4 + 3 * cos(j),
      -10,
      0.021,
      0.021,
      0.021,
      sphere,
      false,
    ).material.fog = false;
  }

  // A clear aisle, varied skyline and a focal landmark from the model's geometry.
  for (let i = 0; i < 42; i++) {
    const side = i % 2 ? 1 : -1,
      depth = -i * 0.34;
    const height = 0.45 + 2.9 * signature(design.landmark + i);
    const x = side * (2.36 + 1.34 * signature(design.place + i));
    const pillar = item(
      stage,
      material,
      x,
      height * 0.58,
      depth,
      0.31 + 0.41 * h,
      height,
      0.48,
      shapes[design.shape],
    );
    pillar.rotation.z = side * (h - 0.5) * 0.5;
    item(
      stage,
      0xffde85,
      x,
      height * 1.57,
      depth,
      0.084,
      0.084,
      0.084,
      sphere,
      false,
    );
  }
  for (let i = 0; i < 9; i++) {
    const a = (i * 2 * PI) / 9;
    const m = item(
      stage,
      material,
      2.5 * cos(a),
      3 + 2.5 * sin(a),
      -7,
      0.42,
      0.72 + h,
      0.42,
      shapes[design.shape],
    );
    m.rotation.z = a;
  }
  return stage;
}
window.setup = async (shots, fps) => {
  const film = shots[0].art === "lift",
    design = shots[0].design;
  const scene = new T.Scene(),
    camera = new T.PerspectiveCamera(41, 9 / 16, 0.05, 55);
  const renderer = new T.WebGLRenderer({
    alpha: true,
    antialias: true,
    preserveDrawingBuffer: true,
  });
  renderer.setSize(540, 960);
  const output = document.createElement("canvas");
  output.width = 540;
  output.height = 960;
  const ctx = output.getContext("2d");
  const plates = {};
  if (film)
    for (const [name, url] of Object.entries({ lobby, hall, lift })) {
      const img = new Image();
      img.src = url;
      await img.decode();
      const c = document.createElement("canvas");
      c.width = 540;
      c.height = 960;
      const b = c.getContext("2d");
      b.filter = "blur(1.8px) brightness(.8)";
      b.drawImage(img, -5, -5, 550, 970);
      plates[name] = c;
    }
  const stages = film
    ? {}
    : Object.fromEntries(
        ["A", "B", "C"].map((k) => [k, setBuilder(scene, design[k])]),
      );
  const a = puppet(scene, design.lead, film ? "keeper" : null),
    b = puppet(scene, design.second, film ? "lost" : null);
  const mum = film ? puppet(scene, {}, "maker") : null;
  const amb = new T.HemisphereLight(0xffeadc, 0x71445d, 1.25);
  const lamp = new T.PointLight(0xffb35c, 12, 8),
    rim = new T.DirectionalLight(0x8ffbff, 3.7);
  rim.position.set(-4, 4, -4);
  scene.add(lamp, rim, amb);
  const door = group(scene);
  for (const d of [-1, 1]) {
    const panel = group(door);
    item(panel, 0x44202a, 0, 0, 0, 1.29, 3, 0.05, box);
    for (let j = 0; j < 5; j++)
      item(panel, gold, d * (-1.25 + j * 0.19), 0, 0.064, 0.013, 3, 0.018, box);
    item(panel, 0x292435, 0, 0, 0.063, 0.46, 0.62, 0.03, box).rotation.z =
      PI * 0.25;
    item(panel, gold, 0, 0, 0.11, 0.29, 0.29, 0.036, ring);
  }
  const buttons = group(scene, 1.056, 1.29, 0.44);
  buttons.rotation.y = -0.97;
  item(buttons, 0x5a2221, 0, 0, 0, 0.215, 1.32, 0.095, box);
  for (let j = 0; j < 7; j++) {
    item(buttons, gold, 0, j * 0.3 - 0.9, 0.085, 0.117, 0.117, 0.065);
    item(
      buttons,
      j === 3 ? 0xffcf58 : dark,
      0,
      j * 0.3 - 0.9,
      0.13,
      0.081,
      0.081,
      0.041,
      sphere,
      j !== 3,
    );
  }
  const dial = group(scene, 0, 2.51, -0.41);
  item(dial, 0x28111d, 0, 0, 0, 0.77, 0.322, 0.08, box);
  for (let i = 0; i < 7; i++)
    item(
      dial,
      trim,
      0.188 * (i - 3),
      0.08 - 0.014 * (i - 3) ** 2,
      0.081,
      0.018,
      0.048,
      0.018,
    );
  const needle = group(dial, 0, -0.18, 0.11);
  item(needle, 0xff591b, 0, 0.166, 0, 0.019, 0.193, 0.022, box, false);
  const vignette = ctx.createRadialGradient(270, 414, 94, 270, 466, 580);
  vignette.addColorStop(0, "transparent");
  vignette.addColorStop(1, "rgba(5,2,16,.8)");
  const shade = ctx.createRadialGradient(0, 0, 0, 0, 0, 1);
  shade.addColorStop(0, "#130512bf");
  shade.addColorStop(1, "#15082100");
  window.draw = (n) => {
    const i = shots.findIndex((s) => s.end > n),
      s = shots[i],
      f = n - s.start,
      t = n / fps,
      h = f / fps,
      p = f / (s.end - s.start);
    const u = interpolate(p, [0, 1], [0, 1], {
        easing: Easing.inOut(Easing.sin),
      }),
      speak = s.voice[f],
      beat = s.direction;
    for (const r of [a, b, mum]) if (r) r.root.visible = false;
    door.visible = dial.visible = false;
    buttons.visible = film && i === 0;
    let distance = 4.35 - u * 0.48,
      focus = 1.21,
      cx = 0.27 * (u - 0.5),
      cy = 1.18;
    const set = film
      ? [
          "lobby",
          "lift",
          "lobby",
          "lift",
          "hall",
          "hall",
          "hall",
          "hall",
          "lift",
          "lobby",
          "lift",
        ][i]
      : beat.place;
    lamp.position.set(1.44, 2.3, 1.82);
    lamp.color.setHex(set === "hall" ? 0xff633c : 0xffbd79);
    lamp.intensity = set === "hall" ? 6 + sin(14 * t) * 0.5 : 10;
    rim.color.setHex(set === "hall" ? 0xff2a32 : 0x87ddff);
    if (film) {
      ctx.drawImage(plates[set], 0, 0);
      const taps = 0.04 + tap((h % 1.76) / 1.76);
      switch (i) {
        case 0:
          distance = 6.55 - 0.41 * u;
          perform(mum, t, u, {
            x: -0.51,
            z: -0.22,
            yaw: 0.52,
            tilt: 0.25,
            lift: 0.45,
            scale: 1.09,
          });
          perform(a, t, u, {
            x: 0.42,
            scale: 0.74,
            yaw: -0.4 + 1.52 * u,
            lift: smooth(u * 2),
            tilt: -0.26,
            y: 0.21 * Math.max(0, 1 - ((p - 0.7) / 0.14) ** 2),
          });
          break;
        case 1:
          distance = 5.81 - 0.46 * u;
          perform(mum, t, u, {
            x: -0.568,
            z: -0.21,
            scale: 0.94,
            yaw: 0.82,
            lift: 0.61 + 0.26 * taps,
            tilt: 0.21,
          });
          perform(a, t, u, {
            x: 0.45,
            scale: 0.72,
            yaw: -0.68,
            tilt: -0.26,
            look: -0.12,
            tapping: h > 2.8 ? taps : 0,
            fear: 1 - u,
          });
          break;
        case 2:
          perform(a, t, u, {
            x: 0.03,
            yaw: -0.56 + 0.82 * smooth((p - 0.29) / 0.37),
            tilt: 0.36 - 0.42 * u,
            look: -0.39 + 0.64 * u,
            fear: 0.62,
            lift: 0.55 * (1 - u),
          });
          lamp.intensity = 2 + 10 * smooth(3 * u);
          distance = 5.7 - 2.23 * u;
          break;
        case 3:
          dial.visible = true;
          needle.rotation.z = -1.14 + 2.37 * u;
          perform(a, t, u, {
            tilt: -0.42,
            look: 0.19 * sin(6 * t),
            fear: u,
            tapping: taps,
          });
          focus = 1.46;
          distance = 5.14;
          cy = 0.63;
          lamp.intensity = 9 - 6 * u;
          camera.rotation.z = 0.04 * u;
          break;
        case 4:
          door.visible = p < 0.68;
          door.children.forEach(
            (o, j) =>
              (o.position.x = (j ? 1 : -1) * (1.29 + 2 * smooth(p * 1.55))),
          );
          door.position.set(0, 1.24, -1.1);
          perform(a, t, u, {
            yaw: PI + 0.15 * sin(t),
            scale: 0.82,
            z: 0.73 - 2.12 * smooth((p - 0.34) / 0.66),
            travel: (2.12 * smooth((p - 0.34) / 0.66)) / 0.82,
            tilt: -0.15,
          });
          break;
        case 5:
          perform(b, t, u, {
            z: -3 + 3 * u,
            travel: 3 * u,
            tilt: 0.51 - 0.61 * u,
            look: 0.14,
            fear: 0.69,
          });
          distance = 4.4 - 1.6 * u;
          focus = 1.43;
          break;
        case 6:
          distance = 6.56 - 0.41 * u;
          perform(a, t, u, {
            x: -0.71 + 0.04 * u,
            yaw: 0.94,
            look: 0.08,
            lift: u,
            fear: 0.75,
          });
          perform(b, t, u, { x: 0.71, yaw: -0.72, tapping: taps, tilt: 0.14 });
          break;
        case 7:
          perform(b, t, u, {
            yaw: -0.26,
            tilt: 0.06,
            look: 0.23 - u * 0.32,
            fear: 0.85,
          });
          distance = 3.38 - 1.12 * u;
          focus = 1.49;
          cx = 0.43;
          cy = 1.57;
          lamp.position.set(1.1, 1.45, 1.48);
          lamp.intensity = 2.8;
          break;
        case 8:
          distance = 5.9;
          perform(a, t, u, { x: -0.65, yaw: 1, lift: 0.45 });
          perform(b, t, u, { x: 0.65, travel: 3.03 * u, z: -2.7 + 3.03 * u });
          break;
        case 9:
          distance = 6.18 - 0.69 * u;
          perform(mum, t, u, {
            x: -0.5 + 0.19 * u,
            z: -0.29,
            yaw: 0.67,
            tilt: 0.21 + 0.22 * u,
            lift: 0.25 + 0.69 * u,
            speech: speak,
          });
          perform(b, t, u, {
            x: 0.52 - 0.26 * u,
            yaw: -0.91,
            tilt: -0.23,
            scale: 0.77,
            z: 0.54,
            lift: u * 0.69,
          });
          break;
        case 10:
          distance = 3.73;
          focus = 1.46;
          perform(a, t, u, {
            fear: 0.98,
            tilt: 0.07 + 0.19 * u,
            tapping: taps,
          });
          door.visible = true;
          door.position.set(0, 1.41, 1.24);
          door.children.forEach(
            (o, j) =>
              (o.position.x =
                (j ? 1 : -1) * (1.29 + 1.04 * (1 - smooth((p - 0.12) * 1.46)))),
          );
          lamp.intensity = 9 * (1 - u);
          break;
      }
    } else {
      for (const [k, node] of Object.entries(stages)) node.visible = k === set;
      const sky = colors[design[set].sky];
      scene.background = new T.Color(sky).multiplyScalar(0.34);
      scene.fog = new T.FogExp2(scene.background, 0.094);
      stages[set].position.z = beat.motion === "run" ? 3 * u : 0;
      lamp.color.setHex(beat.feeling === "fear" ? 0xff6140 : 0xffc789);
      const both = beat.actor === "both";
      distance = both ? 7.4 - 0.46 * u : 4.7 - 0.88 * u;
      const approach = beat.motion === "approach",
        recoil = beat.motion === "recoil",
        turn = beat.motion === "turn";
      const advance = approach ? 2.16 * u : beat.motion === "run" ? 3 * u : 0;
      const surprise = smooth((p - 0.23) / 0.18);
      const reach =
        smooth((p - 0.18) / 0.33) - 0.76 * smooth((p - 0.72) / 0.27);
      cx = 0.52 * sin(PI * (p - 0.5));
      cy = 1.04 + 0.4 * sin(u * PI);

      for (const [who, r, d] of [
        ["lead", a, -1],
        ["second", b, 1],
      ]) {
        if (!both && beat.actor !== who) continue;
        const respond = who === "lead" ? reach : smooth((p - 0.39) / 0.36);
        perform(r, t, u, {
          x: both ? d * (0.82 - 0.08 * respond) : 0.16 * sin(PI * p),
          travel: advance,
          z: approach ? advance - 2.16 : recoil ? -0.74 * surprise : 0,
          yaw:
            (both ? -d * 0.52 : 0) +
            (turn
              ? 1.41 * smooth((p - 0.25) / 0.48) - 0.66
              : 0.08 * sin(t * 1.9)),
          look: turn ? 0.47 * Math.sin(PI * 2 * p) : -0.26 * d * sin(t * 1.74),
          lift:
            beat.motion === "reach"
              ? respond
              : recoil
                ? 0.72 * surprise
                : beat.motion === "listen"
                  ? 0.37 * reach
                  : 0,
          speech: !both || d === (p < 0.6 ? -1 : 1) ? speak : 0,
          fear: recoil ? 0.93 : 0.17,
          tilt: recoil ? -0.28 * surprise : 0.11 * sin(2 * PI * p),
        });
      }
    }
    camera.position.set(cx, cy, distance);
    camera.lookAt(0, focus, 0);
    if (set === "hall") camera.rotation.z = 0.047 * sin(0.84 * t);
    camera.updateMatrixWorld();
    if (film)
      for (const r of [a, b, mum])
        if (r.root.visible) {
          const v = r.root.position.clone().project(camera);
          ctx.save();
          ctx.translate((v.x + 1) * 270, (1 - v.y) * 480);
          ctx.scale(172 * r.root.scale.x, 31);
          ctx.fillStyle = shade;
          ctx.fillRect(-1, -1, 2, 2);
          ctx.restore();
        }
    renderer.render(scene, camera);
    ctx.drawImage(renderer.domElement, 0, 0);
    for (let j = 0; j < 66; j++) {
      ctx.globalAlpha = 0.2 + 0.19 * sin(j + t);
      ctx.fillStyle = "#ffda94";
      ctx.fillRect(
        (j * 71 + 10 * cos(t + j)) % 540,
        960 - ((j * 13 + t * ((j % 6) + 4)) % 960),
        1 + (j % 3),
        1 + (j % 3),
      );
    }
    ctx.globalAlpha = 1;
    ctx.fillStyle = vignette;
    ctx.fillRect(0, 0, 540, 960);
    return output.toDataURL("image/jpeg", 0.95).split(",")[1];
  };
};
