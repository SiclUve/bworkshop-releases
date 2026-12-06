/* Furye (Dofus Turquoise) : regles, deplacements supposes des monstres et recherche d'un tour.
   Plateau : 10 rangees (0 = rangee rouge, 9 = globes) de 5 colonnes, case = rangee * 5 + colonne. */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#ifdef _WIN32
#define EXPORT __declspec(dllexport)
#else
#define EXPORT __attribute__((visibility("default")))
#endif
#define ROWS 10
#define N 50
#define MAXU 60

enum { CYANOG, GOEMUS, KELPE, NORIE, VERAK, GLOBE, VENTRUE, DEVORANTE, PIQUANTE, OSSEUSE, FURYE };
enum { S_RAPPEL = 5, S_SOURCE, S_AFFAIBLIR, S_COMPRESSION, S_LARME, NSPELL };

typedef struct {
    int8_t type, imp, cell, sub;      /* sub : globe -> esprit qu'il invoque ; Cyanog -> tours deja joues */
    int16_t hp;
    int8_t ttl, weak, slow, born;     /* ttl : fin d'une amelioration ; slow : PM retires ; born : tour d'invocation */
} Unit;

typedef struct {
    int16_t turn, pa, n, over;        /* over : 1 gagne, -1 perdu */
    int8_t ready[NSPELL], pad[2];     /* tour a partir duquel le sort est pret */
    Unit u[MAXU];
} State;

static const int COST[NSPELL] = {3, 4, 3, 3, 4, 1, 2, 3, 4, 1};
static const int CD[NSPELL] = {3, 3, 3, 2, 2, 2, 2, 2, 3, 0};
static const int HP0[11] = {50, 50, 30, 1, 100, 100, 20, 40, 80, 200, 500};
static const int HP1[5] = {100, 100, 50, 1, 300};
static const int PM[11] = {0, 0, 0, 0, 0, 0, 3, 3, 4, 3, 5};
static const int DMG[11] = {0, 0, 0, 0, 0, 0, 20, 30, 0, 40, 0};
static const int8_t GCOL[5] = {GOEMUS, NORIE, KELPE, CYANOG, VERAK};
static const int8_t WAVE[16][3] = {           /* tours 1, 3, 5 ... 31 */
    {6, 0, 0}, {6, 0, 0}, {6, 7, 0}, {6, 7, 0}, {6, 6, 7}, {8, 6, 0}, {6, 7, 0}, {7, 8, 0}, {7, 7, 0}, {7, 7, 8},
    {9, 7, 0}, {7, 8, 0}, {8, 9, 0}, {8, 8, 0}, {8, 8, 9}, {10, 0, 0}};
static const int8_t PAIR[5][2] = {{2, 3}, {3, 1}, {1, 4}, {4, 0}, {0, 2}};

static __thread uint64_t rs = 88172645463325252ULL;
static inline uint32_t rnd(void) { rs ^= rs << 13; rs ^= rs >> 7; rs ^= rs << 17; return (uint32_t)(rs >> 21); }
static void seed(uint64_t s) { rs = (s + 1) * 0x9E3779B97F4A7C15ULL; if (!rs) rs = 1; rnd(); rnd(); rnd(); }

static inline int foe(int t) { return t >= VENTRUE; }
static inline int ab(int x) { return x < 0 ? -x : x; }
static inline int dist(int a, int b) { return ab(a / 5 - b / 5) + ab(a % 5 - b % 5); }

static void grid(const State *s, int8_t *g) {
    memset(g, -1, N);
    for (int i = 0; i < s->n; i++) if (s->u[i].hp > 0) g[s->u[i].cell] = i;
}
static void compact(State *s) {
    int k = 0;
    for (int i = 0; i < s->n; i++) if (s->u[i].hp > 0) s->u[k++] = s->u[i];
    memset(s->u + k, 0, (MAXU - k) * sizeof(Unit));
    s->n = k;
}
static void end_check(State *s) {
    int g = 0;
    for (int i = 0; i < s->n; i++) {
        if (s->u[i].hp > 0 && s->u[i].type == GLOBE) g++;
        if (s->u[i].hp <= 0 && s->u[i].type == FURYE && !s->over) s->over = 1;
    }
    if (!g && !s->over) s->over = -1;
}

