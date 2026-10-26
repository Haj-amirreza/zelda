#ifndef OOTFA_RENDERER_H
#define OOTFA_RENDERER_H

/* Original, portable C99 drawing core. No Nintendo code or game assets.
 * This module is not an OoT/N64 integration patch: the caller supplies an
 * atlas, precomputed layout and a platform-specific texture draw callback.
 */
#include <stddef.h>
#include <stdint.h>

#define OOTFA_GLYPH_WIDTH 16u
#define OOTFA_GLYPH_HEIGHT 16u
#define OOTFA_GLYPH_BYTES 128u
#define OOTFA_MAX_GLYPHS 4096u
#define OOTFA_MAX_CLUSTERS 4096u

typedef struct {
    uint16_t glyph_index;
    int16_t x;
    int16_t y;
    /* Zero-based order in the logical reading sequence, not visual order.
     * Multiple glyphs may share one cluster/reveal_order (e.g. a base letter
     * and a positioned mark) once an authoring compiler supports them.
     */
    uint16_t reveal_order;
} OotfaGlyph;

typedef struct {
    const OotfaGlyph *glyphs;
    size_t glyph_count;
    uint16_t cluster_count;
} OotfaLayout;

/* texture_i4 points to 128 bytes of 16x16 I4 texels, high nibble first.
 * x/y are the precomputed top-left pixel position. No scale, bearing,
 * baseline or right-alignment correction is applied by this core.
 * The atlas and layout must remain valid and immutable during the call.
 */
typedef void (*OotfaDrawGlyph)(void *user, const uint8_t *texture_i4,
                             int16_t x, int16_t y, uint16_t glyph_index);

typedef enum {
    OOTFA_OK = 0,
    OOTFA_INVALID_ARGUMENT = 1,
    OOTFA_LAYOUT_LIMIT = 2,
    OOTFA_INVALID_LAYOUT = 3,
    OOTFA_INVALID_ATLAS = 4
} OotfaResult;

/* Draw glyphs whose reveal_order is less than visible_clusters.
 * visible_clusters == 0 draws nothing; == cluster_count draws all glyphs.
 * On invalid input this function returns an error before invoking callback.
 * Glyph callback order matches the layout array; visibility follows logical
 * reading order regardless of where glyphs are placed in that array.
 * This function does not allocate memory or own any caller resources.
 */
OotfaResult ootfa_draw(const OotfaLayout *layout, const uint8_t *atlas,
                      size_t atlas_size, uint16_t visible_clusters,
                      OotfaDrawGlyph callback, void *user);

#endif
