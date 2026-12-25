// One fullscreen triangle.
export const VERTEX_SHADER = `#version 300 es
void main() {
  vec2 pos = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2));
  gl_Position = vec4(pos * 2.0 - 1.0, 0.0, 1.0);
}
`;

/** Draws the voice orb: a disc of slowly swirling paint that a voice stirs. */
export const FRAGMENT_SHADER = `#version 300 es
precision highp float;

uniform float u_size;
uniform vec3 u_colors[3];
uniform vec2 u_lightDir;
uniform float u_patternSeed;
uniform float u_phase; // idle loop, [0, 1)
uniform float u_time; // seconds; may only drive motion that is zero in silence, or the loop would jump
uniform float u_level; // loudness, [0, 1]
uniform float u_onset; // syllable attack, [0, 1]
uniform float u_pitch; // against the voice's usual pitch, [-1, 1]
uniform float u_brightness; // [0, 1]
uniform float u_momentum; // energy that outlasts speech, [0, 1]

out vec4 fragColor;

const float TAU = 6.28318530718;

// A constant in [0, 1) that differs per agent and per k.
float seeded(float k) {
  return fract(sin((u_patternSeed * 91.7 + k) * 12.9898) * 43758.5453);
}

float noise(vec2 p) {
  vec3 p3 = fract(vec3(p.xyx) * 0.1031);
  p3 += dot(p3, p3.yzx + 33.33);
  return fract((p3.x + p3.y) * p3.z);
}

vec2 rotate(vec2 v, float angle) {
  float c = cos(angle);
  float s = sin(angle);
  return vec2(v.x * c - v.y * s, v.x * s + v.y * c);
}

vec3 rotateHue(vec3 color, float angle) {
  const vec3 gray = vec3(0.57735026919);
  float c = cos(angle);
  return color * c + cross(gray, color) * sin(angle) + gray * dot(gray, color) * (1.0 - c);
}

// Each color drifts on its own orbit. Whole-number frequencies keep the loop seamless.
vec2 blobCenter(float i, float loop) {
  vec2 frequency = 1.0 + floor(vec2(seeded(i + 1.0), seeded(i + 5.0)) * 3.0);
  vec2 offset = vec2(seeded(i + 9.0), seeded(i + 13.0)) * TAU;
  vec2 angle = loop * frequency + offset;
  float reach = 0.07 * (0.75 + 0.5 * seeded(i + 17.0));
  return rotate(reach * vec2(sin(angle.x), cos(angle.y)), seeded(i + 23.0) * TAU);
}

// Colors hold their own regions and pool darker where they meet, like watercolor.
vec3 paint(vec2 q, float loop) {
  const float blobArea = 0.331776;
  float total = 1e-4;
  float strongest = 0.0;
  vec3 colorSquared = vec3(0.0);
  for (int i = 0; i < 3; i++) {
    vec2 d = q - blobCenter(float(i), loop);
    float weight = pow(blobArea / (dot(d, d) + blobArea), 4.0);
    weight *= exp(0.576 * (1.0 - float(i))); // favors the first color
    colorSquared += weight * u_colors[i] * u_colors[i];
    total += weight;
    strongest = max(strongest, weight);
  }
  // Mixing squares keeps the blends luminous.
  vec3 mixed = sqrt(colorSquared / total);

  float contested = clamp((1.0 - strongest / total) * 1.5, 0.0, 1.0);
  float edge = min(smoothstep(0.35, 0.85, contested) * 0.35 * (1.0 + 1.4 * u_onset), 1.0);
  mixed *= 1.0 - 0.3 * edge;
  vec3 gray = vec3(dot(mixed, vec3(0.3333)));
  return clamp(mix(gray, mixed, 1.0 + 0.7 * edge), 0.0, 1.0);
}

// Where to sample the paint for a point on the disc.
vec2 stir(vec2 p, float r, float loop) {
  float inside = 1.0 - min(r * r, 1.0);
  vec2 q = p * (1.0 + 0.05 * inside);

  // One full turn per loop, plus a churn that is strongest at the center.
  float direction = seeded(61.0) < 0.5 ? -1.0 : 1.0;
  float churn = 0.65 * (0.6 * sin(loop * 2.0 + seeded(67.0) * TAU)
    + 0.4 * sin(loop * 3.0 + seeded(71.0) * TAU));
  float speechChurn = max(u_level, 0.7 * u_momentum) * 0.45 * sin(u_time * 7.0 + seeded(73.0) * TAU);
  q = rotate(q, direction * loop + (churn + speechChurn) * (0.4 + 0.6 * inside));

  // Slosh.
  float angle = atan(p.y, p.x);
  float slosh = 0.5 * sin(angle * 3.0 + loop * 2.0 + seeded(31.0) * TAU)
    + 0.3 * sin(angle * 5.0 - loop * 3.0 + seeded(37.0) * TAU)
    + 0.2 * sin(angle * 7.0 + loop * 5.0 + seeded(41.0) * TAU);
  q *= 1.0 + (0.072 + 0.27 * u_level + 0.15 * u_onset) * slosh;

  // Quiver while the voice is audible.
  q += max(u_level, 0.5 * u_momentum) * 0.085 * vec2(
    sin(q.y * 6.0 + u_time * 9.0) + 0.5 * sin(q.x * 11.0 - u_time * 13.0),
    cos(q.x * 7.0 - u_time * 8.0) + 0.5 * cos(q.y * 9.0 + u_time * 11.0));

  // A ripple running out from the center on each syllable, fading before the rim.
  q += normalize(p + vec2(1e-5)) * u_onset * 0.12 * sin(r * 7.0 - u_time * 6.0)
    * (1.0 - smoothstep(0.55, 1.0, r));

  // Turbulence.
  q += 0.15625 * vec2(
    sin(q.y * 3.5 + loop * 2.0 + seeded(43.0) * TAU)
      + 0.5 * sin(q.x * 7.0 - loop * 3.0 + seeded(47.0) * TAU),
    cos(q.x * 3.0 - loop * 2.0 + seeded(53.0) * TAU)
      + 0.5 * cos(q.y * 6.0 + loop * 4.0 + seeded(59.0) * TAU));
  return q;
}

vec3 light(vec3 color, vec2 p, float r) {
  float height = sqrt(max(1.0 - r * r, 0.0));
  vec3 normal = normalize(vec3(p * 0.05, max(height, 1e-3)));
  vec3 lightDir = normalize(vec3(u_lightDir, 1.2));
  vec3 halfway = normalize(lightDir + vec3(0.0, 0.0, 1.0));

  color *= mix(1.0, 0.62 + 0.38 * clamp(dot(normal, lightDir), 0.0, 1.0), 0.12);
  color += pow(max(dot(normal, halfway), 0.0), 8.0) * 0.025;
  color += mix(color, vec3(1.0), 0.5) * pow(1.0 - height, 2.0) * 0.0910625;
  // A soft bloom toward the light, which rises and falls with intonation.
  vec2 fromBloom = p - 0.45 * u_lightDir - vec2(0.0, 0.22 * u_pitch);
  color += mix(color, vec3(1.0), 0.25) * exp(-dot(fromBloom, fromBloom))
    * 0.113925 * (1.0 + 1.4 * u_level);
  return color;
}

void main() {
  vec2 p = (2.0 * gl_FragCoord.xy / u_size - 1.0) / 0.82;
  float r = length(p);
  float loop = TAU * u_phase;
  float sparkle = u_brightness * u_level;

  // Offsetting red and blue adds a slight color fringe.
  vec2 q = stir(p, r, loop);
  vec2 fringe = p / max(r, 1e-4) * 0.02975 * (1.0 + 0.9 * sparkle) * (0.35 + r * r);
  vec3 color = vec3(paint(q + fringe, loop).r, paint(q, loop).g, paint(q - fringe, loop).b);

  color = rotateHue(color, 0.12 * u_pitch);
  color = light(color, p, r);
  color = (color - 0.5) * 1.35 + 0.5;
  color += (noise(gl_FragCoord.xy) - 0.5) * 0.0765 * (1.0 + 0.8 * sparkle);

  float alpha = 1.0 - smoothstep(1.0 - max(0.035, fwidth(r) * 1.2), 1.0, r);
  fragColor = vec4(clamp(color, 0.0, 1.0) * alpha, alpha);
}
`;
