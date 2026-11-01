/* Original MIT-licensed Mupen64Plus input-plugin implementation.
 * ABI definitions follow the documented input API 2.1. No emulator code copied.
 * Poll-based deterministic inputs are for external tests, never injected in ROM.
 */
#include <stdint.h>
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct { int present, raw_data, plugin, type; } Controller;
typedef struct { Controller *controllers; } ControllerInfo;
typedef struct { unsigned first, last, buttons; int x, y; } InputEvent;
static InputEvent events[4096];
static unsigned event_count, poll_count;
static unsigned current_frame, use_frames, shot_count, next_shot, shots[256];
typedef int (*CoreCommand)(int, int, void *);
static CoreCommand core_command;

/* Optional external test observer/scene fixture. Nothing here is linked into
 * the ROM. It is inactive unless a version-bound configuration is supplied.
 * Read/write APIs use N64 addresses and perform their own byte-order handling.
 */
typedef uint8_t (*DebugRead8)(uint32_t);
typedef uint16_t (*DebugRead16)(uint32_t);
typedef uint32_t (*DebugRead32)(uint32_t);
typedef void (*DebugWrite8)(uint32_t, uint8_t);
typedef void (*DebugWrite16)(uint32_t, uint16_t);
typedef void (*DebugWrite32)(uint32_t, uint32_t);
static DebugRead8 debug_read8;
static DebugRead16 debug_read16;
static DebugRead32 debug_read32;
static DebugWrite8 debug_write8;
static DebugWrite16 debug_write16;
static DebugWrite32 debug_write32;
static uint32_t fixture_play_main, fixture_play_destroy, fixture_save_context;
static uint32_t observed_play;
static unsigned fixture_first, fixture_last, fixture_scene, fixture_entrance;
static int fixture_enabled, scene_fixture_enabled, scene_fixture_done;
static unsigned position_first, position_last, position_scene, position_yaw;
static float position_xyz[3];
static int position_fixture_enabled, position_fixture_done;
static struct {
    unsigned first, last, scene, room, yaw;
    float xyz[3];
} next_position;
static int next_position_enabled, next_position_active;
static unsigned position_required_room = 255;
static FILE *trace_file;
typedef struct {
    uint32_t play, frames;
    uint32_t player, player_x, player_y, player_z, held_actor, player_state;
    uint16_t scene, text_id, raw_pos, entrance;
    uint16_t text_x, text_y, player_yaw;
    uint8_t mode, choice, choices, end_type, transition, held_action, room, room_status;
} Observation;
static Observation last_observation;
static int have_observation;

static int fixture_address(uint32_t address) {
    return address >= 0x80000400U && address < 0x80400000U;
}

static int valid_play(uint32_t address) {
    return address >= 0x80000400U && address <= 0x80400000U - 0x12518U &&
           !(address & 15U) && debug_read32(address + 4) == fixture_play_main &&
           debug_read32(address + 8) == fixture_play_destroy &&
           debug_read32(address + 0x98) == 1;
}

static void close_fixture(void) {
    if (trace_file) fclose(trace_file);
    trace_file = NULL;
    fixture_enabled = scene_fixture_enabled = scene_fixture_done = 0;
    position_fixture_enabled = position_fixture_done = 0;
    next_position_enabled = next_position_active = 0;
    position_required_room = 255;
    observed_play = 0;
    have_observation = 0;
}

