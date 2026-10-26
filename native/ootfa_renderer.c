#include "ootfa_renderer.h"

OotfaResult ootfa_draw(const OotfaLayout *layout, const uint8_t *atlas,
                      size_t atlas_size, uint16_t visible_clusters,
                      OotfaDrawGlyph callback, void *user) {
    size_t i;
    size_t atlas_glyphs;

    if (layout == NULL || atlas == NULL || callback == NULL) {
        return OOTFA_INVALID_ARGUMENT;
    }
    if (layout->glyph_count > OOTFA_MAX_GLYPHS ||
        layout->cluster_count > OOTFA_MAX_CLUSTERS) {
        return OOTFA_LAYOUT_LIMIT;
    }
    if ((layout->glyph_count != 0u && layout->glyphs == NULL) ||
        (layout->glyph_count == 0u && layout->cluster_count != 0u) ||
        (layout->glyph_count != 0u && layout->cluster_count == 0u) ||
        visible_clusters > layout->cluster_count) {
        return OOTFA_INVALID_LAYOUT;
    }
    /* Division also bounds the subsequent index multiplication. An atlas
     * with trailing partial texture bytes is rejected instead of truncated.
     * Index 65535 is valid; larger atlases cannot be addressed by this API.
     */
    if (atlas_size == 0u || atlas_size % OOTFA_GLYPH_BYTES != 0u) {
        return OOTFA_INVALID_ATLAS;
    }
    atlas_glyphs = atlas_size / OOTFA_GLYPH_BYTES;
    if (atlas_glyphs > (size_t)UINT16_MAX + 1u) {
        return OOTFA_INVALID_ATLAS;
    }
    /* Validate the whole page, including currently hidden glyphs, before
     * issuing any draw. An invalid later record must not produce a partial
     * frame or a texture read outside the caller's atlas.
     */
    for (i = 0u; i < layout->glyph_count; ++i) {
        const OotfaGlyph *glyph = &layout->glyphs[i];
        if ((size_t)glyph->glyph_index >= atlas_glyphs) {
            return OOTFA_INVALID_ATLAS;
        }
        if (glyph->reveal_order >= layout->cluster_count) {
            return OOTFA_INVALID_LAYOUT;
        }
    }
    for (i = 0u; i < layout->glyph_count; ++i) {
        const OotfaGlyph *glyph = &layout->glyphs[i];
        if (glyph->reveal_order < visible_clusters) {
            size_t offset = (size_t)glyph->glyph_index * OOTFA_GLYPH_BYTES;
            callback(user, atlas + offset, glyph->x, glyph->y,
                     glyph->glyph_index);
        }
    }
    return OOTFA_OK;
}
