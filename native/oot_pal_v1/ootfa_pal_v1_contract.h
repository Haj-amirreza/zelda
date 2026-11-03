#ifndef OOTFA_PAL_V1_CONTRACT_H
#define OOTFA_PAL_V1_CONTRACT_H

/* Original host-tested source proposal only; not installed in a game build.
 * PAL English is slot0; German/French and credits keep the original path.
 * selected must come from a future region-fitted, ROM-verified message list,
 * not merely from the existence of a structurally bound translation draft. */
enum {
    OOTFA_PAL_V1_LANGUAGE_ENG = 0,
    OOTFA_PAL_V1_LANGUAGE_GER = 1,
    OOTFA_PAL_V1_LANGUAGE_FRA = 2
};

static int OotfaPalV1_ShouldUsePersian(int language, int credits, int selected) {
    return language == OOTFA_PAL_V1_LANGUAGE_ENG && !credits && selected == 1;
}

#endif
