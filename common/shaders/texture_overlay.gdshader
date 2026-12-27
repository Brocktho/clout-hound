shader_type spatial;
render_mode cull_disabled, diffuse_burley; // the same shading as StandardMaterial3D

// Lays one texture over another wherever a mask is white: clothes, decals, dirt, team colors.
// All three textures share the model's UVs. Only the first two are needed; everything else is optional.

uniform sampler2D base_texture : source_color, filter_nearest;
// See-through pixels in the overlay show the base.
uniform sampler2D overlay_texture : source_color, filter_nearest, hint_default_transparent;
// White shows the overlay, black keeps the base, grey blends them.
uniform sampler2D overlay_mask : filter_nearest, hint_default_white;
uniform vec4 overlay_tint : source_color = vec4(1.0);
uniform float overlay_amount : hint_range(0.0, 1.0) = 1.0;
// Pixels fainter than this are cut out.
uniform float alpha_cutoff : hint_range(0.0, 1.0) = 0.5;

group_uniforms fitting;
// For sharing one overlay between models with different proportions. Areas are UV rectangles: x, y, width, height.
// Slides the overlay sideways inside this area, so the point "stretch_from" of the way across the model
// shows what is painted "stretch_to" of the way across the overlay.
uniform vec4 stretch_area = vec4(0.0);
uniform float stretch_from : hint_range(0.01, 0.99) = 0.5;
uniform float stretch_to : hint_range(0.01, 0.99) = 0.5;
// The overlay never shows in these areas.
uniform vec4 skip_areas[4];

bool is_inside(vec2 uv, vec4 area) {
	return all(greaterThanEqual(uv, area.xy)) && all(lessThan(uv, area.xy + area.zw));
}

vec2 fit_overlay(vec2 uv) {
	if (!is_inside(uv, stretch_area)) {
		return uv;
	}
	float across = (uv.x - stretch_area.x) / stretch_area.z;
	if (across < stretch_from) {
		across = across / stretch_from * stretch_to;
	} else {
		across = stretch_to + (across - stretch_from) / (1.0 - stretch_from) * (1.0 - stretch_to);
	}
	return vec2(stretch_area.x + across * stretch_area.z, uv.y);
}

void fragment() {
	vec4 base = texture(base_texture, UV);
	vec2 overlay_uv = fit_overlay(UV);
	vec4 overlay = texture(overlay_texture, overlay_uv) * overlay_tint;
	float cover = overlay.a * texture(overlay_mask, overlay_uv).r * overlay_amount;
	for (int i = 0; i < 4; i++) {
		if (is_inside(UV, skip_areas[i])) {
			cover = 0.0;
		}
	}
	ALBEDO = mix(base.rgb, overlay.rgb, cover);
	ALPHA = mix(base.a, 1.0, cover);
	ALPHA_SCISSOR_THRESHOLD = alpha_cutoff;
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;
}
