shader_type spatial;
uniform float phase_seconds = 0.0;
void fragment() {
	float head = fract(phase_seconds / 96.0);
	float stroke = exp(-10.0 * abs(fract(UV.y - head + 0.5)-0.5));
	ALBEDO = mix(vec3(0.20,0.10,0.042),vec3(0.54,0.30,0.105),stroke);
	METALLIC = 0.59;
	ROUGHNESS = 0.43;
}