static void hit(State *s, int i, int d);
static void blast(State *s, int imp, int cell) {
    for (int i = 0; i < s->n; i++) {
        Unit *e = &s->u[i];
        if (e->hp <= 0 || !foe(e->type) || dist(e->cell, cell) > 2) continue;
        if (e->type != OSSEUSE) hit(s, i, imp ? 30 : 10);
        if (imp && e->hp > 0 && e->type != FURYE && e->hp * 2 < HP0[e->type]) e->hp = 0;
    }
}
static void die(State *s, int i) {
    Unit *u = &s->u[i];
    u->hp = 0;
    if (u->type == NORIE) blast(s, u->imp, u->cell);
}
static void hit(State *s, int i, int d) {
    Unit *u = &s->u[i];
    if (u->hp <= 0 || d <= 0) return;
    if (!foe(u->type))                              /* Verak ameliore : prend les coups de ses voisins */
        for (int k = 0; k < s->n; k++) {
            Unit *v = &s->u[k];
            if (k != i && v->hp > 0 && v->type == VERAK && v->imp && dist(v->cell, u->cell) == 1
                && !(u->type == VERAK && u->imp)) { u = v; i = k; break; }
        }
    if (u->hp <= d) die(s, i); else u->hp -= d;
}

/* ---- tour du joueur ---- */
static int legal(const State *s, int sp, int cell, const int8_t *g) {
    if (s->over || s->pa < COST[sp] || s->turn < s->ready[sp]) return 0;
    int i = cell >= 0 && cell < N ? g[cell] : -1;
    if (sp <= VERAK) {
        if (cell < 5 || cell >= 45 || i >= 0 || s->n >= MAXU - 6) return 0;
        for (int k = 0; k < s->n; k++) if (s->u[k].type == GLOBE && s->u[k].sub == sp && s->u[k].hp > 0) return 1;
        return 0;
    }
    if (sp == S_COMPRESSION) return 1;
    if (i < 0) return 0;
    const Unit *u = &s->u[i];
    if (sp == S_RAPPEL || sp == S_SOURCE) return u->type <= VERAK && !u->imp;
    if (sp == S_AFFAIBLIR) return foe(u->type) && u->type != FURYE;
    return sp == S_LARME && u->type == FURYE;
}
static void cast(State *s, int sp, int cell, const int8_t *g) {
    s->pa -= COST[sp];
    s->ready[sp] = s->turn + CD[sp];
    if (sp <= VERAK) {
        Unit *u = &s->u[s->n++];
        memset(u, 0, sizeof *u);
        u->type = sp; u->cell = cell; u->hp = HP0[sp]; u->born = s->turn;
        return;
    }
    if (sp == S_COMPRESSION) { for (int k = 0; k < S_COMPRESSION; k++) s->ready[k] = s->turn; return; }
    Unit *u = &s->u[g[cell]];
    if (sp == S_RAPPEL) { u->hp = 0; s->pa += 4; compact(s); }
    else if (sp == S_SOURCE) { u->imp = 1; u->hp = HP1[u->type]; u->ttl = s->turn + 2; u->sub = 0; }
    else if (sp == S_AFFAIBLIR) {
        u->weak = 1;
        if (u->type != OSSEUSE) { hit(s, g[cell], 3 * s->turn); compact(s); }
    } else { u->hp = 0; s->over = 1; }
}

/* ---- esprits ---- */
static void spirits(State *s) {
    for (int i = 0; i < s->n; i++) {
        Unit *u = &s->u[i];
        if (u->hp <= 0) continue;
        if (u->type == CYANOG || u->type == GOEMUS) {
            int st = u->sub > 2 ? 2 : u->sub;
            int d = u->type == CYANOG ? (u->imp ? 20 + 10 * st : 6 + 2 * st) : (u->imp ? 9 : 2);
            if (u->type == CYANOG && u->sub < 2) u->sub++;
            for (int k = 0; k < s->n; k++) {
                Unit *e = &s->u[k];
                if (e->hp <= 0 || !foe(e->type) || e->type == OSSEUSE) continue;
                if (e->cell / 5 != u->cell / 5 && e->cell % 5 != u->cell % 5) continue;
                hit(s, k, d);
                if (u->type == GOEMUS && e->hp > 0) e->slow++;
            }
        }
    }
}

