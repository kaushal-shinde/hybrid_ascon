/*
 * ESP32-C6: run each of the 11 AEAD algorithms, encrypting or decrypting the same
 * text (a paragraph, repeated; message size and run length are set on the command
 * line) in a loop, so a USB-C power meter on the board's supply sees a steady load.
 * Which algorithm and direction runs is chosen by typing a command over the native
 * USB serial port; a run stops itself (or type `stop`).
 *
 * Two tasks:
 *   console  (priority 6)  reads typed lines, mostly blocked, never starved
 *   workload (priority 5)  does the work; a tight loop, so it must sit below
 *                          the console task or typed commands would never run
 * The console only posts a request (mode + algorithm + a sequence number); the
 * workload task applies it between calls, so a `stop` takes effect within one
 * call (a few ms to ~1 s for the slowest designs).
 *
 * Nothing here is a measurement of power. The meter is read by hand.
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "driver/usb_serial_jtag.h"
#include "driver/usb_serial_jtag_vfs.h"
#include "esp_cpu.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "sdkconfig.h"

#include "algos.h"
#include "prng.h" /* security/src/prng.h, shared with the security harness */

#define MSGLEN 4096   /* default message size, and the size `stats` uses     */
#define MAXLEN 16384  /* largest message a command may ask for (buffer size)  */
/* `<algo> enc|dec [size] [seconds]`: with no seconds, a run is CHUNKS calls of
 * `size` bytes (default 100 x 4096 = 409,600 B, roughly 90 s for the slowest
 * design, elephant at ~35,200 cyc/B and 160 MHz, from results/cycles_esp32c6.log)
 * and stops by itself. With seconds, it runs that long instead. */
#define CHUNKS 100
#define MAXSECS 3600
/* `sim <algo> enc|dec`: the second, fixed set -- SIM_CALLS calls of SIM_SIZE
 * bytes, enc and dec run separately. Leaves the command above untouched. */
#define SIM_SIZE 1500
#define SIM_CALLS 10000     /* default; `sim <algo> enc|dec N` overrides it */
#define SIM_MAXCALLS 10000000
#define TEXT_SEED 0x20261015ULL /* now seeds only the key and nonce */

/* ChipWhisperer trigger: with -DCW_TRIGGER_GPIO=2 (or any GPIO number), that pin
 * goes high just before each enc/dec call and low just after. Off by default,
 * so the meter benchmark is unchanged. */
#ifdef CW_TRIGGER_GPIO
#include "driver/gpio.h"
#define TRIG_INIT() do { gpio_reset_pin(CW_TRIGGER_GPIO); \
                         gpio_set_direction(CW_TRIGGER_GPIO, GPIO_MODE_OUTPUT); \
                         gpio_set_level(CW_TRIGGER_GPIO, 0); } while (0)
#define TRIG_HI() gpio_set_level(CW_TRIGGER_GPIO, 1)
#define TRIG_LO() gpio_set_level(CW_TRIGGER_GPIO, 0)
#else
#define TRIG_INIT() ((void)0)
#define TRIG_HI() ((void)0)
#define TRIG_LO() ((void)0)
#endif

/* The plaintext: this paragraph, repeated to fill MAXLEN bytes. */
static const char PARAGRAPH[] =
    "Lightweight cryptography protects the data that small, battery-powered "
    "devices collect and send. A sensor node on a farm, a smart meter in a "
    "home, or a tag on a shipping crate has little memory and very little "
    "energy to spare, yet the readings it reports must stay secret and must "
    "not be altered on the way. Authenticated encryption with associated data "
    "solves both problems at once: it hides the message and attaches a tag "
    "that lets the receiver detect any change. This test encrypts and then "
    "decrypts this very paragraph, over and over, so that the power drawn by "
    "each algorithm can be read from a meter. ";

static unsigned char msg[MAXLEN];           /* the paragraph, repeated    */
static unsigned char ct[MAXLEN + 64];       /* ciphertext || tag          */
static unsigned char pt[MAXLEN + 64];       /* decrypted text             */
static unsigned char key[64], npub[64];     /* sized per algorithm at use */
static const unsigned char ad0[1] = {0};    /* associated data: none      */

