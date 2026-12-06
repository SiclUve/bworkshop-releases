/* Moteur Bolgrot : mêmes règles que rules.py (contrôlées l'une contre l'autre par tests/test_bolgrot.py). */
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#define W 31
#define N 961
#define MF 48
#define END 12
#ifdef _WIN32
#define EXPORT __declspec(dllexport)
#else
#define EXPORT __attribute__((visibility("default")))
#endif
typedef struct {
    int16_t player, nf, ng, pv, pa, dbl, turn;
    int16_t f[MF]; /* feux triés */
    int16_t g[12];
} State;
static uint8_t open_[N];
static const int OX[4] = {1, -1, 0, 0}, OY[4] = {0, 0, 1, -1}, GX[4] = {1, -1, 1, -1}, GY[4] = {1, -1, -1, 1};
static uint64_t zf[N], zg[N], zp[N];
static uint16_t rank_[2][N][N]; /* ordre d'attirance de chaque case vers chaque cible (normal, immobilisme) */

typedef struct { double k[4]; int f; } Key;
static int cmpk(const void *A, const void *B) {
    const Key *a = A, *b = B;
    for (int i = 0; i < 4; i++)
        if (a->k[i] != b->k[i]) return a->k[i] < b->k[i] ? -1 : 1;
    return a->f - b->f;
}
static void ranks(void) {
    static Key ks[N];
    for (int immo = 0; immo < 2; immo++)
        for (int t = 0; t < N; t++) {
            if (!open_[t]) continue;
            int tx = t % W, ty = t / W;
            for (int f = 0; f < N; f++) {
                int fx = f % W, fy = f / W, diff = fx - fy, dx = fx - tx, dy = fy - ty;
                double ang = atan2((double)(diff - (tx - ty)), -((fx + fy) - (tx + ty)) * 0.5);
                if (ang < 0) ang += 2 * 3.141592653589793;
                Key k = {{abs(dx) + abs(dy), 0, 0, 0}, f};
                if (immo) {
                    k.k[1] = dx >= 0 ? (dy < 0 ? 1 : 2) : (dy >= 0 ? 3 : 0);
                    k.k[2] = diff; k.k[3] = ang;
                } else if (tx < fx) { k.k[1] = ang; k.k[2] = diff; }
                else { k.k[1] = diff; k.k[2] = ang; }
                ks[f] = k;
            }
            qsort(ks, N, sizeof(Key), cmpk);
            for (int i = 0; i < N; i++) rank_[immo][t][ks[i].f] = i;
        }
}
EXPORT void bg_init(const uint8_t *cells) {
    memcpy(open_, cells, N);
    uint64_t x = 0x1234567ULL;
    for (int i = 0; i < 3 * N; i++) {
        x += 0x9E3779B97F4A7C15ULL;
        uint64_t z = x;
        z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
        z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
        (i < N ? zf : i < 2 * N ? zg : zp)[i % N] = z ^ (z >> 31);
    }
    ranks();
}
static int sg(int v) { return (v > 0) - (v < 0); }
static int sh(int i, int dx, int dy) {
    int x = i % W + dx, y = i / W + dy;
    if (x < 0 || x >= W || y < 0 || y >= W) return -1;
    return open_[y * W + x] ? y * W + x : -1;
}
static void pull(int f, int t, int *px, int *py) {
    int dx = t % W - f % W, dy = t / W - f / W;
    *px = abs(dx) >= abs(dy) ? sg(dx) : 0;
    *py = abs(dy) >= abs(dx) ? sg(dy) : 0;
}
static int dest(int f, int t) {
    int x, y;
    pull(f, t, &x, &y);
    return (x || y) ? sh(f, x, y) : -1;
}
static int near_(int a, int b) {
    int dx = abs(a % W - b % W), dy = abs(a / W - b / W);
    return (dx > dy ? dx : dy) == 1;
}
static void sortf(int16_t *f, int n) {
    for (int i = 1; i < n; i++) {
        int16_t v = f[i];
        int j = i;
        while (j && f[j - 1] > v) { f[j] = f[j - 1]; j--; }
        f[j] = v;
    }
}
static void attract(State *s, int t, int player, int immo, const uint8_t *pushed) {
    static __thread uint8_t occ[N];
    uint32_t ks[MF];
    const uint16_t *rk = rank_[immo][t];
    for (int i = 0; i < s->nf; i++) {
        int f = s->f[i], j = i;
        uint32_t k = ((uint32_t)rk[f] << 10 | f) + (pushed && !pushed[f] ? 1u << 24 : 0);
        occ[f] = 1;
        while (j && k < ks[j - 1]) { ks[j] = ks[j - 1]; j--; }
        ks[j] = k;
    }
    for (int i = 0; i < s->nf; i++) {
        int f = ks[i] & 1023, dx, dy, d = dest(f, t);
        s->f[i] = f;
        if (d < 0 || d == player || occ[d]) continue;
        pull(f, t, &dx, &dy);
        if (dx && dy) {
            int a = sh(f, dx, 0), b = sh(f, 0, dy);
            if (a < 0 || b < 0 || occ[a] || occ[b] || a == player || b == player) continue;
        }
        occ[f] = 0; occ[d] = 1; s->f[i] = d;
    }
    for (int i = 0; i < s->nf; i++) occ[s->f[i]] = 0;
    sortf(s->f, s->nf);
}
static int has(const State *s, int c) {
    for (int i = 0; i < s->nf; i++) if (s->f[i] == c) return 1;
    return 0;
}
EXPORT int bg_step(const State *in, int a, State *s) {
    if (a < 8 && (in->pa < 1 + (a >= 4) || (a >= 4 && in->dbl >= 2) || sh(in->player, OX[a & 3], OY[a & 3]) < 0)) return 0;
    *s = *in;
    if (a == END) {
        if (s->turn >= 6) s->pv--;
        if (s->pv <= 0) return 0;
        for (int i = 0; i < s->ng; i++)
            if (s->g[i] != s->player && !has(s, s->g[i])) {
                if (s->nf >= MF) return 0;
                s->f[s->nf++] = s->g[i];
            }
        sortf(s->f, s->nf);
        s->ng = 0; s->pa = 10; s->dbl = 0; s->turn++;
        return 1;
    }
    if (a >= 8) {
        if (s->pa < 1 || s->pv <= 5) return 0;
        int t = sh(s->player, GX[a - 8], GY[a - 8]);
        if (t < 0) return 0;
        attract(s, t, s->player, 1, NULL);
        s->pv -= 5; s->pa--;
        return 1;
    }
    int dbl = a >= 4, dx = OX[a & 3], dy = OY[a & 3], p0 = s->player;
    int mid = sh(p0, dx, dy);
    if (dbl && has(s, mid)) return 0;
    int t = dbl ? sh(mid, dx, dy) : mid;
    if (t < 0) return 0;
    int eat = has(s, t), nm = 0, org[8], dst[8];
    if (!eat) for (int i = 0; i < s->nf; i++) if (near_(s->f[i], t)) return 0;
    s->pv--;
    uint8_t pushed[N];
    if (eat) {
        s->pv++;
        int n = 0;
        for (int i = 0; i < s->nf; i++) if (s->f[i] != t) s->f[n++] = s->f[i];
        s->nf = n;
        for (int i = 0; i < n; i++)
            if (near_(s->f[i], t)) {
                int f = s->f[i], d = sh(f, sg(f % W - t % W), sg(f / W - t / W));
                if (d < 0 || d == p0 || d == t) return 0;
                org[nm] = f; dst[nm++] = d;
            }
        for (int i = 0; i < nm; i++) {
            for (int j = 0; j < i; j++) if (dst[i] == dst[j]) return 0;
            if (has(s, dst[i])) {
                int moving = 0;
                for (int j = 0; j < nm; j++) if (org[j] == dst[i]) moving = 1;
                if (!moving) return 0;
            }
        }
        if (nm) {
            memset(pushed, 0, N);
            for (int i = 0; i < s->nf; i++)
                for (int j = 0; j < nm; j++) if (s->f[i] == org[j]) { s->f[i] = dst[j]; break; }
            for (int j = 0; j < nm; j++) pushed[dst[j]] = 1;
        }
    }
    if (s->pv <= 0) return 0;
    if (s->nf) {
        static __thread uint8_t cl[N];
        int ds[MF], bad = 0;
        for (int i = 0; i < s->nf; i++) { ds[i] = dest(s->f[i], t); if (ds[i] >= 0) cl[ds[i]]++; }
        for (int i = 0; i < s->nf && !bad; i++) {
            if (eat && !dbl && ds[i] >= 0 && cl[ds[i]] >= 2 && (ds[i] == t || near_(ds[i], t))) bad = 1;
            if (ds[i] == t) {
                int px, py;
                if (cl[s->f[i]]) bad = 1;
                pull(s->f[i], t, &px, &py);
                if (dbl && px && py && (mid == sh(s->f[i], px, 0) || mid == sh(s->f[i], 0, py))) bad = 1;
            }
        }
        for (int j = 0; j < nm && !bad; j++) if (cl[org[j]] >= 2 && dest(dst[j], t) == org[j]) bad = 1;
        for (int i = 0; i < s->nf; i++) if (ds[i] >= 0) cl[ds[i]] = 0;
        if (bad) return 0;
    }
    s->player = t; s->pa -= 1 + dbl; s->dbl += dbl;
    attract(s, t, t, 0, nm ? pushed : NULL);
    return 1;
}
static uint64_t hash(const State *s) {
    uint64_t h = zp[s->player] + (uint64_t)(s->pa * 8 + s->dbl) * 0x9E3779B97F4A7C15ULL;
    for (int i = 0; i < s->nf; i++) h ^= zf[s->f[i]];
    for (int i = 0; i < s->ng; i++) h ^= zg[s->g[i]];
    return h;
}
#include "search.h"