/* ---- monstres ---- */
static const int DR[4] = {-1, 1, 0, 0}, DC[4] = {0, 0, -1, 1};
static inline int nb(int c, int d) {
    int r = c / 5 + DR[d], k = c % 5 + DC[d];
    return r < 0 || r >= ROWS || k < 0 || k >= 5 ? -1 : r * 5 + k;
}
/* Ecarts de regles pour eprouver le solveur (tests) : 8 pas de tacle, 16 Norie ignoree, 32 un PM de plus, 64 monstres 1,5 x PV. */
static __thread int odd = 0;
static int tackled(const State *s, const int8_t *g, int c) {
    if (odd & 8) return 0;
    for (int d = 0; d < 4; d++) { int x = nb(c, d); if (x >= 0 && g[x] >= 0 && s->u[g[x]].type == VERAK && s->u[g[x]].hp > 0) return 1; }
    return 0;
}
static void bfs(const State *s, const int8_t *g, int c, int8_t *D, int8_t *P) {
    int q[N], a = 0, b = 0;
    memset(D, -1, N);
    D[c] = 0; P[c] = -1; q[b++] = c;
    while (a < b) {
        int x = q[a++];
        if (tackled(s, g, x)) continue;              /* colle a un Verak : on n'en repart pas */
        int o = rnd() & 3;
        for (int k = 0; k < 4; k++) {
            int y = nb(x, (k + o) & 3);
            if (y >= 0 && D[y] < 0 && g[y] < 0) { D[y] = D[x] + 1; P[y] = x; q[b++] = y; }
        }
    }
}
/* Choisit cible + case d'ou l'attaquer ; renvoie l'indice de la cible ou -1. */
static int choose(const State *s, const int8_t *D, int pm, int ai, int *from) {
    int best = -1; float bv = 1e9f;
    for (int i = 0; i < s->n; i++) {
        const Unit *t = &s->u[i];
        if (t->hp <= 0 || foe(t->type) || ((odd & 16) && t->type == NORIE)) continue;
        int bd = 99, bc = -1;
        for (int d = 0; d < 4; d++) {
            int x = nb(t->cell, d);
            if (x >= 0 && D[x] >= 0 && (D[x] < bd || (D[x] == bd && (rnd() & 1)))) { bd = D[x]; bc = x; }
        }
        if (bc < 0) continue;
        float v = bd;
        if (ai == 1 && bd <= pm) v = 0;
        if (ai == 2 && bd <= pm) v = t->hp / 1000.f - 1;
        if (ai == 3 && t->type != GLOBE) v += 3;
        v += (rnd() & 1023) / 4096.f;
        if (ai == 2 && bd <= pm) v = t->hp / 1000.f - 1 + (rnd() & 1023) / 4.e6f;
        if (v < bv) { bv = v; best = i; *from = bc; }
    }
    return best;
}
static int walk(State *s, int8_t *g, int i, const int8_t *P, const int8_t *D, int to, int pm) {
    while (D[to] > pm) to = P[to];
    int c = s->u[i].cell;
    if (to != c) { g[c] = -1; g[to] = i; s->u[i].cell = to; }
    return D[to];
}
static void strike(State *s, int8_t *g, int i, int t, int mult) {
    Unit *m = &s->u[i], *v = &s->u[t];
    int a = m->cell, b = v->cell, dr = b / 5 - a / 5, dc = b % 5 - a % 5, d = DMG[m->type] * mult;
    int r2 = b / 5 + dr, c2 = b % 5 + dc, beh = r2 >= 0 && r2 < ROWS && c2 >= 0 && c2 < 5 ? r2 * 5 + c2 : -1;
    if (m->type == PIQUANTE || m->type == FURYE) die(s, t);
    else if (m->type == DEVORANTE) {
        int o = beh >= 0 ? g[beh] : -1;
        hit(s, t, d);
        if (o >= 0 && !foe(s->u[o].type)) hit(s, o, d);
    } else if (m->type == VENTRUE) {
        hit(s, t, d);
        if (v->hp > 0 && v->type != GLOBE)
            for (int k = 0; k < 2; k++) {
                int r = v->cell / 5 + dr, c = v->cell % 5 + dc, x = r * 5 + c;
                if (r < 0 || r >= ROWS || c < 0 || c >= 5 || g[x] >= 0) break;
                g[v->cell] = -1; v->cell = x; g[x] = t;
                if (x < 5) { if (v->type != NORIE) v->hp = 0; else v->hp = 0; break; }
            }
    }
    grid(s, g);
}
static void monster(State *s, int i, int ai) {
    int8_t g[N], D[N], P[N];
    Unit *m = &s->u[i];
    if (m->hp <= 0) return;
    grid(s, g);
    int furye = m->type == FURYE, pm = PM[m->type] - (furye ? 0 : m->slow), hits = furye ? 2 : m->type == OSSEUSE ? 0 : 1;
    int boost = s->turn >= 31 ? s->turn - 30 : 0, mult = 1 + boost - (m->weak ? 1 : 0);
    if (odd & 32) pm++;
    if (pm < 0) pm = 0;
    for (int k = 0; k < 4 && m->hp > 0 && !s->over; k++) {
        int from = 0;
        bfs(s, g, m->cell, D, P);
        int t = choose(s, D, hits ? pm : -1, ai, &from);
        if (t < 0) {                                  /* chemin bouche : se rapprocher des globes */
            int bc = m->cell;
            for (int x = 0; x < N; x++) if (D[x] >= 0 && (x / 5 > bc / 5 || (x / 5 == bc / 5 && D[x] < D[bc]))) bc = x;
            walk(s, g, i, P, D, bc, pm);
            break;
        }
        pm -= walk(s, g, i, P, D, from, pm);
        if (!hits || m->cell != from) break;
        strike(s, g, i, t, mult);
        hits--;
        end_check(s);
        if (!hits && !furye) {
            int adj = 0;
            for (int d = 0; d < 4; d++) { int x = nb(m->cell, d); if (x >= 0 && g[x] >= 0 && !foe(s->u[g[x]].type)) adj = 1; }
            if (adj || pm <= 0) break;
        }
        if (m->type == FURYE && !hits) break;
    }
    if (m->type == OSSEUSE && m->hp > 0) {
        for (int k = 0; k < s->n; k++)
            if (s->u[k].hp > 0 && !foe(s->u[k].type) && dist(s->u[k].cell, m->cell) <= 2) hit(s, k, 40 * mult);
        m->hp = m->hp > 40 ? m->hp - 40 : 0;
    }
    end_check(s);
}

