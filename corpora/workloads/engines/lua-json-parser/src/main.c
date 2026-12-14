#include <stdint.h>
#include <stddef.h>
#include "lua.h"
#include "lauxlib.h"
#include "lualib.h"

static const char *SCRIPT =
  "\n"
  "local function parse_json(s)\n"
  "  local pos = 1\n"
  "  local len = #s\n"
  "  local byte = string.byte\n"
  "  local sub = string.sub\n"
  "\n"
  "  local function skip_ws()\n"
  "    while pos <= len do\n"
  "      local c = byte(s, pos)\n"
  "      if c == 32 or c == 9 or c == 10 or c == 13 then pos = pos + 1 else break end\n"
  "    end\n"
  "  end\n"
  "\n"
  "  local parse_val\n"
  "\n"
  "  local function parse_str()\n"
  "    pos = pos + 1\n"
  "    local start = pos\n"
  "    while pos <= len do\n"
  "      local c = byte(s, pos)\n"
  "      if c == 34 then\n"
  "        local out = sub(s, start, pos - 1)\n"
  "        pos = pos + 1\n"
  "        return out\n"
  "      elseif c == 92 then\n"
  "        pos = pos + 2\n"
  "      else\n"
  "        pos = pos + 1\n"
  "      end\n"
  "    end\n"
  "    return \"\"\n"
  "  end\n"
  "\n"
  "  local function parse_num()\n"
  "    local start = pos\n"
  "    while pos <= len do\n"
  "      local c = byte(s, pos)\n"
  "      if (c >= 48 and c <= 57) or c == 45 or c == 46 then pos = pos + 1 else break end\n"
  "    end\n"
  "    return tonumber(sub(s, start, pos - 1))\n"
  "  end\n"
  "\n"
  "  local function parse_arr()\n"
  "    pos = pos + 1\n"
  "    local arr, idx = {}, 1\n"
  "    skip_ws()\n"
  "    if byte(s, pos) == 93 then pos = pos + 1; return arr end\n"
  "    while pos <= len do\n"
  "      arr[idx] = parse_val()\n"
  "      idx = idx + 1\n"
  "      skip_ws()\n"
  "      local c = byte(s, pos)\n"
  "      pos = pos + 1\n"
  "      if c == 93 then break end\n"
  "    end\n"
  "    return arr\n"
  "  end\n"
  "\n"
  "  local function parse_obj()\n"
  "    pos = pos + 1\n"
  "    local obj = {}\n"
  "    skip_ws()\n"
  "    if byte(s, pos) == 125 then pos = pos + 1; return obj end\n"
  "    while pos <= len do\n"
  "      skip_ws()\n"
  "      local k = parse_str()\n"
  "      skip_ws()\n"
  "      pos = pos + 1\n"
  "      obj[k] = parse_val()\n"
  "      skip_ws()\n"
  "      local c = byte(s, pos)\n"
  "      pos = pos + 1\n"
  "      if c == 125 then break end\n"
  "    end\n"
  "    return obj\n"
  "  end\n"
  "\n"
  "  parse_val = function()\n"
  "    skip_ws()\n"
  "    local c = byte(s, pos)\n"
  "    if c == 123 then return parse_obj()\n"
  "    elseif c == 91 then return parse_arr()\n"
  "    elseif c == 34 then return parse_str()\n"
  "    elseif c == 116 then pos = pos + 4; return true\n"
  "    elseif c == 102 then pos = pos + 5; return false\n"
  "    elseif c == 110 then pos = pos + 4; return nil\n"
  "    else return parse_num() end\n"
  "  end\n"
  "\n"
  "  return parse_val()\n"
  "end\n"
  "\n"
  "local parts = {'{\"statuses\":['}\n"
  "for i = 1, 64 do\n"
  "  if i > 1 then parts[#parts + 1] = \",\" end\n"
  "  parts[#parts + 1] = string.format(\n"
  "    '{\"id\":%d,\"user\":{\"name\":\"dev_%d\",\"followers\":%d,\"verified\":%s},\"retweets\":%d,\"likes\":%d,\"tags\":[\"wasm\",\"lua\",\"bench\"]}',\n"
  "    100000 + i, i, (i * 97) % 5000, (i % 3 == 0) and \"true\" or \"false\", (i * 13) % 400, (i * 29) % 1200\n"
  "  )\n"
  "end\n"
  "parts[#parts + 1] = \"]}\"\n"
  "local payload = table.concat(parts)\n"
  "\n"
  "local acc = 0\n"
  "for iter = 1, 5 do\n"
  "  local doc = parse_json(payload)\n"
  "  for i = 1, #doc.statuses do\n"
  "    local st = doc.statuses[i]\n"
  "    acc = (acc + st.id + st.retweets * 7 + st.likes * 3 + st.user.followers + #st.tags) & 0x7fffffff\n"
  "  end\n"
  "end\n"
  "return acc\n";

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