typedef enum { M_IDLE, M_BUSY, M_ENC, M_DEC, M_STATS, M_CHECK, M_CLOCK } rmode_t;

/* console -> workload request, applied when g_seq changes */
static volatile rmode_t g_mode = M_IDLE;
static volatile int g_alg = -1;
static volatile uint32_t g_size = MSGLEN; /* message bytes per call           */
static volatile uint32_t g_secs = 0;      /* 0: g_calls calls, else this long */
static volatile uint32_t g_calls = CHUNKS;/* calls per run when g_secs is 0   */
static volatile uint32_t g_seq = 0;

static void request(rmode_t m, int alg, uint32_t size, uint32_t secs, uint32_t calls) {
  g_calls = calls;
  g_mode = m;
  g_alg = alg;
  g_size = size;
  g_secs = secs;
  __atomic_store_n(&g_seq, g_seq + 1, __ATOMIC_RELEASE);
}

static int find_alg(const char *name) {
  for (int i = 0; i < N_ALGS; ++i)
    if (strcmp(name, ALGS[i].name) == 0) return i;
  return -1;
}

static uint32_t fnv1a(const unsigned char *p, size_t n) {
  uint32_t h = 2166136261u;
  while (n--) { h ^= *p++; h *= 16777619u; }
  return h;
}

static void init_data(void) {
  prng_t r;
  prng_seed(&r, TEXT_SEED);
  for (int i = 0; i < MAXLEN; ++i)
    msg[i] = (unsigned char)PARAGRAPH[i % (sizeof PARAGRAPH - 1)];
  prng_bytes(&r, key, sizeof key);
  prng_bytes(&r, npub, sizeof npub);
}

/* ---------------------------------------------------------------- a run --- */

/* Encrypt once, decrypt it back, and demand the text returns intact. A run is
 * refused if this fails, so a meter reading is never taken on a broken port. */
static int prepare(const alg_t *A, uint32_t size, unsigned long long *clen_out) {
  unsigned long long clen = 0, plen = 0;
  int tag = A->abytes();
  if (A->key_bytes() > 64 || A->npub_bytes() > 64) {
    printf("ERROR %s: key/nonce larger than the 64-byte buffers\r\n", A->name);
    return -1;
  }
  if (A->enc(ct, &clen, msg, size, ad0, 0, npub, key) != 0 ||
      clen != (unsigned long long)size + tag) {
    printf("ERROR %s: encrypt failed (clen=%llu)\r\n", A->name, clen);
    return -1;
  }
  memset(pt, 0, size);
  if (A->dec(pt, &plen, ct, clen, ad0, 0, npub, key) != 0 || plen != size ||
      memcmp(pt, msg, size) != 0) {
    printf("ERROR %s: decrypt(encrypt(text)) != text -- refusing to run\r\n",
           A->name);
    return -1;
  }
  *clen_out = clen;
  return 0;
}

static void announce(const char *what, const alg_t *A, uint32_t size, uint32_t secs,
                     uint32_t ncalls) {
  if (A) {
    printf("RUNNING %s %s  text=%u B key=%d npub=%d tag=%d  free_heap=%u  ",
           A->name, what, (unsigned)size, A->key_bytes(), A->npub_bytes(), A->abytes(),
           (unsigned)esp_get_free_heap_size());
    if (secs) printf("for %u s\r\n", (unsigned)secs);
    else printf("for %u calls\r\n", (unsigned)ncalls);
  } else
    printf("RUNNING %s\r\n", what);
}

static void finish(rmode_t m, const alg_t *A, uint32_t size, uint64_t calls, int64_t t0) {
  if (m != M_ENC && m != M_DEC && m != M_BUSY) return;
  double secs = (esp_timer_get_time() - t0) / 1e6;
  if (m == M_BUSY)
    printf("DONE busy: %.1f s\r\n", secs);
  else
    printf("DONE %s %s: %llu B (%llu calls of %u B) in %.2f s = %.1f KiB/s\r\n",
           A->name, m == M_ENC ? "enc" : "dec", (unsigned long long)calls * size,
           (unsigned long long)calls, (unsigned)size, secs,
           (double)calls * size / 1024.0 / secs);
}

/* -------------------------------------------------- one-shot diagnostics --- */