/* ---- fin du tour : esprits, monstres, debut du tour suivant ---- */
static void begin(State *s) {
    int x[MAXU], k = 0;
    for (int i = 0; i < s->n; i++) if (s->u[i].hp > 0 && s->u[i].ttl && s->u[i].ttl <= s->turn) x[k++] = i;
    for (int j = 0; j < k; j++) if (s->u[x[j]].hp > 0) die(s, x[j]);
    end_check(s);
    compact(s);
    s->pa = 4;
    for (int i = 0; i < s->n; i++) {
        s->u[i].weak = s->u[i].slow = 0;
        if (s->u[i].type == KELPE) s->pa += s->u[i].imp ? 3 : 1;
    }
}
static void add(State *s, int type, int col) {
    int8_t g[N];
    grid(s, g);
    for (int k = 0; k < 5 && g[col] >= 0; k++) col = (col + 1) % 5;
    if (g[col] >= 0 || s->n >= MAXU) return;
    Unit *u = &s->u[s->n++];
    memset(u, 0, sizeof *u);
    u->type = type; u->cell = col; u->hp = HP0[type]; u->born = s->turn;
}
static void spawn(State *s) {
    if (!(s->turn & 1) || s->turn > 31) return;
    const int8_t *w = WAVE[(s->turn - 1) / 2];
    int n = w[1] == 0 ? 1 : w[2] == 0 ? 2 : 3, o[3] = {0, 1, 2}, c[3];
    if (n == 1) c[0] = rnd() % 5;
    else if (n == 2) { const int8_t *p = PAIR[rnd() % 5]; c[0] = p[0]; c[1] = p[1]; }
    else { int p[5] = {0, 1, 2, 3, 4}; for (int k = 0; k < 3; k++) { int j = k + rnd() % (5 - k), t = p[k]; p[k] = p[j]; p[j] = t; c[k] = p[k]; } }
    if (n > 1 && (rnd() & 1)) { o[0] = 1; o[1] = 0; }
    for (int k = 0; k < n; k++) add(s, w[o[k]], c[o[k]]);
}
static void finish(State *s, int ai) {
    if (s->over) return;
    odd = ai & ~7; ai &= 7;
    spirits(s);
    end_check(s);
    for (int i = 0; i < s->n && !s->over; i++) if (s->u[i].type == FURYE) monster(s, i, ai);
    for (int i = 0; i < s->n && !s->over; i++) if (foe(s->u[i].type) && s->u[i].type != FURYE) monster(s, i, ai);
    if (s->over) return;
    s->turn++;
    begin(s);
    if (!s->over && s->turn >= 36) s->over = 1;      /* Larme du Destin */
}

