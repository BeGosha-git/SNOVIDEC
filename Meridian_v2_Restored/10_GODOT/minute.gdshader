shader_type spatial;
render_mode cull_disabled;
uniform bool held = false;
uniform float frozen_phase = 0.0;
uniform float phase_seconds = 0.0;
void fragment() {
	float phase = held ? frozen_phase : phase_seconds;
	float band = 0.5 + 0.5 * cos(UV.y * 44.0 - phase * 2.4);
	ALBEDO = mix(vec3(0.12,0.32,0.29), vec3(0.59,0.79,0.65), band * 0.52);
	ROUGHNESS = 0.18;
	METALLIC = 0.28;
}
