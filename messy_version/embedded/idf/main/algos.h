#pragma once
/* The 11 algorithms behind the five-function bench_* ABI of
 * software/bench/wrap/wrapper.c, each with its symbols renamed so they can
 * share one image (see cmake/alg.cmake). */
typedef int (*size_fn)(void);
typedef int (*enc_fn)(unsigned char *c, unsigned long long *clen,
                      const unsigned char *m, unsigned long long mlen,
                      const unsigned char *ad, unsigned long long adlen,
                      const unsigned char *npub, const unsigned char *k);
typedef int (*dec_fn)(unsigned char *m, unsigned long long *mlen,
                      const unsigned char *c, unsigned long long clen,
                      const unsigned char *ad, unsigned long long adlen,
                      const unsigned char *npub, const unsigned char *k);

typedef struct {
  const char *name;
  size_fn key_bytes, npub_bytes, abytes;
  enc_fn enc;
  dec_fn dec;
  const unsigned char *vec; /* x86 reference C||T for the fixed test inputs */
  int veclen;
} alg_t;

#define N_ALGS 11
extern const alg_t ALGS[N_ALGS];