/* ---- evaluation ---- */
static float W[24] = {
    400, 3,            /* globe vivant, par PV */
    26, 14,            /* Kelpe : base, valeur par Kelpe de plus (decroissante) */
    36, 14, 10,        /* Cyanog : premier d'une colonne, deuxieme, suivants */
    16, 6,             /* Goemus, suivants */
    4, 10,             /* Norie, Verak */
    1.0f, 10, 1.2f,    /* monstre : par PV, base, par rangee avancee */
    1.5f, 4.0f,        /* tour de relance, PA restant (tri seulement) */
    5, 4, 2            /* Kelpe en arriere, poids Piquante, divers */
};
static float value(const State *s) {
    if (s->over > 0) return 6000;
    if (s->over < 0) return -6000;
    float v = 0;
    int col[5] = {0}, ng = 0, nk = 0, left = 36 - s->turn;
    float life = left / 36.f;
    for (int i = 0; i < s->n; i++) {
        const Unit *u = &s->u[i];
        if (u->hp <= 0) continue;
        int r = u->cell / 5;
        float h = u->type <= VERAK ? 0.5f + 0.5f * u->hp / HP0[u->type] : 1;
        if (h > 1) h = 1;
        if (u->ttl) h *= 0.25f;
        switch (u->type) {
        case GLOBE: v += W[0] + W[1] * u->hp; break;
        case KELPE: if (nk < 9) { v += h * (W[2] + W[3] * life * 2) * (1 - 0.07f * nk); nk++; } else v += 3; v += W[16] * 0.1f * r; break;
        case CYANOG: { int k = col[u->cell % 5]++; v += h * (k == 0 ? W[4] : k == 1 ? W[5] : W[6] / (k - 1)); break; }
        case GOEMUS: v += h * (ng++ == 0 ? W[7] : W[8] / ng); break;
        case NORIE: v += W[9]; break;
        case VERAK: v += h * W[10]; break;
        default: {
            float t = u->type == FURYE ? 0 : W[12] + W[11] * u->hp * (u->type == PIQUANTE ? 1.3f : u->type == OSSEUSE ? 0.4f : 1) + W[13] * r * r * 0.5f;
            if (u->type == PIQUANTE) t += W[17] * r;
            v -= t;
        } }
    }
    return v;
}
static float judge(const State *s0, int samples, int rounds, uint64_t sd) {
    float v = 0;
    for (int k = 0; k < samples; k++) {
        State s = *s0;
        seed(sd + k * 7919);
        int ai = k % 3 == 2 ? 1 : 0;
        if (k % 4 == 3) ai |= 8 << (k / 4 % 3);
        float w = 0, tw = 0;
        for (int r = 0; r < rounds && !s.over; r++) {
            finish(&s, ai);
            if (!s.over) spawn(&s);
            float q = r + 1 == rounds ? 1 : 0.35f;
            w += q * value(&s); tw += q;
        }
        if (!tw) { w = value(&s); tw = 1; }
        v += w / tw;
    }
    for (int k = 0; k < S_LARME; k++) { int d = s0->ready[k] - s0->turn - 1; if (d > 0) v -= samples * W[14] * d; }
    return v / samples;
}

