#include <stdint.h>
#include <math.h>
#include "yyjson.h"
static const char GEOJSON[] =
"{\"type\":\"FeatureCollection\",\"features\":["
"{\"type\":\"Feature\",\"properties\":{\"name\":\"ZoneA\",\"pop\":42100},\"geometry\":{\"type\":\"Polygon\",\"coordinates\":[[[0.0,0.0],[12.5,0.2],[14.1,9.8],[3.2,11.4],[0.0,0.0]]]}},"
"{\"type\":\"Feature\",\"properties\":{\"name\":\"ZoneB\",\"pop\":88450},\"geometry\":{\"type\":\"Polygon\",\"coordinates\":[[[-10.2,4.1],[-2.0,3.9],[-1.5,15.0],[-9.8,14.2],[-10.2,4.1]]]}},"
"{\"type\":\"Feature\",\"properties\":{\"name\":\"ZoneC\",\"pop\":19300},\"geometry\":{\"type\":\"Polygon\",\"coordinates\":[[[20.0,-5.0],[35.4,-4.2],[33.1,8.7],[21.8,7.9],[20.0,-5.0]]]}}"
"]}";

static inline uint32_t fnv1a(const void *data, size_t n, uint32_t h) {
    const uint8_t *p = (const uint8_t *)data;
    for (size_t i = 0; i < n; i++) { h ^= p[i]; h *= 16777619u; }
    return h;
}

__attribute__((export_name("main")))
int32_t wasm_main(void) {
    double total = 0.0;
    for (int iter = 0; iter < 150; iter++) {
        yyjson_doc *doc = yyjson_read(GEOJSON, sizeof(GEOJSON) - 1, 0);
        if (!doc) return -1;
        yyjson_val *feats = yyjson_obj_get(yyjson_doc_get_root(doc), "features");
        size_t i, m; yyjson_val *f;
        yyjson_arr_foreach(feats, i, m, f) {
            int64_t pop = yyjson_get_int(yyjson_obj_get(yyjson_obj_get(f, "properties"), "pop"));
            yyjson_val *ring = yyjson_arr_get_first(yyjson_obj_get(yyjson_obj_get(f, "geometry"), "coordinates"));
            size_t n = yyjson_arr_size(ring);
            double area = 0.0;
            for (size_t j = 0; j + 1 < n; j++) {
                yyjson_val *p0 = yyjson_arr_get(ring, j);
                yyjson_val *p1 = yyjson_arr_get(ring, j + 1);
                double x0 = yyjson_get_num(yyjson_arr_get(p0, 0)), y0 = yyjson_get_num(yyjson_arr_get(p0, 1));
                double x1 = yyjson_get_num(yyjson_arr_get(p1, 0)), y1 = yyjson_get_num(yyjson_arr_get(p1, 1));
                area += x0 * y1 - x1 * y0;
            }
            total += fabs(area) * 0.5 + (double)pop * 1e-4;
        }
        yyjson_doc_free(doc);
    }
    int64_t q = (int64_t)(total * 1000.0);
    return (int32_t)(fnv1a(&q, sizeof(q), 2166136261u) & 0x7fffffffu);
}