static int open_fixture(void) {
    const char *configuration = getenv("OOTFA_MEMORY_CONFIG");
    const char *trace_path = getenv("OOTFA_MEMORY_TRACE");
    FILE *input;
    char line[256], key[32], extra;
    unsigned fields = 0;
    close_fixture();
    if (!configuration && !trace_path) return 1;
    if (!configuration || !trace_path || !debug_read8 || !debug_read16 || !debug_read32 ||
        !(input = fopen(configuration, "r"))) return 0;
    while (fgets(line, sizeof(line), input)) {
        uint32_t value;
        if (line[0] == '#' || line[0] == '\n') continue;
        if (sscanf(line, "%31s", key) != 1) { fclose(input); return 0; }
        if (!strcmp(key, "scene")) {
            if ((fields & 8U) || sscanf(line, "%31s %u %u %x %x %c", key,
                &fixture_first, &fixture_last, &fixture_scene, &fixture_entrance, &extra) != 5 ||
                fixture_first == 0 || fixture_first > fixture_last || fixture_last > 1000000 ||
                fixture_scene > 0x6D || fixture_entrance > 0x613 ||
                !debug_write8 || !debug_write16) { fclose(input); return 0; }
            fields |= 8U;
            scene_fixture_enabled = 1;
            continue;
        }
        if (!strcmp(key, "position")) {
            unsigned axis;
            if ((fields & 16U) || sscanf(line, "%31s %u %u %x %f %f %f %x %c", key,
                &position_first, &position_last, &position_scene, &position_xyz[0],
                &position_xyz[1], &position_xyz[2], &position_yaw, &extra) != 8 ||
                !position_first || position_first > position_last || position_last > 1000000 ||
                position_scene > 0x6D || position_yaw > 65535 || !debug_write32 || !debug_write16) {
                fclose(input); return 0;
            }
            for (axis = 0; axis < 3; ++axis) {
                if (!(position_xyz[axis] >= -32768.0f && position_xyz[axis] <= 32768.0f)) {
                    fclose(input); return 0;
                }
            }
            fields |= 16U;
            position_fixture_enabled = 1;
            continue;
        }
        if (!strcmp(key, "position2")) {
            unsigned axis;
            if (!(fields & 16U) || (fields & 32U) ||
                sscanf(line, "%31s %u %u %x %x %f %f %f %x %c", key,
                    &next_position.first, &next_position.last, &next_position.scene,
                    &next_position.room, &next_position.xyz[0], &next_position.xyz[1],
                    &next_position.xyz[2], &next_position.yaw, &extra) != 9 ||
                next_position.first <= position_last || next_position.first > next_position.last ||
                next_position.last > 1000000 || next_position.scene > 0x6D || next_position.room > 63 ||
                next_position.yaw > 65535 || !debug_write32 || !debug_write16) {
                fclose(input); return 0;
            }
            for (axis = 0; axis < 3; ++axis) {
                if (!(next_position.xyz[axis] >= -32768.0f && next_position.xyz[axis] <= 32768.0f)) {
                    fclose(input); return 0;
                }
            }
            fields |= 32U;
            next_position_enabled = 1;
            continue;
        }
        if (sscanf(line, "%31s %x %c", key, &value, &extra) != 2 ||
            !fixture_address(value) || (value & 3U)) { fclose(input); return 0; }
        if (!strcmp(key, "play_main") && !(fields & 1U)) {
            fixture_play_main = value; fields |= 1U;
        } else if (!strcmp(key, "play_destroy") && !(fields & 2U)) {
            fixture_play_destroy = value; fields |= 2U;
        } else if (!strcmp(key, "save_context") && !(fields & 4U)) {
            fixture_save_context = value; fields |= 4U;
        } else { fclose(input); return 0; }
    }
    fclose(input);
    if ((fields & 7U) != 7U || !(trace_file = fopen(trace_path, "wx"))) return 0;
    fixture_enabled = 1;
    fprintf(trace_file, "{\"kind\":\"external_fixture_config\",\"scene_injection_requested\":%s,\"position_injection_requested\":%s}\n",
            scene_fixture_enabled ? "true" : "false", position_fixture_enabled ? "true" : "false");
    fflush(trace_file);
    return 1;
}

