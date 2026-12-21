// Distance-based contact cycle. During stance the foot travels backwards at
// exactly the rate the body advances. The returning shoe clears the floor.
export function stride(distance, side) {
  const length = 0.72;
  const phase = (((distance / length + (side > 0 ? 0.5 : 0)) % 1) + 1) % 1;
  const swing = Math.max(0, phase * 2 - 1);
  return {
    offset: length * (0.25 - phase + swing * swing * (3 - 2 * swing)),
    height: 0.138 * Math.sin(Math.PI * swing) ** 2,
    pitch: 0.32 * Math.sin(2 * Math.PI * swing),
    weight: Math.sin(2 * Math.PI * phase),
  };
}