/* ---- recherche d'un tour : faisceau sur les sorts, juge en laissant passer quelques tours ---- */
typedef struct { State s; float v; int n; int8_t sp[8], cell[8]; } Node;
static uint64_t hash(const State *s) {
    uint64_t h = 1469598103934665603ULL;
    uint64_t sum = 0;
    for (int i = 0; i < s->n; i++) {
        const Unit *u = &s->u[i];
        uint64_t x = 1469598103934665603ULL; const uint8_t *p = (const uint8_t *)u;
        for (unsigned k = 0; k < sizeof *u; k++) { x ^= p[k]; x *= 1099511628211ULL; }
        sum += x;
    }
    for (int k = 0; k < NSPELL; k++) { h ^= (uint8_t)s->ready[k]; h *= 1099511628211ULL; }
    return (h ^ s->pa) * 31 + sum;
}
EXPORT int fu_plan(const State *s0, int beam, int samples, int rounds, uint64_t sd, int8_t *out, float *val) {
    static __thread Node A[64], B[64];
    Node best;
    int na = 1;
    if (beam > 60) beam = 60;
    A[0].s = *s0; A[0].n = 0; A[0].v = 0;
    best = A[0];
    best.v = judge(s0, samples * 2, rounds, sd);
    *val = best.v;
    for (int d = 0; d < 8; d++) {
        int nbk = 0;
        uint64_t H[64];
        for (int a = 0; a < na; a++) {
            int8_t g[N];
            grid(&A[a].s, g);
            for (int sp = 0; sp < S_LARME; sp++)
                for (int c = 0; c < N; c++) {
                    if (sp == S_COMPRESSION && c) break;
                    if (!legal(&A[a].s, sp, c, g)) continue;
                    State t = A[a].s;
                    cast(&t, sp, c, g);
                    end_check(&t);
                    uint64_t h = hash(&t);
                    int dup = 0;
                    for (int k = 0; k < nbk; k++) if (H[k] == h) dup = 1;
                    if (dup) continue;
                    float v = judge(&t, samples, rounds, sd);
                    float key = v + W[15] * t.pa;
                    if (v > best.v - 60 || key > best.v - 60) {
                        if (v > best.v) {
                            float v2 = judge(&t, samples * 3, rounds, sd + 12345);
                            float b2 = judge(&best.s, samples * 3, rounds, sd + 12345);
                            if (v2 > b2 + 0.3f) { best = A[a]; best.s = t; best.sp[best.n] = sp; best.cell[best.n++] = c; best.v = v; }
                        }
                    }
                    if (nbk < beam || key > B[nbk - 1].v) {
                        int p = nbk < beam ? nbk++ : nbk - 1;
                        while (p > 0 && B[p - 1].v < key) { B[p] = B[p - 1]; H[p] = H[p - 1]; p--; }
                        B[p] = A[a]; B[p].s = t; B[p].v = key; B[p].sp[B[p].n] = sp; B[p].cell[B[p].n++] = c; H[p] = h;
                    }
                }
        }
        if (!nbk) break;
        memcpy(A, B, nbk * sizeof(Node));
        na = nbk;
    }
    for (int k = 0; k < best.n; k++) { out[2 * k] = best.sp[k]; out[2 * k + 1] = best.cell[k]; }
    *val = best.v;
    return best.n;
}

