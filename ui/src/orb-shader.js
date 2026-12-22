// One fullscreen pass that draws the voice orb. All motion loops seamlessly on u_phase.
export const VERTEX_SHADER = `#version 300 es
void main() {
	// Fullscreen triangle from gl_VertexID; no vertex buffers needed.
	vec2 pos = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2));
	gl_Position = vec4(pos * 2.0 - 1.0, 0.0, 1.0);
}
`;

export const FRAGMENT_SHADER = `#version 300 es
precision highp float;

uniform vec2 u_resolution;
uniform float u_phase; // loop phase in [0,1)

uniform vec3 u_colors[4];
uniform int u_colorCount;

uniform float u_blobSize;
uniform float u_motion;
uniform float u_turbulence;
uniform float u_wobble;
uniform float u_swirl;

uniform float u_colorBalance;
uniform float u_paletteShift;
uniform float u_hueRipple;
uniform float u_contrast;
uniform float u_colorSeparation;
uniform float u_paintEdge;

uniform float u_rimLight;
uniform float u_specular;
uniform float u_innerLight;
uniform float u_shading;
uniform float u_curvature;
uniform float u_fishEye;
uniform vec2 u_lightDir;

uniform float u_iridescence;
uniform float u_dispersion;
uniform float u_grain;

uniform float u_edgeSoftness;
uniform float u_glow;

uniform float u_audio; // smoothed voice level x reactivity, [0,1]
uniform float u_audioOnset; // syllable/consonant attack impulse, [0,1]
uniform float u_audioPitch; // intonation vs the voice's baseline, [-1,1]
uniform float u_audioBright; // spectral brightness, [0,1] (effects gated by u_audio)
uniform float u_audioMomentum; // stirring energy that outlasts speech by ~2s, [0,1]
uniform float u_patternSeed; // reshapes the swirl choreography, [0,1]
// Unlooped seconds for speech-band motion. Only audio-scaled terms may read
// this: they are zero in silence, so the idle loop's seam stays perfect.
uniform float u_time;

out vec4 fragColor;

const float TAU = 6.28318530718;

// Deterministic per-seed constant in [0,1). Everything derived from it is
// constant over time, so the seamless loop is untouched.
float prand(float k) {
	return fract(sin((u_patternSeed * 91.7 + k) * 12.9898) * 43758.5453);
}

// Hue rotation around the gray axis (Rodrigues rotation).
vec3 hueRotate(vec3 color, float angle) {
	const vec3 k = vec3(0.57735026919);
	float c = cos(angle);
	float s = sin(angle);
	return color * c + cross(k, color) * s + k * dot(k, color) * (1.0 - c);
}

float hash12(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

// Lissajous path per blob. The pattern seed picks each blob's integer orbit
// frequencies (loop-safe), phase offsets, amplitude, and path rotation, so no
// two seeds share the same choreography of mixture.
vec2 blobCenter(int i, float ph) {
	float fi = float(i);
	vec2 freq = 1.0 + floor(vec2(prand(fi + 1.0), prand(fi + 5.0)) * 3.0);
	float a1 = prand(fi + 9.0) * TAU;
	float a2 = prand(fi + 13.0) * TAU;
	float amp = 0.35 * u_motion * (0.75 + 0.5 * prand(fi + 17.0));
	vec2 c = amp * vec2(sin(ph * freq.x + a1), cos(ph * freq.y + a2));
	float rot = prand(fi + 23.0) * TAU;
	float cr = cos(rot);
	float sr = sin(rot);
	return vec2(c.x * cr - c.y * sr, c.x * sr + c.y * cr);
}

// Weighted palette color of the blob field at q, tuned for a watercolor
// read: separation sharpens how blobs compete so each color holds its region
// (blending confined to a boundary band); mixing runs in a linear-ish space
// so boundary mixes stay luminous instead of muddy; and where two colors
// contest, the paint edge darkens and saturates the mix like pigment pooling
// at a wet watercolor boundary.
vec3 blobColor(vec2 q, float ph) {
	float s = 0.16 * u_blobSize;
	float s2 = s * s;
	float bias = (u_colorBalance - 0.5) * 2.0;
	float sharpen = 1.0 + 5.0 * u_colorSeparation;
	float totalW = 1e-4;
	float maxW = 0.0;
	vec3 colorSq = vec3(0.0);
	for (int i = 0; i < 4; i++) {
		if (i >= u_colorCount) break;
		// Palette shift cycles each stop toward the next; 0 and 1 are identity.
		int j = i + 1 >= u_colorCount ? 0 : i + 1;
		vec3 stopColor = mix(u_colors[i], u_colors[j], u_paletteShift);
		vec2 c = blobCenter(i, ph);
		vec2 d = q - c;
		float w = pow(s2 / (dot(d, d) + s2), sharpen);
		// Color balance biases weights toward the first (bias<0) or last (bias>0) colors.
		float pos = u_colorCount > 1 ? float(i) / float(u_colorCount - 1) : 0.5;
		w *= exp(bias * (pos - 0.5) * 3.0);
		colorSq += w * stopColor * stopColor;
		totalW += w;
		maxW = max(maxW, w);
	}
	vec3 mixed = sqrt(colorSq / totalW);

	// Contested boundary: 0 where one color owns the pixel, 1 where weights tie.
	// Syllable onsets flash the pigment seams — speech reads as discrete
	// drops hitting the paint, not just a swell.
	float n = float(max(u_colorCount, 2));
	float contested = clamp((1.0 - maxW / totalW) * n / (n - 1.0), 0.0, 1.0);
	float edge = min(
		smoothstep(0.35, 0.85, contested) * u_paintEdge * (1.0 + 1.4 * u_audioOnset),
		1.0);
	// Pigment pooling: darker and more saturated where colors meet.
	mixed *= 1.0 - 0.3 * edge;
	vec3 gray = vec3(dot(mixed, vec3(0.3333)));
	return clamp(mix(gray, mixed, 1.0 + 0.7 * edge), 0.0, 1.0);
}

void main() {
	vec2 p = (2.0 * gl_FragCoord.xy - u_resolution) / min(u_resolution.x, u_resolution.y);
	p /= 0.82; // orb radius 1 with room for glow

	// The orb does NOT change size while speaking. Inflating the disc with the
	// output level moved the silhouette, which reads as the control growing
	// rather than the voice speaking — and in a list it shoves the row's
	// baseline around. Everything that pulse was carrying now happens inside a
	// fixed circle: harder slosh, harder agitation, and a ring travelling out
	// from the centre on each syllable (see u_audioOnset below).

	float ph = TAU * u_phase;
	float th = atan(p.y, p.x);

	// The silhouette is a perfect circle: r is the undeformed radius and is the
	// only thing the edge, normal, and glow read.
	float r = length(p);
	float rr = r * r;

	// Wobble sloshes the *interior* field instead of the outline; audio adds
	// extra slosh so speech visibly stirs the orb, and each onset kicks it.
	// Harmonic phases come from the pattern seed so the slosh differs per orb.
	float wobAmp = 0.16 * u_wobble + 0.27 * u_audio + 0.15 * u_audioOnset;
	float deform = 0.5 * sin(th * 3.0 + ph * 2.0 + prand(31.0) * TAU)
		+ 0.3 * sin(th * 5.0 - ph * 3.0 + prand(37.0) * TAU)
		+ 0.2 * sin(th * 7.0 + ph * 5.0 + prand(41.0) * TAU);

	// Sphere-ish surface: curvature 0 faces the viewer flat, 1 is a full ball.
	float nz = sqrt(max(1.0 - rr, 0.0));
	vec3 normal = normalize(vec3(p * u_curvature, max(nz, 1e-3)));

	// Interior sampling coordinate: fish-eye dome distortion + wobble slosh +
	// turbulence warp.
	vec2 q = p * (1.0 - u_fishEye * 0.5 * (1.0 - min(rr, 1.0)));

	// Swirl: a global circulation of exactly one turn per loop (integer, so
	// the seam stays perfect) keeps the field from ever reading as static
	// panels, and u_swirl adds a radius-dependent oscillating churn on top —
	// strong for vibrant voices, a bare drift for quiet ones. Audio stirs it.
	float rotDir = prand(61.0) < 0.5 ? -1.0 : 1.0;
	float churn = u_swirl * 1.3
		* (1.0 - 0.6 * min(rr, 1.0))
		* (0.6 * sin(ph * 2.0 + prand(67.0) * TAU)
			+ 0.4 * sin(ph * 3.0 + prand(71.0) * TAU));
	// Speech stir runs on the fast clock — the loop clock is far too slow to
	// read during an utterance. Momentum keeps the paint turning for a couple
	// of seconds after the voice stops, like stirred liquid settling.
	float stirEnergy = max(u_audio, 0.7 * u_audioMomentum);
	float speechStir = stirEnergy * 0.45
		* (1.0 - 0.6 * min(rr, 1.0))
		* sin(u_time * 7.0 + prand(73.0) * TAU);
	float swirlAngle = rotDir * ph + churn + speechStir;
	float ca = cos(swirlAngle);
	float sa = sin(swirlAngle);
	q = vec2(q.x * ca - q.y * sa, q.x * sa + q.y * ca);

	q *= 1.0 + wobAmp * deform;

	// Speech agitation: a fast transient ripple through the interior while the
	// voice is audible (momentum sustains a softer version through pauses).
	// Frequencies sit in the speech band so the paint visibly quivers with
	// the audio instead of drifting on the loop clock.
	q += max(u_audio, 0.5 * u_audioMomentum) * 0.085 * vec2(
		sin(q.y * 6.0 + u_time * 9.0) + 0.5 * sin(q.x * 11.0 - u_time * 13.0),
		cos(q.x * 7.0 - u_time * 8.0) + 0.5 * cos(q.y * 9.0 + u_time * 11.0));

	// Syllable ripple: concentric waves running outward from the centre, gated
	// by the onset impulse so they appear on attacks and fade between them.
	// This is the replacement for the old size pulse — the same "it just spoke"
	// beat, expressed as something crossing the surface instead of the surface
	// moving. Displaces the sampling coordinate only, so the silhouette stays a
	// perfect circle. Damped toward the rim so it never disturbs the edge.
	//
	// Amplitude is in normalised radius, so it shrinks with the orb: at 0.055 it
	// came to about one pixel on a 40px player orb and was invisible by
	// arithmetic rather than by bug. 0.12 reads at 40-56px and still looks like
	// a ripple rather than a wobble at 128px.
	q += normalize(p + vec2(1e-5))
		* u_audioOnset * 0.12
		* sin(r * 7.0 - u_time * 6.0)
		* (1.0 - smoothstep(0.55, 1.0, r));

	q += u_turbulence * 0.25 * vec2(
		sin(q.y * 3.5 + ph * 2.0 + prand(43.0) * TAU)
			+ 0.5 * sin(q.x * 7.0 - ph * 3.0 + prand(47.0) * TAU),
		cos(q.x * 3.0 - ph * 2.0 + prand(53.0) * TAU)
			+ 0.5 * cos(q.y * 6.0 + ph * 4.0 + prand(59.0) * TAU));

	// Chromatic dispersion: offset the field sample per RGB channel; crisp,
	// sibilant passages shimmer harder (gated by u_audio, so silence is
	// untouched). Uniform branch: skips two of the three field evaluations
	// when dispersion is off.
	float dispersionAmt = u_dispersion * (1.0 + 0.9 * u_audioBright * u_audio);
	vec3 col;
	if (dispersionAmt > 0.001) {
		vec2 dq = (r > 1e-4 ? p / max(r, 1e-4) : vec2(1.0, 0.0))
			* dispersionAmt * 0.035 * (0.35 + rr);
		col = vec3(
			blobColor(q + dq, ph).r,
			blobColor(q, ph).g,
			blobColor(q - dq, ph).b);
	} else {
		col = blobColor(q, ph);
	}

	// Hue effects: animated ripple + fresnel iridescence + a slight lift with
	// rising intonation. (Palette shift is applied to the palette stops
	// themselves in blobColor.)
	float fresnel = pow(1.0 - nz, 2.0);
	float hue = u_hueRipple * 0.9 * sin(th * 4.0 + ph * 3.0 + r * 5.0)
		+ u_iridescence * 2.0 * fresnel
		+ 0.12 * u_audioPitch;
	col = hueRotate(col, hue);

	// Lighting.
	// Three separate cues used to say "ball": a tight specular glint, a strong
	// light/dark diffuse split, and a bright fresnel rim tracing a curved edge.
	// All three are softened here. The orb should read as a lit *disc* with an
	// off-centre bloom, so depth comes from u_innerLight below — which is placed
	// in 2D and carries voice identity — rather than from surface shading.
	vec3 lightDir = normalize(vec3(u_lightDir, 1.2));
	float diffuse = clamp(dot(normal, lightDir), 0.0, 1.0);
	// Was 0.35 + 0.65: a near-black terminator. Halved, so shading shapes the
	// disc without carving a lit side and a shadow side.
	col *= mix(1.0, 0.62 + 0.38 * diffuse, u_shading);
	vec3 halfVec = normalize(lightDir + vec3(0.0, 0.0, 1.0));
	// Was pow(...,40) * 1.2 — a glass highlight. A wide, weak lobe reads as
	// sheen on a flat surface instead of a reflection off a sphere.
	col += pow(max(dot(normal, halfVec), 0.0), 8.0) * u_specular * 0.5;
	// Rim pulled back twice: a bright outline is the strongest "this is a
	// sphere" signal at small sizes, where it becomes a ring rather than a
	// gradient. Was 0.2 — still enough to trace a lit edge on pale orbs.
	col += mix(col, vec3(1.0), 0.5) * fresnel * u_rimLight * 0.1;
	// Inner glow sits off-center toward the light position — a soft 2D bloom
	// whose placement identifies the voice, not a sphere highlight. Prosody
	// moves it: the bloom lifts with rising intonation and settles on falls.
	//
	// Falloff was 2.2, which put a tight bright blob about a third of the way
	// across the disc — the exact signature of a specular highlight on a ball,
	// and the last thing still reading as 3D. At 1.0 the same bloom spans the
	// whole disc as a directional gradient: its placement still identifies the
	// voice, but as uneven pigment rather than a light source. Whitening cut
	// from 0.45 to 0.25 for the same reason — a bloom that stays in the orb's
	// own hue reads as paint, one that blows out to white reads as reflection.
	vec2 glowCenter = 0.45 * u_lightDir + vec2(0.0, 0.22 * u_audioPitch);
	vec2 glowVec = p - glowCenter;
	float inner = u_innerLight * (1.0 + 1.4 * u_audio);
	col += mix(col, vec3(1.0), 0.25) * exp(-dot(glowVec, glowVec) * 1.0) * inner * 0.7;

	col = (col - 0.5) * u_contrast + 0.5;
	col += (hash12(gl_FragCoord.xy) - 0.5) * u_grain * 0.09
		* (1.0 + 0.8 * u_audioBright * u_audio);
	col = clamp(col, 0.0, 1.0);

	// Anti-aliased edge; edge softness widens the falloff band.
	float edgeW = max(u_edgeSoftness * 2.0, fwidth(r) * 1.2);
	float alpha = 1.0 - smoothstep(1.0 - edgeW, 1.0, r);

	// Outer halo, tinted by the palette average.
	vec3 avgColor = vec3(0.0);
	for (int i = 0; i < 4; i++) {
		if (i >= u_colorCount) break;
		avgColor += u_colors[i];
	}
	avgColor /= float(max(u_colorCount, 1));
	float glowAmt = u_glow * (1.0 + 1.2 * u_audio);
	float halo = r > 1.0
		? glowAmt * 0.8 * exp(-(r - 1.0) * (9.0 - 6.0 * u_glow))
		: 0.0;

	vec3 outColor = col * alpha + avgColor * halo * (1.0 - alpha);
	float outAlpha = alpha + halo * (1.0 - alpha);
	// Premultiplied alpha over a transparent canvas: the page background shows through.
	fragColor = vec4(outColor, clamp(outAlpha, 0.0, 1.0));
}
`;
