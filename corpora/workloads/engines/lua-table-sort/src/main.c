#include <stdint.h>
#include <stddef.h>
#include "lua.h"
#include "lauxlib.h"
#include "lualib.h"

static const char *SCRIPT =
  "\n"
  "local records = {}\n"
  "local state = 0x12345678\n"
  "for i = 1, 2048 do\n"
  "  state = (state * 1664525 + 1013904223) & 0xffffffff\n"
  "  local score = (state >> 16) & 0xffff\n"
  "  local bucket = (state >> 8) & 15\n"
  "  records[i] = { id = i, score = score, bucket = bucket, tag = \"u\" .. (i & 63) }\n"
  "end\n"
  "\n"
  "table.sort(records, function(a, b)\n"
  "  if a.score ~= b.score then return a.score > b.score end\n"
  "  return a.id < b.id\n"
  "end)\n"
  "\n"
  "local buckets = {}\n"
  "for i = 0, 15 do buckets[i] = 0 end\n"
  "local hash = 2166136261\n"
  "for i = 1, #records do\n"
  "  local r = records[i]\n"
  "  buckets[r.bucket] = buckets[r.bucket] + r.score\n"
  "  hash = ((hash ~ (r.id * 31 + r.score)) * 16777619) & 0xffffffff\n"
  "end\n"
  "for i = 0, 15 do\n"
  "  hash = ((hash ~ buckets[i]) * 16777619) & 0xffffffff\n"
  "end\n"
  "return hash & 0x7fffffff\n";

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