static void observe_fixture(unsigned frame) {
    Observation current;
    uint32_t address, message;
    if (!fixture_enabled) return;
    if (!observed_play || !valid_play(observed_play)) {
        observed_play = 0;
        /* The live GameState is a local Graph_Thread pointer. Locate its
         * aligned allocation by two exact function pointers, never a guessed
         * historical PlayState constant. Retry at a bounded frame interval.
         */
        if (frame % 60U) return;
        for (address = 0x80000400U; address <= 0x80400000U - 0x12518U; address += 16U) {
            if (valid_play(address)) { observed_play = address; break; }
        }
        if (!observed_play) return;
    }
    memset(&current, 0, sizeof(current));
    message = observed_play + 0x20D8U;
    current.play = observed_play;
    /* Source offsets were independently emitted by the same IDO compiler
     * with DEBUG_FEATURES=0; retail Player fields after Actor are16bytes
     * earlier than the debug-layout comments in player.h.
     */
    current.player = debug_read32(observed_play + 0x1C44U);
    if (current.player >= 0x80000400U && current.player <= 0x80400000U - 0xA84U &&
        !(current.player & 3U) && debug_read16(current.player) == 0) {
        current.player_x = debug_read32(current.player + 0x24U);
        current.player_y = debug_read32(current.player + 0x28U);
        current.player_z = debug_read32(current.player + 0x2CU);
        current.player_yaw = debug_read16(current.player + 0xB6U);
        current.held_actor = debug_read32(current.player + 0x39CU);
        current.player_state = debug_read32(current.player + 0x66CU);
        current.held_action = debug_read8(current.player + 0x141U);
    } else {
        current.player = 0;
    }
    current.frames = debug_read32(observed_play + 0x11DE4U);
    current.scene = debug_read16(observed_play + 0xA4U);
    current.text_id = debug_read16(message + 0xE2F8U);
    current.raw_pos = debug_read16(message + 0xE3CEU);
    current.mode = debug_read8(message + 0xE304U);
    current.choice = debug_read8(message + 0xE3E5U);
    current.choices = debug_read8(message + 0xE3E6U);
    current.end_type = debug_read8(message + 0xE3E4U);
    current.text_x = debug_read16(message + 0xE3D8U);
    current.text_y = debug_read16(message + 0xE3DAU);
    current.transition = debug_read8(observed_play + 0x11E15U);
    current.room = debug_read8(observed_play + 0x11CBCU);
    current.room_status = debug_read8(observed_play + 0x11CEDU);
    current.entrance = (uint16_t)debug_read32(fixture_save_context);
    /* gameplayFrames changes constantly; report semantic state changes, with
     * periodic heartbeat for proving that no message/scene transition froze.
     */
    last_observation.frames = current.frames;
    if (!have_observation || memcmp(&current, &last_observation, sizeof(current)) || !(frame % 600U)) {
        fprintf(trace_file, "{\"kind\":\"observation\",\"frame\":%u,\"play\":%u,\"gameplay_frames\":%u,"
            "\"scene\":%u,\"text_id\":%u,\"raw_pos\":%u,\"mode\":%u,\"choice_index\":%u,"
            "\"choice_count\":%u,\"end_type\":%u,\"cursor_x\":%u,\"cursor_y\":%u,\"entrance\":%u,\"transition\":%u,\"room\":%u,\"room_status\":%u,"
            "\"player\":%u,\"player_xyz_bits\":[%u,%u,%u],\"player_yaw\":%u,\"held_actor\":%u,\"player_state\":%u,\"held_action\":%u}\n",
            frame, current.play, current.frames, current.scene, current.text_id, current.raw_pos,
            current.mode, current.choice, current.choices, current.end_type, current.text_x,
            current.text_y, current.entrance, current.transition, current.room, current.room_status, current.player,
            current.player_x, current.player_y, current.player_z, current.player_yaw,
            current.held_actor, current.player_state, current.held_action);
        last_observation = current;
        have_observation = 1;
        fflush(trace_file);
    }
    if (scene_fixture_enabled && !scene_fixture_done && frame >= fixture_first && frame <= fixture_last &&
        current.scene == fixture_scene && current.mode == 0 && current.transition == 0) {
        /* Normal game transition fields, in an external test fixture only.
         * Actors and room assets are subsequently loaded by unmodified game
         * scene initialization. This is NOT a controller-only journey.
         */
        debug_write16(observed_play + 0x11E1AU, (uint16_t)fixture_entrance);
        debug_write8(observed_play + 0x11E5EU, 2); /* TRANS_TYPE_FADE_BLACK */
        debug_write8(observed_play + 0x11E15U, 20); /* TRANS_TRIGGER_START */
        scene_fixture_done = 1;
        fprintf(trace_file, "{\"kind\":\"injected_scene_transition\",\"frame\":%u,\"from_scene\":%u,\"entrance\":%u}\n",
                frame, current.scene, fixture_entrance);
        fflush(trace_file);
    }
    if (next_position_enabled && !next_position_active && position_fixture_done) {
        position_first = next_position.first;
        position_last = next_position.last;
        position_scene = next_position.scene;
        position_yaw = next_position.yaw;
        memcpy(position_xyz, next_position.xyz, sizeof(position_xyz));
        position_required_room = next_position.room;
        next_position_active = 1;
        position_fixture_done = 0;
    }
    if (position_fixture_enabled && !position_fixture_done && frame >= position_first && frame <= position_last &&
        current.scene == position_scene && current.mode == 0 && current.transition == 0 &&
        (position_required_room == 255 || (current.room == position_required_room && current.room_status == 0)) &&
        current.player && current.held_actor == 0 && current.player_state == 0) {
        unsigned axis;
        for (axis = 0; axis < 3; ++axis) {
            uint32_t bits;
            memcpy(&bits, &position_xyz[axis], sizeof(bits));
            debug_write32(current.player + 0x24U + axis * 4U, bits); /* world.pos */
            /* Player_Update copies home.pos back to prevPos before collision
             * each frame. Keep that previous-position cache coherent too;
             * otherwise the normal wall sweep snaps a test placement back. */
            debug_write32(current.player + 0x08U + axis * 4U, bits); /* home.pos */
            debug_write32(current.player + 0x100U + axis * 4U, bits); /* prevPos */
            debug_write32(current.player + 0x5CU + axis * 4U, 0); /* velocity */
        }
        debug_write32(current.player + 0x68U, 0); /* Actor.speed */
        debug_write32(current.player + 0x828U, 0); /* retail Player.speedXZ */
        debug_write16(current.player + 0x32U, (uint16_t)position_yaw); /* world.rot.y */
        debug_write16(current.player + 0xB6U, (uint16_t)position_yaw); /* shape.rot.y */
        debug_write16(current.player + 0x82CU, (uint16_t)position_yaw); /* retail Player.yaw */
        position_fixture_done = 1;
        fprintf(trace_file, "{\"kind\":\"injected_player_position\",\"frame\":%u,\"scene\":%u,"
                "\"player\":%u,\"xyz\":[%.7g,%.7g,%.7g],\"yaw\":%u,\"room\":%u,\"sequence\":%u}\n",
                frame, current.scene, current.player, (double)position_xyz[0],
                (double)position_xyz[1], (double)position_xyz[2], position_yaw, current.room,
                next_position_active ? 2U : 1U);
        fflush(trace_file);
    }
}