static uint32_t best_of(const alg_t *A, int decrypt, int n) {
  unsigned long long l = 0;
  uint32_t best = UINT32_MAX;
  for (int i = 0; i < n + 2; ++i) { /* two warm-up calls, not counted */
    uint32_t c0 = esp_cpu_get_cycle_count();
    if (decrypt) A->dec(pt, &l, ct, MSGLEN + A->abytes(), ad0, 0, npub, key);
    else A->enc(ct, &l, msg, MSGLEN, ad0, 0, npub, key);
    uint32_t c1 = esp_cpu_get_cycle_count();
    if (i >= 2 && c1 - c0 < best) best = c1 - c0;
  }
  return best;
}

static void do_stats(const alg_t *A) {
  unsigned long long clen;
  if (prepare(A, MSGLEN, &clen)) return;
  uint32_t e = best_of(A, 0, 8), d = best_of(A, 1, 8);
  printf("STATS %s  best of 8, %d B: enc %lu cycles = %.2f cyc/B   dec %lu "
         "cycles = %.2f cyc/B\r\n",
         A->name, MSGLEN, (unsigned long)e, (double)e / MSGLEN,
         (unsigned long)d, (double)d / MSGLEN);
}

/* Fixed inputs identical to embedded/tools/gen_vectors.c; compare C||T with the
 * x86 reference byte for byte, then decrypt the reference and compare text. */
static void do_check(void) {
  unsigned char k[64], n[64], ad[16], m[32], c[128], p[128];
  unsigned long long cl = 0, pl = 0;
  int bad = 0;
  for (int i = 0; i < 64; ++i) { k[i] = (unsigned char)i; n[i] = (unsigned char)(0x10 + i); }
  for (int i = 0; i < 16; ++i) ad[i] = (unsigned char)(0x20 + i);
  for (int i = 0; i < 32; ++i) m[i] = (unsigned char)(0x30 + i);
  for (int a = 0; a < N_ALGS; ++a) {
    const alg_t *A = &ALGS[a];
    int ok_e = 0, ok_d = 0;
    memset(c, 0, sizeof c);
    A->enc(c, &cl, m, 32, ad, 16, n, k);
    ok_e = ((int)cl == A->veclen && memcmp(c, A->vec, A->veclen) == 0);
    memset(p, 0, sizeof p);
    ok_d = (A->dec(p, &pl, A->vec, A->veclen, ad, 16, n, k) == 0 && pl == 32 &&
            memcmp(p, m, 32) == 0);
    printf("CHECK %-13s enc %s  dec %s\r\n", A->name, ok_e ? "PASS" : "FAIL",
           ok_d ? "PASS" : "FAIL");
    bad += !(ok_e && ok_d);
  }
  printf(bad ? "CHECK: %d algorithm(s) FAILED against the x86 reference\r\n"
             : "CHECK: all %d match the x86 reference byte for byte\r\n",
         bad ? bad : N_ALGS);
}

/* Cycle counter against the microsecond timer: 160 MHz means 160 cycles/us. */
static void do_clock(void) {
  int64_t t0 = esp_timer_get_time();
  uint32_t c0 = esp_cpu_get_cycle_count();
  while (esp_timer_get_time() - t0 < 1000000) { }
  uint32_t c1 = esp_cpu_get_cycle_count();
  int64_t us = esp_timer_get_time() - t0;
  printf("CLOCK %lu cycles in %lld us = %.2f MHz (configured %d MHz)\r\n",
         (unsigned long)(c1 - c0), (long long)us, (double)(c1 - c0) / us,
         CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ);
}

/* ------------------------------------------------------- workload task --- */

/* Has this run used up its calls, or its seconds? */
static int run_over(uint32_t secs, uint64_t calls, uint32_t ncalls, uint32_t tmask,
                    int64_t t0) {
  if (!secs) return calls == ncalls;
  if (calls & tmask) return 0;
  return esp_timer_get_time() - t0 >= (int64_t)secs * 1000000;
}

