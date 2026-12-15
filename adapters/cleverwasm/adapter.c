/* Minimal C11 NDJSON-over-stdio adapter for cleverWASM (ARM64 NEON / x86_64 AVX2+BMI2 JIT & Verified VM). */
#if defined(__APPLE__) && defined(__aarch64__)
#define _DARWIN_C_SOURCE
#include "arm64_jit.h"
#define CW_ARCH_ARM64 1
#elif defined(__x86_64__)
#define _POSIX_C_SOURCE 200809L
#include "x86_64_jit.h"
#define CW_ARCH_X86_64 1
#else
#error "cleverwasm adapter requires Apple Silicon ARM64 or Linux x86_64"
#endif

#include "cw_interp.h"

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <time.h>

#ifndef CW_VERSION
#define CW_VERSION "1.0.0"
#endif

/* 256 MiB demand-paged virtual linear memory (zero RSS until touched). */
#define CW_MEM_BYTES (256ULL << 20)
#define CW_START_FUEL 1000000000ULL

static uint64_t now_ns(void) {
  struct timespec ts;
#ifdef CLOCK_MONOTONIC_RAW
  clock_gettime(CLOCK_MONOTONIC_RAW, &ts);
#else
  clock_gettime(CLOCK_MONOTONIC, &ts);
#endif
  return (uint64_t)ts.tv_sec * 1000000000ULL + (uint64_t)ts.tv_nsec;
}

static uint64_t max_rss_bytes(void) {
  struct rusage ru;
  if (getrusage(RUSAGE_SELF, &ru) != 0) return 0;
#ifdef __APPLE__
  return (uint64_t)ru.ru_maxrss;
#else
  return (uint64_t)ru.ru_maxrss * 1024ULL;
#endif
}

/* Host benchmark callback: supports env.host_id(i32)->i32 and env.host_add(i32,i32)->i32. */
static uint32_t host_bench_cb(void *ud, uint32_t func_idx, const uint64_t *args, uint32_t nargs,
                              uint64_t *results, uint32_t nresults) {
  (void)ud;
  (void)func_idx;
  if (nargs == 1 && nresults == 1) {
    results[0] = (uint64_t)(uint32_t)args[0];
    return 0;
  }
  if (nargs == 2 && nresults == 1) {
    results[0] = (uint64_t)(uint32_t)((uint32_t)args[0] + (uint32_t)args[1]);
    return 0;
  }
  return 24u;
}

static uint32_t load_module(CwJit *j, const uint8_t *wasm, size_t len) {
#ifdef CW_ARCH_X86_64
  return cw_jit_load_with_start_fuel(j, wasm, len, CW_START_FUEL);
#else
  return cw_jit_load(j, wasm, len);
#endif
}

static const char *cw_err_str(uint32_t rc) {
  switch (rc) {
    case 0: return "ok";
    case 1: return "unreachable";
    case 2: return "integer divide by zero";
    case 3: return "integer overflow";
    case 4: return "out of bounds memory access";
    case 5: return "out of fuel";
    case 6: return "call stack exhausted";
    case 7: return "value stack exhausted";
    case 8: return "undefined element";
    case 9: return "uninitialized element";
    case 10: return "indirect call type mismatch";
    case 11: return "out of bounds table access";
    case 22: return "host memory/workspace allocation failed";
    case 24: return "unsupported host import";
    default: return "cleverwasm error";
  }
}

static int json_str(const char *line, const char *key, char *out, size_t out_sz) {
  char pat[64];
  snprintf(pat, sizeof(pat), "\"%s\":\"", key);
  const char *p = strstr(line, pat);
  if (!p) {
    snprintf(pat, sizeof(pat), "\"%s\": \"", key);
    p = strstr(line, pat);
  }
  if (!p) return 0;
  p += strlen(pat);
  size_t i = 0;
  while (*p && *p != '"' && i + 1 < out_sz) {
    if (*p == '\\' && p[1]) p++;
    out[i++] = *p++;
  }
  out[i] = '\0';
  return 1;
}

static long long json_int(const char *line, const char *key, long long def) {
  char pat[64];
  snprintf(pat, sizeof(pat), "\"%s\":", key);
  const char *p = strstr(line, pat);
  if (!p) return def;
  p += strlen(pat);
  while (*p == ' ') p++;
  return strtoll(p, NULL, 10);
}

static uint32_t json_args(const char *line, uint64_t *args, uint32_t max_args) {
  const char *p = strstr(line, "\"args\":");
  if (!p) return 0;
  p = strchr(p, '[');
  if (!p) return 0;
  p++;
  uint32_t n = 0;
  while (*p && *p != ']' && n < max_args) {
    while (*p == ' ' || *p == ',' || *p == '"') p++;
    if (*p == ']' || !*p) break;
    char *end = NULL;
    args[n++] = (uint64_t)strtoull(p, &end, 10);
    if (!end || end == p) break;
    p = end;
    while (*p == '"') p++;
  }
  return n;
}

