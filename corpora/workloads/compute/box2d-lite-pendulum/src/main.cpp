#include <cstdint>
#include "box2d-lite/World.h"
#include "box2d-lite/Body.h"
#include "box2d-lite/Joint.h"
extern "C" __attribute__((export_name("main")))
int32_t wasm_main(void) {
    World world(Vec2(0.0f, -10.0f), 10);
    Body bodies[12];
    Joint joints[11];
    bodies[0].Set(Vec2(100.0f, 1.0f), FLT_MAX);
    bodies[0].position.Set(0.0f, 12.0f);
    world.Add(&bodies[0]);
    for (int i = 1; i < 12; i++) {
        bodies[i].Set(Vec2(0.8f, 0.25f), 2.0f);
        bodies[i].position.Set((float)i * 0.9f, 11.5f);
        world.Add(&bodies[i]);
        joints[i - 1].Set(&bodies[i - 1], &bodies[i], Vec2((float)i * 0.9f - 0.45f, 11.5f));
        world.Add(&joints[i - 1]);
    }
    for (int step = 0; step < 90; step++) world.Step(1.0f / 60.0f);
    double acc = 0.0;
    for (int i = 1; i < 12; i++) acc += (double)bodies[i].position.x + (double)bodies[i].position.y;
    int64_t q = (int64_t)(acc * 1000.0);
    uint32_t h = 2166136261u;
    const uint8_t *p = (const uint8_t *)&q;
    for (size_t i = 0; i < sizeof(q); i++) { h ^= p[i]; h *= 16777619u; }
    return (int32_t)(h & 0x7fffffffu);
}
