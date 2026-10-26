#include "ootfa_renderer.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>

typedef struct {
    size_t count;
    const uint8_t *textures[8];
    uint16_t indices[8];
    int16_t xs[8];
    int16_t ys[8];
} DrawLog;

static void record(void *user, const uint8_t *texture, int16_t x, int16_t y,
                   uint16_t glyph_index) {
    DrawLog *log = user;
    assert(log->count < 8u);
    log->textures[log->count] = texture;
    log->indices[log->count] = glyph_index;
    log->xs[log->count] = x;
    log->ys[log->count] = y;
    ++log->count;
}

static void test_rtl_reveal(void) {
    uint8_t atlas[4u * OOTFA_GLYPH_BYTES] = {0};
    /* Records deliberately stored in visual order, left to right. Logical
     * reading starts at the rightmost letter, not at array index zero.
     */
    const OotfaGlyph glyphs[] = {
        {2u, 90, 20, 2u}, {1u, 100, 20, 1u}, {0u, 110, 20, 0u}
    };
    const OotfaLayout layout = {glyphs, 3u, 3u};
    DrawLog log = {0};
    assert(ootfa_draw(&layout, atlas, sizeof(atlas), 0u, record, &log) == OOTFA_OK);
    assert(log.count == 0u);
    assert(ootfa_draw(&layout, atlas, sizeof(atlas), 1u, record, &log) == OOTFA_OK);
    assert(log.count == 1u && log.indices[0] == 0u && log.xs[0] == 110);
    memset(&log, 0, sizeof(log));
    assert(ootfa_draw(&layout, atlas, sizeof(atlas), 2u, record, &log) == OOTFA_OK);
    assert(log.count == 2u && log.indices[0] == 1u && log.indices[1] == 0u);
    assert(log.xs[0] == 100 && log.ys[0] == 20);
    assert(log.textures[0] == atlas + OOTFA_GLYPH_BYTES);
    memset(&log, 0, sizeof(log));
    assert(ootfa_draw(&layout, atlas, sizeof(atlas), 3u, record, &log) == OOTFA_OK);
    assert(log.count == 3u && log.textures[0] == atlas + 2u * OOTFA_GLYPH_BYTES);
}

static void test_multiline_and_cluster(void) {
    uint8_t atlas[3u * OOTFA_GLYPH_BYTES] = {0};
    const OotfaGlyph glyphs[] = {
        {0u, 200, 10, 0u}, {1u, 200, 30, 1u}, {2u, 201, 27, 1u}
    };
    const OotfaLayout layout = {glyphs, 3u, 2u};
    DrawLog log = {0};
    assert(ootfa_draw(&layout, atlas, sizeof(atlas), 1u, record, &log) == OOTFA_OK);
    assert(log.count == 1u && log.ys[0] == 10);
    memset(&log, 0, sizeof(log));
    assert(ootfa_draw(&layout, atlas, sizeof(atlas), 2u, record, &log) == OOTFA_OK);
    assert(log.count == 3u && log.ys[1] == 30 && log.ys[2] == 27);
    assert(log.textures[2] == atlas + 2u * OOTFA_GLYPH_BYTES);
}

static void test_invalid_input_never_draws(void) {
    uint8_t atlas[2u * OOTFA_GLYPH_BYTES] = {0};
    OotfaGlyph glyphs[] = {{0u, 10, 10, 0u}, {2u, 0, 0, 1u}};
    OotfaLayout layout = {glyphs, 2u, 2u};
    DrawLog log = {0};
    /* Second, hidden record is invalid. First would have been visible. */
    assert(ootfa_draw(&layout, atlas, sizeof(atlas), 1u, record, &log) == OOTFA_INVALID_ATLAS);
    assert(log.count == 0u);
    glyphs[1].glyph_index = 1u;
    glyphs[1].reveal_order = 2u;
    assert(ootfa_draw(&layout, atlas, sizeof(atlas), 1u, record, &log) == OOTFA_INVALID_LAYOUT);
    assert(log.count == 0u);
    glyphs[1].reveal_order = 1u;
    assert(ootfa_draw(&layout, atlas, sizeof(atlas) - 1u, 1u, record, &log) == OOTFA_INVALID_ATLAS);
    assert(ootfa_draw(&layout, atlas, 0u, 1u, record, &log) == OOTFA_INVALID_ATLAS);
    assert(ootfa_draw(&layout, atlas, sizeof(atlas), 3u, record, &log) == OOTFA_INVALID_LAYOUT);
    assert(ootfa_draw(NULL, atlas, sizeof(atlas), 1u, record, &log) == OOTFA_INVALID_ARGUMENT);
    assert(ootfa_draw(&layout, NULL, sizeof(atlas), 1u, record, &log) == OOTFA_INVALID_ARGUMENT);
    assert(ootfa_draw(&layout, atlas, sizeof(atlas), 1u, NULL, &log) == OOTFA_INVALID_ARGUMENT);
    layout.glyph_count = OOTFA_MAX_GLYPHS + 1u;
    assert(ootfa_draw(&layout, atlas, sizeof(atlas), 1u, record, &log) == OOTFA_LAYOUT_LIMIT);
    layout.glyph_count = 2u;
    layout.cluster_count = OOTFA_MAX_CLUSTERS + 1u;
    assert(ootfa_draw(&layout, atlas, sizeof(atlas), 1u, record, &log) == OOTFA_LAYOUT_LIMIT);
    layout.cluster_count = 2u;
    layout.glyphs = NULL;
    assert(ootfa_draw(&layout, atlas, sizeof(atlas), 1u, record, &log) == OOTFA_INVALID_LAYOUT);
    assert(log.count == 0u);
}

static void test_empty_layout(void) {
    const uint8_t atlas[OOTFA_GLYPH_BYTES] = {0};
    OotfaLayout layout = {NULL, 0u, 0u};
    DrawLog log = {0};
    assert(ootfa_draw(&layout, atlas, sizeof(atlas), 0u, record, &log) == OOTFA_OK);
    assert(log.count == 0u);
    layout.cluster_count = 1u;
    assert(ootfa_draw(&layout, atlas, sizeof(atlas), 0u, record, &log) == OOTFA_INVALID_LAYOUT);
}

int main(void) {
    test_rtl_reveal();
    test_multiline_and_cluster();
    test_invalid_input_never_draws();
    test_empty_layout();
    puts("4 renderer test groups passed (RTL reveal, clusters, validation, empty page)");
    return 0;
}