static uint8_t *read_file_all(const char *path, size_t *out_len) {
  FILE *f = fopen(path, "rb");
  if (!f) return NULL;
  if (fseek(f, 0, SEEK_END) != 0) { fclose(f); return NULL; }
  long sz = ftell(f);
  if (sz < 0) { fclose(f); return NULL; }
  fseek(f, 0, SEEK_SET);
  uint8_t *buf = (uint8_t *)malloc(sz > 0 ? (size_t)sz : 1u);
  if (!buf) { fclose(f); return NULL; }
  size_t nread = sz > 0 ? fread(buf, 1, (size_t)sz, f) : 0;
  fclose(f);
  if (sz > 0 && nread != (size_t)sz) { free(buf); return NULL; }
  *out_len = (size_t)sz;
  return buf;
}

int main(int argc, char **argv) {
  const char *backend = "jit";
  for (int i = 1; i < argc; i++) {
    if (strncmp(argv[i], "--backend=", 10) == 0) backend = argv[i] + 10;
  }
  int is_jit = (strcmp(backend, "interpreter") != 0);
  const char *kind = is_jit ? "jit" : "interpreter";

  uint8_t *wasm_buf = NULL;
  size_t wasm_len = 0;

  CwJitImage compiled_img;
  memset(&compiled_img, 0, sizeof(compiled_img));
  int has_image = 0;

  CwJit inst;
  memset(&inst, 0, sizeof(inst));
  int inst_active = 0;

  char line[65536];
  while (fgets(line, sizeof(line), stdin)) {
    char op[32] = {0};
    if (!json_str(line, "op", op, sizeof(op))) continue;

    if (strcmp(op, "info") == 0) {
      printf("{\"ok\":true,\"id\":\"cleverwasm\",\"version\":\"%s\",\"backend\":\"%s\",\"kind\":\"%s\",\"rss_bytes\":%llu,\"capabilities\":[\"compile\",\"instantiate\",\"call\",\"host_call\"]}\n",
             CW_VERSION, backend, kind, (unsigned long long)max_rss_bytes());
    } else if (strcmp(op, "compile") == 0) {
      char path[4096] = {0};
      json_str(line, "path", path, sizeof(path));

      /* Read module bytes before starting compile timer (PROTOCOL.md). */
      free(wasm_buf);
      wasm_buf = read_file_all(path, &wasm_len);
      if (!wasm_buf) {
        printf("{\"ok\":false,\"status\":\"failed\",\"error\":\"cannot open wasm\"}\n");
        fflush(stdout);
        continue;
      }

      if (inst_active) {
        inst.image = NULL;
        cw_jit_free(&inst);
        inst_active = 0;
      }
      if (has_image) {
        cw_jit_image_free(&compiled_img);
        memset(&compiled_img, 0, sizeof(compiled_img));
        has_image = 0;
      }

      CwJit tmp;
      if (cw_jit_init(&tmp, CW_JIT_DEFAULT_VM_WORDS, CW_MEM_BYTES) != 0) {
        printf("{\"ok\":false,\"status\":\"failed\",\"error\":\"cw_jit_init failed\"}\n");
        fflush(stdout);
        continue;
      }
      cw_jit_set_host_fn(&tmp, host_bench_cb, NULL);

      uint64_t t0 = now_ns();
      uint32_t rc = load_module(&tmp, wasm_buf, wasm_len);
      if (rc == 0 && is_jit) {
        if (cw_jit_image_build(&compiled_img, wasm_buf, wasm_len, tmp.vm, tmp.vm_words) != 0) {
          rc = compiled_img.status ? compiled_img.status : 22u;
        } else {
          has_image = 1;
        }
      }
      uint64_t dt = now_ns() - t0;
      cw_jit_free(&tmp);

      if (rc != 0) {
        printf("{\"ok\":false,\"status\":\"failed\",\"error\":\"%s (code %u)\"}\n", cw_err_str(rc), rc);
      } else {
        printf("{\"ok\":true,\"module_id\":\"m1\",\"time_ns\":%llu,\"rss_bytes\":%llu}\n",
               (unsigned long long)dt, (unsigned long long)max_rss_bytes());
      }
    } else if (strcmp(op, "instantiate") == 0) {
      if (!wasm_buf) {
        printf("{\"ok\":false,\"status\":\"failed\",\"error\":\"no compiled module\"}\n");
        fflush(stdout);
        continue;
      }
      char imports[64] = {0};
      json_str(line, "imports", imports, sizeof(imports));

      if (inst_active) {
        inst.image = NULL;
        cw_jit_free(&inst);
        inst_active = 0;
      }

      uint64_t t0 = now_ns();
      if (cw_jit_init(&inst, CW_JIT_DEFAULT_VM_WORDS, CW_MEM_BYTES) != 0) {
        printf("{\"ok\":false,\"status\":\"failed\",\"error\":\"cw_jit_init failed\"}\n");
        fflush(stdout);
        continue;
      }
      if (strcmp(imports, "host_bench") == 0) {
        cw_jit_set_host_fn(&inst, host_bench_cb, NULL);
      }
      uint32_t rc = load_module(&inst, wasm_buf, wasm_len);
      if (rc == 0 && is_jit && has_image) {
        inst.image = &compiled_img;
      }
      uint64_t dt = now_ns() - t0;

      if (rc != 0) {
        inst.image = NULL;
        cw_jit_free(&inst);
        printf("{\"ok\":false,\"status\":\"failed\",\"error\":\"%s (code %u)\"}\n", cw_err_str(rc), rc);
      } else {
        inst_active = 1;
        printf("{\"ok\":true,\"instance_id\":\"i1\",\"time_ns\":%llu,\"rss_bytes\":%llu}\n",
               (unsigned long long)dt, (unsigned long long)max_rss_bytes());
      }
    } else if (strcmp(op, "call") == 0) {
      if (!inst_active || !wasm_buf) {
        printf("{\"ok\":false,\"status\":\"failed\",\"error\":\"no active instance\"}\n");
        fflush(stdout);
        continue;
      }
      char exp[256] = {0};
      json_str(line, "export", exp, sizeof(exp));
      int samples = (int)json_int(line, "samples", 1);
      if (samples < 1) samples = 1;
      int warmup = (int)json_int(line, "warmup", 0);
      int repeat = (int)json_int(line, "repeat", 1);
      if (repeat < 1) repeat = 1;

      uint64_t raw_args[32] = {0};
      uint32_t argc_n = json_args(line, raw_args, 32);

      uint32_t func = clever_wasm_find_export(wasm_buf, wasm_len, inst.vm, inst.vm_words,
                                              (const uint8_t *)exp, strlen(exp));
      if (func == 0xFFFFFFFFu) {
        printf("{\"ok\":false,\"status\":\"failed\",\"error\":\"export not found\"}\n");
        fflush(stdout);
        continue;
      }

      uint64_t out_res[8] = {0};
      uint32_t out_nr = 0;
      uint32_t rc = 0;
      uint64_t fuel = is_jit ? 0ULL : UINT64_MAX;

#ifdef CW_ARCH_ARM64
      CwJitFn prepared;
      int use_prepared = (is_jit && cw_jit_prepare(&inst, func, &prepared) == 0);
#endif

      for (int w = 0; w < warmup && rc == 0; w++) {
#ifdef CW_ARCH_ARM64
        if (use_prepared) rc = cw_jit_call_fn(&inst, &prepared, raw_args, argc_n, out_res, &out_nr);
        else rc = cw_jit_call(&inst, func, raw_args, argc_n, fuel, out_res, &out_nr);
#else
        rc = cw_jit_call(&inst, func, raw_args, argc_n, fuel, out_res, &out_nr);
#endif
      }

      uint64_t *s_ns = (uint64_t *)malloc(sizeof(uint64_t) * (size_t)samples);
      if (!s_ns) {
        printf("{\"ok\":false,\"status\":\"failed\",\"error\":\"oom\"}\n");
        fflush(stdout);
        continue;
      }
      uint64_t first_ns = 0;
      for (int s = 0; s < samples && rc == 0; s++) {
        uint64_t t0 = now_ns();
        for (int k = 0; k < repeat && rc == 0; k++) {
#ifdef CW_ARCH_ARM64
          if (use_prepared) rc = cw_jit_call_fn(&inst, &prepared, raw_args, argc_n, out_res, &out_nr);
          else rc = cw_jit_call(&inst, func, raw_args, argc_n, fuel, out_res, &out_nr);
#else
          rc = cw_jit_call(&inst, func, raw_args, argc_n, fuel, out_res, &out_nr);
#endif
        }
        uint64_t dt = now_ns() - t0;
        if (s == 0) first_ns = dt;
        s_ns[s] = dt;
      }

      if (rc != 0) {
        printf("{\"ok\":false,\"status\":\"failed\",\"error\":\"%s (code %u)\"}\n", cw_err_str(rc), rc);
      } else {
        printf("{\"ok\":true,\"first_ns\":%llu,\"samples_ns\":[", (unsigned long long)first_ns);
        for (int s = 0; s < samples; s++) printf("%s%llu", s ? "," : "", (unsigned long long)s_ns[s]);
        printf("],\"rss_bytes\":%llu,\"results\":[", (unsigned long long)max_rss_bytes());
        for (uint32_t r = 0; r < out_nr && r < 8u; r++) {
          printf("%s\"%llu\"", r ? "," : "", (unsigned long long)out_res[r]);
        }
        printf("]}\n");
      }
      free(s_ns);
    } else if (strcmp(op, "drop") == 0) {
      if (inst_active) {
        inst.image = NULL;
        cw_jit_free(&inst);
        inst_active = 0;
      }
      printf("{\"ok\":true}\n");
    } else if (strcmp(op, "quit") == 0) {
      printf("{\"ok\":true}\n");
      fflush(stdout);
      break;
    }
    fflush(stdout);
  }

  if (inst_active) {
    inst.image = NULL;
    cw_jit_free(&inst);
  }
  if (has_image) {
    cw_jit_image_free(&compiled_img);
  }
  free(wasm_buf);
  return 0;
}