static void workload(void *arg) {
  (void)arg;
  uint32_t seen = 0;
  rmode_t mode = M_IDLE;
  const alg_t *A = NULL;
  uint64_t calls = 0;
  int64_t t0 = 0;
  uint32_t size = MSGLEN, secs = 0, tmask = 0, ncalls = CHUNKS;
  unsigned long long clen = 0, plen = 0;

  for (;;) {
    uint32_t s = __atomic_load_n(&g_seq, __ATOMIC_ACQUIRE);
    if (s != seen) {
      seen = s;
      finish(mode, A, size, calls, t0);
      mode = g_mode;
      A = g_alg >= 0 ? &ALGS[g_alg] : NULL;
      size = g_size;
      secs = g_secs;
      ncalls = g_calls;
      tmask = size >= 1024 ? 0 : 255; /* tiny calls: read the clock every 256th */
      calls = 0;
      switch (mode) {
        case M_ENC:
        case M_DEC:
          if (prepare(A, size, &clen)) { mode = M_IDLE; break; }
          announce(mode == M_ENC ? "enc" : "dec", A, size, secs, ncalls);
          t0 = esp_timer_get_time();
          break;
        case M_BUSY: announce("busy (no crypto)", NULL, 0, 0, 0); t0 = esp_timer_get_time(); break;
        case M_STATS: do_stats(A); mode = M_IDLE; break;
        case M_CHECK: do_check(); mode = M_IDLE; break;
        case M_CLOCK: do_clock(); mode = M_IDLE; break;
        case M_IDLE: printf("IDLE\r\n"); break;
      }
    }

    switch (mode) {
      case M_ENC:
        TRIG_HI();
        A->enc(ct, &clen, msg, size, ad0, 0, npub, key);
        TRIG_LO();
        if (run_over(secs, ++calls, ncalls, tmask, t0)) { finish(mode, A, size, calls, t0); mode = M_IDLE; printf("IDLE\r\n"); }
        break;
      case M_DEC:
        TRIG_HI();
        int dec_rc = A->dec(pt, &plen, ct, clen, ad0, 0, npub, key);
        TRIG_LO();
        if (dec_rc != 0 || plen != size) {
          printf("ERROR %s: decrypt rejected the ciphertext -- stopping\r\n", A->name);
          mode = M_IDLE;
          break;
        }
        if (run_over(secs, ++calls, ncalls, tmask, t0)) { finish(mode, A, size, calls, t0); mode = M_IDLE; printf("IDLE\r\n"); }
        break;
      case M_BUSY: {
        volatile uint32_t x = 1;
        for (int i = 0; i < 200000; ++i) x = x * 1664525u + 1013904223u;
        calls++;
        break;
      }
      default: vTaskDelay(pdMS_TO_TICKS(20)); break; /* idle: let the core sleep */
    }
  }
}

/* -------------------------------------------------------- console task --- */

static void help(void) {
  printf("\r\ncommands:\r\n"
         "  <algo> enc|dec [size] [secs]  run on `size`-byte messages (default 4096, max %d):\r\n"
         "                            100 calls, or `secs` seconds if given; then stop (or type stop)\r\n"
         "  sim <algo> enc|dec [N]    fixed set: N calls (default %d) of %d B, then stop\r\n"
         "  stop | idle               stop the run; CPU idles (meter baseline)\r\n"
         "  busy                      tight loop, no crypto (can the meter see any load?)\r\n"
         "  stats <algo>              cycles/byte for enc and dec (not for the meter run)\r\n"
         "  check                     all 11 vs the x86 reference, byte for byte\r\n"
         "  clock                     cycle counter vs microsecond timer\r\n"
         "  list | help\r\n"
         "algos:", MAXLEN, SIM_CALLS, SIM_SIZE);
  for (int i = 0; i < N_ALGS; ++i) printf(" %s", ALGS[i].name);
  printf("\r\n");
}

