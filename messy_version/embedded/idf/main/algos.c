#include "algos.h"
#include "vectors.h"

#define DECL(n)                                                              \
  int n##_bench_key_bytes(void);                                             \
  int n##_bench_npub_bytes(void);                                            \
  int n##_bench_abytes(void);                                                \
  int n##_bench_encrypt(unsigned char *, unsigned long long *,               \
                        const unsigned char *, unsigned long long,           \
                        const unsigned char *, unsigned long long,           \
                        const unsigned char *, const unsigned char *);       \
  int n##_bench_decrypt(unsigned char *, unsigned long long *,               \
                        const unsigned char *, unsigned long long,           \
                        const unsigned char *, unsigned long long,           \
                        const unsigned char *, const unsigned char *);

DECL(ascon) DECL(sipcon64) DECL(tinyjambu) DECL(xoodyak) DECL(giftcofb)
DECL(grain) DECL(sparkle) DECL(elephant) DECL(isap) DECL(photonbeetle)
DECL(romulus)

#define ENTRY(n)                                                             \
  { #n, n##_bench_key_bytes, n##_bench_npub_bytes, n##_bench_abytes,         \
    n##_bench_encrypt, n##_bench_decrypt, VEC_##n, (int)sizeof(VEC_##n) }

const alg_t ALGS[N_ALGS] = {
    ENTRY(ascon),    ENTRY(sipcon64), ENTRY(tinyjambu), ENTRY(xoodyak),
    ENTRY(giftcofb), ENTRY(grain),    ENTRY(sparkle),   ENTRY(elephant),
    ENTRY(isap),     ENTRY(photonbeetle), ENTRY(romulus),
};
