import test from "node:test";
import assert from "node:assert/strict";
import { stride } from "./motion.mjs";

test("a planted foot stays in place while the hip advances", () => {
  for (const side of [-1, 1]) {
    const start = side < 0 ? 0 : 0.36;
    const contact = start + stride(start, side).offset;
    for (let i = 0; i <= 36; i++) {
      const travel = start + i / 100;
      const pose = stride(travel, side);
      assert.ok(Math.abs(travel + pose.offset - contact) < 1e-9);
      assert.ok(Math.abs(pose.height) < 1e-9);
      assert.ok(Math.abs(pose.pitch) < 1e-9);
    }
  }
});

test("feet alternate and clear the floor without jumps", () => {
  for (let i = 1; i < 720; i++) {
    const t = i / 1000;
    const left = stride(t, -1),
      right = stride(t, 1);
    assert.ok(Math.min(left.height, right.height) < 1e-9);
    assert.ok(Math.abs(left.offset - stride(t - 0.001, -1).offset) < 0.003);
    assert.ok(Math.abs(left.height - stride(t - 0.001, -1).height) < 0.002);
  }
  assert.ok(stride(0.18, 1).height > 0.12);
  assert.ok(stride(0.54, -1).height > 0.12);
});