/* ---- acces Python ---- */
EXPORT void fu_start(State *s) {
    memset(s, 0, sizeof *s);
    s->turn = 1; s->pa = 4;
    for (int c = 0; c < 5; c++) { Unit *u = &s->u[s->n++]; u->type = GLOBE; u->sub = GCOL[c]; u->cell = 45 + c; u->hp = 100; }
}
EXPORT int fu_cast(State *s, int sp, int cell) {
    int8_t g[N];
    grid(s, g);
    if (!legal(s, sp, cell, g)) return 0;
    cast(s, sp, cell, g);
    end_check(s);
    return 1;
}
EXPORT void fu_spirits(State *s) { spirits(s); end_check(s); compact(s); }
EXPORT void fu_finish(State *s, int ai, uint64_t sd) { seed(sd); finish(s, ai); }
EXPORT void fu_spawn(State *s, uint64_t sd) { seed(sd); spawn(s); }
/* Issue la plus frequente parmi celles qui collent le mieux aux cases indiquees par le joueur.
   want : -1 inconnu, 0 rien, 1 un monstre, 16 + type un monstre de ce type,
   2 aucun monstre vu. mode 1 : seulement l'arrivee de la vague.
   prob : part des issues retenues ou un monstre est sur chaque case (en %). Renvoie le nombre de cases en ecart. */
EXPORT int fu_outcome(const State *s0, int mode, const int8_t *want, int n, uint64_t sd, State *best, uint8_t *prob) {
    static __thread uint64_t H[8192]; static __thread int16_t M[8192]; static __thread uint8_t O[8192][N];
    int lo = 999;
    if (n > 8192) n = 8192;
    for (int k = 0; k < n; k++) {
        State s = *s0;
        seed(sd + k);
        if (mode != 1) finish(&s, k % 10 == 9 ? 8 << (k / 10 % 3) : k % 4 == 3 ? 2 : k & 1);
        if (!s.over) spawn(&s);
        int8_t g[N];
        grid(&s, g);
        int m = 0;
        uint64_t h = 1469598103934665603ULL;
        for (int c = 0; c < N; c++) {
            int t = g[c] < 0 ? -1 : s.u[g[c]].type;
            O[k][c] = t >= VENTRUE;
            h ^= (uint8_t)(t + 1); h *= 1099511628211ULL;
            if (want[c] == 0) m += t >= 0;
            else if (want[c] == 1) m += t < VENTRUE ? 2 : 0;
            else if (want[c] == 2) m += t >= VENTRUE && t != FURYE;
            else if (want[c] >= 16) m += t < VENTRUE ? 2 : t != want[c] - 16;
        }
        H[k] = h; M[k] = m;
        if (m < lo) lo = m;
    }
    int bk = -1, bn = 0, cnt[N] = {0}, tot = 0;
    for (int k = 0; k < n; k++) {
        if (M[k] != lo) continue;
        tot++;
        for (int c = 0; c < N; c++) cnt[c] += O[k][c];
        if (H[k] == 0) continue;
        int q = 0; uint64_t h = H[k];
        for (int j = k; j < n; j++) if (M[j] == lo && H[j] == h) { q++; if (j > k) H[j] = 0; }
        if (q > bn) { bn = q; bk = k; }
    }
    for (int c = 0; c < N; c++) prob[c] = (uint8_t)(100 * cnt[c] / (tot ? tot : 1));
    *best = *s0;
    seed(sd + bk);
    if (mode != 1) finish(best, bk % 10 == 9 ? 8 << (bk / 10 % 3) : bk % 4 == 3 ? 2 : bk & 1);
    if (!best->over) spawn(best);
    compact(best);
    return lo;
}
EXPORT float fu_value(const State *s) { return value(s); }
EXPORT int fu_size(void) { return sizeof(State); }
/* Partie entiere depuis s (la vague du tour courant est deja posee). Renvoie 1 gagne, -1 perdu ; globes restants dans g. */
EXPORT int fu_play(State *s, int beam, int samples, int rounds, int ai, uint64_t sd) {
    uint64_t k = sd * 1000003ULL;
    while (!s->over) {
        int8_t a[16]; float v;
        int n = fu_plan(s, beam, samples, rounds, k++, a, &v);
        for (int i = 0; i < n; i++) if (!fu_cast(s, a[2 * i], a[2 * i + 1])) return -9;
        fu_finish(s, (ai & 7) == 4 ? (int)(k % 3) | (ai & ~7) : ai, k * 77 + 5); k++;
        if (!s->over) {
            int m = s->n;
            fu_spawn(s, k++ * 31 + 11);
            if (ai & 64) for (int i = m; i < s->n; i++) if (s->u[i].type != FURYE) s->u[i].hp += s->u[i].hp / 2;
        }
    }
    return s->over;
}