static void handle(char *line) {
  char *tok[4];
  int n = 0;
  for (char *p = strtok(line, " \t"); p && n < 4; p = strtok(NULL, " \t")) tok[n++] = p;
  if (n == 0) return;

  if (!strcmp(tok[0], "help") || !strcmp(tok[0], "list")) help();
  else if (!strcmp(tok[0], "sim") && (n == 3 || n == 4) && find_alg(tok[1]) >= 0 &&
           (!strcmp(tok[2], "enc") || !strcmp(tok[2], "dec"))) {
    uint32_t calls = SIM_CALLS;
    char *end;
    if (n == 4) {
      calls = (uint32_t)strtoul(tok[3], &end, 10);
      if (*end || calls < 1 || calls > SIM_MAXCALLS) {
        printf("N must be 1..%d\r\n", SIM_MAXCALLS);
        return;
      }
    }
    request(tok[2][0] == 'e' ? M_ENC : M_DEC, find_alg(tok[1]), SIM_SIZE, 0, calls);
  }
  else if (!strcmp(tok[0], "stop") || !strcmp(tok[0], "idle")) request(M_IDLE, -1, MSGLEN, 0, CHUNKS);
  else if (!strcmp(tok[0], "busy")) request(M_BUSY, -1, MSGLEN, 0, CHUNKS);
  else if (!strcmp(tok[0], "check")) request(M_CHECK, -1, MSGLEN, 0, CHUNKS);
  else if (!strcmp(tok[0], "clock")) request(M_CLOCK, -1, MSGLEN, 0, CHUNKS);
  else if (!strcmp(tok[0], "stats") && n == 2 && find_alg(tok[1]) >= 0)
    request(M_STATS, find_alg(tok[1]), MSGLEN, 0, CHUNKS);
  else if (n >= 2 && find_alg(tok[0]) >= 0 &&
           (!strcmp(tok[1], "enc") || !strcmp(tok[1], "encrypt") ||
            !strcmp(tok[1], "dec") || !strcmp(tok[1], "decrypt"))) {
    uint32_t size = MSGLEN, secs = 0;
    char *end;
    if (n >= 3) {
      size = (uint32_t)strtoul(tok[2], &end, 10);
      if (*end || size < 1 || size > MAXLEN) {
        printf("size must be 1..%d bytes\r\n", MAXLEN);
        return;
      }
    }
    if (n == 4) {
      secs = (uint32_t)strtoul(tok[3], &end, 10);
      if (*end || secs < 1 || secs > MAXSECS) {
        printf("seconds must be 1..%d\r\n", MAXSECS);
        return;
      }
    }
    request(tok[1][0] == 'e' ? M_ENC : M_DEC, find_alg(tok[0]), size, secs, CHUNKS);
  } else printf("unknown command (type help)\r\n");
}

static void console(void *arg) {
  (void)arg;
  char line[64];
  int n = 0;
  printf("> ");
  for (;;) {
    int c = getchar();
    if (c == EOF) { vTaskDelay(pdMS_TO_TICKS(10)); continue; }
    if (c == '\r' || c == '\n') {
      printf("\r\n");
      line[n] = 0;
      handle(line);
      n = 0;
      printf("> ");
    } else if ((c == 0x7f || c == 0x08) && n > 0) {
      n--;
      printf("\b \b");
    } else if (c >= 0x20 && c < 0x7f && n < (int)sizeof line - 1) {
      line[n++] = (char)c;
      putchar(c);
    }
  }
}

void app_main(void) {
  setvbuf(stdout, NULL, _IONBF, 0);
  usb_serial_jtag_driver_config_t cfg = USB_SERIAL_JTAG_DRIVER_CONFIG_DEFAULT();
  usb_serial_jtag_driver_install(&cfg); /* may already be installed: ignore */
  usb_serial_jtag_vfs_use_driver();     /* blocking, interrupt-driven stdin   */

  init_data();
  TRIG_INIT();
  printf("\r\n=== AEAD power-meter firmware, ESP32-C6, %d MHz, %s ===\r\n",
         CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ,
#ifdef __OPTIMIZE__
         "optimised build"
#else
         "NOT optimised -- do not use for results"
#endif
  );
  printf("text: default %d B (paragraph of %d B, repeated), FNV-1a 0x%08x\r\n", MSGLEN,
         (int)(sizeof PARAGRAPH - 1), (unsigned)fnv1a(msg, MSGLEN));
  printf("first 60: %.60s\r\n", (const char *)msg);
  printf("type help for commands\r\n");

  xTaskCreate(workload, "work", 16384, NULL, 5, NULL);
  xTaskCreate(console, "cons", 6144, NULL, 6, NULL);
}