void OotfaSetTestFrame(unsigned frame) { current_frame = frame; use_frames = 1; }
static void frame_callback(unsigned frame) {
    OotfaSetTestFrame(frame);
    observe_fixture(frame);
    if (next_shot < shot_count && frame == shots[next_shot]) {
        core_command(16, 0, NULL); /* M64CMD_TAKE_NEXT_SCREENSHOT */
        ++next_shot;
    }
    if (shot_count && frame > shots[shot_count - 1] + 1)
        core_command(6, 0, NULL); /* M64CMD_STOP */
}

int PluginStartup(void *core, void *context, void (*debug)(void *, int, const char *)) {
    (void)context; (void)debug;
    core_command = core ? (CoreCommand)dlsym(core, "CoreDoCommand") : NULL;
    debug_read8 = core ? (DebugRead8)dlsym(core, "DebugMemRead8") : NULL;
    debug_read16 = core ? (DebugRead16)dlsym(core, "DebugMemRead16") : NULL;
    debug_read32 = core ? (DebugRead32)dlsym(core, "DebugMemRead32") : NULL;
    debug_write8 = core ? (DebugWrite8)dlsym(core, "DebugMemWrite8") : NULL;
    debug_write16 = core ? (DebugWrite16)dlsym(core, "DebugMemWrite16") : NULL;
    debug_write32 = core ? (DebugWrite32)dlsym(core, "DebugMemWrite32") : NULL;
    return 0;
}
int PluginShutdown(void) { close_fixture(); return 0; }
int PluginGetVersion(int *type, int *version, int *api, const char **name, int *caps) {
    if (type) *type = 4;
    if (version) *version = 0x000100;
    if (api) *api = 0x020100;
    if (name) *name = "OoTFA deterministic test input";
    if (caps) *caps = 0;
    return 0;
}
void InitiateControllers(ControllerInfo info) {
    unsigned i;
    for (i = 0; i < 4; ++i) {
        info.controllers[i].present = i == 0;
        info.controllers[i].raw_data = 0;
        info.controllers[i].plugin = 1;
        info.controllers[i].type = 0;
    }
}
int RomOpen(void) {
    const char *path = getenv("OOTFA_INPUT_SCRIPT");
    const char *capture = getenv("OOTFA_FRAME_SHOTS");
    FILE *input;
    char line[256];
    event_count = poll_count = 0;
    current_frame = use_frames = shot_count = next_shot = 0;
    if (!path || !(input = fopen(path, "r"))) return 0;
    while (fgets(line, sizeof(line), input)) {
        InputEvent event;
        if (line[0] == '#' || line[0] == '\n') continue;
        if (event_count == 4096 ||
            sscanf(line, "%u %u %x %d %d", &event.first, &event.last,
                   &event.buttons, &event.x, &event.y) != 5 ||
            event.first > event.last || event.buttons > 65535 ||
            event.x < -80 || event.x > 80 || event.y < -80 || event.y > 80) {
            fclose(input);
            fprintf(stderr, "OoTFA invalid input event\n");
            return 0;
        }
        events[event_count++] = event;
    }
    fclose(input);
    if (!open_fixture()) {
        fprintf(stderr, "OoTFA invalid or unavailable memory fixture\n");
        close_fixture();
        return 0;
    }
    if (capture) {
        const char *scan = capture;
        if (!core_command) return 0;
        while (*scan) {
            char *end;
            unsigned long value = strtoul(scan, &end, 10);
            if (end == scan || shot_count == 256 || value == 0 || value > 1000000 ||
                (shot_count && value <= shots[shot_count - 1]) || (*end && *end != ',')) return 0;
            shots[shot_count++] = (unsigned)value;
            scan = *end ? end + 1 : end;
        }
        if (!shot_count || core_command(15, 0, (void *)frame_callback) != 0) return 0;
        use_frames = 1;
        fprintf(stderr, "OoTFA using core-frame input clock\n");
    }
    fprintf(stderr, "OoTFA loaded %u input events\n", event_count);
    return 1;
}
void RomClosed(void) {
    fprintf(stderr, "OoTFA total input polls: %u\n", poll_count);
    if (scene_fixture_enabled && !scene_fixture_done && trace_file) {
        fprintf(trace_file, "{\"kind\":\"scene_fixture_not_applied\"}\n");
    }
    if (position_fixture_enabled && !position_fixture_done && trace_file) {
        fprintf(trace_file, "{\"kind\":\"position_fixture_not_applied\"}\n");
    }
    if (next_position_enabled && (!next_position_active || !position_fixture_done) && trace_file) {
        fprintf(trace_file, "{\"kind\":\"second_position_fixture_not_applied\"}\n");
    }
    close_fixture();
}
void GetKeys(int controller, uint32_t *keys) {
    unsigned i;
    *keys = 0;
    if (controller != 0) return;
    ++poll_count;
    for (i = 0; i < event_count; ++i) {
        unsigned clock = use_frames ? current_frame : poll_count;
        if (clock >= events[i].first && clock <= events[i].last) {
            *keys |= events[i].buttons | ((uint32_t)(uint8_t)events[i].x << 16) |
                     ((uint32_t)(uint8_t)events[i].y << 24);
        }
    }
}
void ControllerCommand(int controller, unsigned char *command) { (void)controller; (void)command; }
void ReadController(int controller, unsigned char *command) { (void)controller; (void)command; }
void SDL_KeyDown(int modifier, int key) { (void)modifier; (void)key; }
void SDL_KeyUp(int modifier, int key) { (void)modifier; (void)key; }
void RenderCallback(void) {}
