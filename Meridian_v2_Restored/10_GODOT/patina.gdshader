shader_type spatial;
render_mode cull_disabled, diffuse_burley, specular_schlick_ggx;
varying vec3 world_pos;
uniform float surface_scale = 1.0;
uniform bool paving = false;
void vertex() { world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }
float hash21(vec2 p) {
	vec3 v = fract(vec3(p.xyx) * vec3(0.1031,0.1013,0.1073));
	v += dot(v, v.yzx + 33.33);
	return fract((v.x+v.y)*v.z);
}
float noise21(vec2 p) {
	vec2 c = floor(p); vec2 f = fract(p); f = f*f*(3.0-2.0*f);
	return mix(mix(hash21(c),hash21(c+vec2(1.0,0.0)),f.x),mix(hash21(c+vec2(0.0,1.0)),hash21(c+vec2(1.0,1.0)),f.x),f.y);
}
void fragment() {
	vec2 p = vec2(world_pos.x + 0.51*world_pos.y, world_pos.z + 0.79*world_pos.y) * surface_scale;
	float damp = noise21(p * 0.32);
	float grit = noise21(p * 9.5);
	ALBEDO = COLOR.rgb * mix(0.70,1.12,damp) * mix(0.92,1.04,grit);
	ROUGHNESS = mix(0.46,0.94,damp);
	if (paving) {
		vec2 block = world_pos.xz / vec2(0.26,0.18);
		block.x += 0.5 * mod(floor(block.y),2.0);
		vec2 edge = abs(fract(block)-0.5);
		float joint = smoothstep(0.38,0.49,max(edge.x,edge.y));
		float detail = 1.0 - smoothstep(0.22,0.65,max(fwidth(block.x),fwidth(block.y)));
		ALBEDO *= mix(1.0,mix(0.88+0.22*hash21(floor(block)),0.53,joint),detail);
	}
}
