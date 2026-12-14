#include <stdint.h>
#include <stddef.h>
#include "lua.h"
#include "lauxlib.h"
#include "lualib.h"

static const char *SCRIPT =
  "\n"
  "local PI = 3.141592653589793\n"
  "local SOLAR_MASS = 4 * PI * PI\n"
  "local DAYS_PER_YEAR = 365.24\n"
  "\n"
  "local bodies = {\n"
  "  {0, 0, 0, 0, 0, 0, SOLAR_MASS},\n"
  "  {4.84143144246472090e+00, -1.16032004402742839e+00, -1.03622044471123109e-01,\n"
  "   1.66007664274403694e-03 * DAYS_PER_YEAR, 7.69901118419740425e-03 * DAYS_PER_YEAR, -6.90460016972063023e-05 * DAYS_PER_YEAR,\n"
  "   9.54791938424326609e-04 * SOLAR_MASS},\n"
  "  {8.34336671824457987e+00, 4.12479856412430479e+00, -4.03523417114321381e-01,\n"
  "   -2.76742510726862411e-03 * DAYS_PER_YEAR, 4.99852801234917238e-03 * DAYS_PER_YEAR, 2.30417297573763929e-05 * DAYS_PER_YEAR,\n"
  "   2.85885980666130812e-04 * SOLAR_MASS},\n"
  "  {1.28943695621391310e+01, -1.51111514016986312e+01, -2.23307578892655734e-01,\n"
  "   2.96460137564761618e-03 * DAYS_PER_YEAR, 2.37847173959480950e-03 * DAYS_PER_YEAR, -2.96589568540237556e-05 * DAYS_PER_YEAR,\n"
  "   4.36624404335156298e-05 * SOLAR_MASS},\n"
  "  {1.53796971148509165e+01, -2.59193146099879641e+01, 1.79258772950371181e-01,\n"
  "   2.68067772490389322e-03 * DAYS_PER_YEAR, 1.62824170038242295e-03 * DAYS_PER_YEAR, -9.51592254519715870e-05 * DAYS_PER_YEAR,\n"
  "   5.15138902046611451e-05 * SOLAR_MASS},\n"
  "}\n"
  "\n"
  "local px, py, pz = 0, 0, 0\n"
  "for i = 1, #bodies do\n"
  "  local b = bodies[i]\n"
  "  px = px + b[4] * b[7]\n"
  "  py = py + b[5] * b[7]\n"
  "  pz = pz + b[6] * b[7]\n"
  "end\n"
  "bodies[1][4] = -px / SOLAR_MASS\n"
  "bodies[1][5] = -py / SOLAR_MASS\n"
  "bodies[1][6] = -pz / SOLAR_MASS\n"
  "\n"
  "local sqrt = math.sqrt\n"
  "local function advance(dt)\n"
  "  local n = #bodies\n"
  "  for i = 1, n do\n"
  "    local bi = bodies[i]\n"
  "    for j = i + 1, n do\n"
  "      local bj = bodies[j]\n"
  "      local dx, dy, dz = bi[1] - bj[1], bi[2] - bj[2], bi[3] - bj[3]\n"
  "      local d2 = dx*dx + dy*dy + dz*dz\n"
  "      local mag = dt / (d2 * sqrt(d2))\n"
  "      local m1, m2 = bj[7] * mag, bi[7] * mag\n"
  "      bi[4] = bi[4] - dx * m1; bi[5] = bi[5] - dy * m1; bi[6] = bi[6] - dz * m1\n"
  "      bj[4] = bj[4] + dx * m2; bj[5] = bj[5] + dy * m2; bj[6] = bj[6] + dz * m2\n"
  "    end\n"
  "  end\n"
  "  for i = 1, n do\n"
  "    local b = bodies[i]\n"
  "    b[1] = b[1] + dt * b[4]; b[2] = b[2] + dt * b[5]; b[3] = b[3] + dt * b[6]\n"
  "  end\n"
  "end\n"
  "\n"
  "for step = 1, 1500 do advance(0.01) end\n"
  "\n"
  "local e = 0.0\n"
  "for i = 1, #bodies do\n"
  "  local bi = bodies[i]\n"
  "  e = e + 0.5 * bi[7] * (bi[4]*bi[4] + bi[5]*bi[5] + bi[6]*bi[6])\n"
  "  for j = i + 1, #bodies do\n"
  "    local bj = bodies[j]\n"
  "    local dx, dy, dz = bi[1] - bj[1], bi[2] - bj[2], bi[3] - bj[3]\n"
  "    e = e - (bi[7] * bj[7]) / sqrt(dx*dx + dy*dy + dz*dz)\n"
  "  end\n"
  "end\n"
  "return math.floor(e * -1000000000) & 0x7fffffff\n";

static void open_safe_libs(lua_State *L) {
  static const luaL_Reg libs[] = {
    {LUA_GNAME, luaopen_base},
    {LUA_TABLIBNAME, luaopen_table},
    {LUA_STRLIBNAME, luaopen_string},
    {LUA_MATHLIBNAME, luaopen_math},
    {LUA_UTF8LIBNAME, luaopen_utf8},
    {NULL, NULL}
  };
  for (const luaL_Reg *lib = libs; lib->func; lib++) {
    luaL_requiref(L, lib->name, lib->func, 1);
    lua_pop(L, 1);
  }
}

__attribute__((export_name("main")))
int32_t run_main(void) {
  lua_State *L = luaL_newstate();
  if (!L) return -1;
  open_safe_libs(L);
  if (luaL_loadstring(L, SCRIPT) != LUA_OK) {
    lua_close(L);
    return -2;
  }
  if (lua_pcall(L, 0, 1, 0) != LUA_OK) {
    lua_close(L);
    return -3;
  }
  int32_t res = (int32_t)lua_tointeger(L, -1);
  lua_close(L);
  return res;
}
