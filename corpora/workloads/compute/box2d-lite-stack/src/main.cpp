#include <cstdint>
#include <cmath>
#include "box2d-lite/World.h"
#include "box2d-lite/Body.h"
extern "C" __attribute__((export_name("main")))
int32_t wasm_main(void) {
    World world(Vec2(0.0f, -10.0f), 8);
    Body bodies[24];
    int nb = 0;
    bodies[nb].Set(Vec2(100.0f, 20.0f), FLT_MAX);
    bodies[nb].position.Set(0.0f, -10.0f);
    world.Add(&bodies[nb++]);
    for (int row = 0; row < 5; row++) {
        for (int col = 0; col <= row; col++) {
            bodies[nb].Set(Vec2(1.0f, 1.0f), 1.0f);
            bodies[nb].friction = 0.2f;
            bodies[nb].position.Set((float)col * 1.15f - (float)row * 0.575f, 0.55f + (float)(4 - row) * 1.05f);
            world.Add(&bodies[nb++]);
        }
    }
    for (int step = 0; step < 60; step++) world.Step(1.0f / 60.0f);
    double acc = 0.0;
    for (int i = 1; i < nb; i++) acc += (double)bodies[i].position.x + (double)bodies[i].position.y + (double)bodies[i].rotation;
    int64_t q = (int64_t)(acc * 1000.0);
    uint32_t h = 2166136261u;
    const uint8_t *p = (const uint8_t *)&q;
    for (size_t i = 0; i < sizeof(q); i++) { h ^= p[i]; h *= 16777619u; }
    return (int32_t)(h & 0x7fffffffu);
}
