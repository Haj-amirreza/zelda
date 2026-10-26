/* Original MIT-licensed Mupen64Plus input-plugin implementation.
 * ABI definitions follow the documented input API 2.1. No emulator code copied.
 * Poll-based deterministic inputs are for external tests, never injected in ROM.
 */
#include <stdint.h>
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>

typedef struct { int present, raw_data, plugin, type; } Controller;
typedef struct { Controller *controllers; } ControllerInfo;
typedef struct { unsigned first, last, buttons; int x, y; } InputEvent;
static InputEvent events[4096];
static unsigned event_count, poll_count;
static unsigned current_frame, use_frames, shot_count, next_shot, shots[256];
typedef int (*CoreCommand)(int, int, void *);
static CoreCommand core_command;

void OotfaSetTestFrame(unsigned frame) { current_frame = frame; use_frames = 1; }
static void frame_callback(unsigned frame) {
    OotfaSetTestFrame(frame);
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
    return 0;
}
int PluginShutdown(void) { return 0; }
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
void RomClosed(void) { fprintf(stderr, "OoTFA total input polls: %u\n", poll_count); }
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
