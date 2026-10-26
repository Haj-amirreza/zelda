/* Original MIT-licensed Mupen64Plus input-plugin implementation.
 * ABI definitions follow the documented input API 2.1. No emulator code copied.
 * Poll-based deterministic inputs are for external tests, never injected in ROM.
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

typedef struct { int present, raw_data, plugin, type; } Controller;
typedef struct { Controller *controllers; } ControllerInfo;
typedef struct { unsigned first, last, buttons; int x, y; } InputEvent;
static InputEvent events[4096];
static unsigned event_count, poll_count;

int PluginStartup(void *core, void *context, void (*debug)(void *, int, const char *)) {
    (void)core; (void)context; (void)debug;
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
    FILE *input;
    char line[256];
    event_count = poll_count = 0;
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
        if (poll_count >= events[i].first && poll_count <= events[i].last) {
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
