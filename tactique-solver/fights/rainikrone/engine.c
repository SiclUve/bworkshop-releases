/* Moteur de recherche du combat Rainikrone. Mêmes règles que rules.py (qui sert de référence et vérifie chaque
 * solution). Compilé en DLL, appelé par solver.py via ctypes.
 *
 * Recherche en faisceau par profondeur (un bond = une profondeur) :
 *   - à chaque profondeur, tous les fils du faisceau sont générés, les doublons (même grille + même pile utile)
 *     sont fusionnés ;
 *   - on garde les `width` meilleurs selon : coins roses restants, puis longueur de la tournée la plus courte
 *     qui passe par les coins restants (distances réelles sur le plateau, murs compris) ;
 *   - une partie des places est réservée par case du joueur, pour ne pas jeter trop tôt les autres régions ;
 *   - la première profondeur où un état gagne donne la solution (la plus courte de toutes celles explorées).
 */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#ifdef _WIN32
#define EXPORT __declspec(dllexport)
#else
#define EXPORT __attribute__((visibility("default")))
#endif

#define W 11
#define H 11
#define NC (W * H)
#define TMAX 120 /* hauteur max de la pile du trajet (coupée sous la dernière case vide) */

enum { EMPTY = 0, YELLOW, RED, GREEN, BLACK, PINK };

static const char *LAYOUT[H] = {
    "G....#....G", ".....#.....", "...........", "...........", "...........", "##...S...##",
    "...........", "...........", "...........", ".....#.....", "G....#....G"};
static uint8_t wall[NC];
static int corners[4], start_cell;
static int step_to[NC][4];
static int nb[NC][4], nnb[NC];
static int dist[NC][NC];
static const int DR[4] = {-1, 1, 0, 0}, DC[4] = {0, 0, -1, 1};
static const uint8_t CYCLE[6] = {0, 2, 3, 4, 1, 5};
static int inited = 0;

typedef struct {
    uint8_t grid[NC];
    uint8_t tlen;
    uint8_t pinks;
    uint8_t traj[TMAX];
} State;

typedef struct {
    int32_t parent; /* indice dans la profondeur précédente */
    uint8_t move;
} Link;

static void init(void) {
    if (inited) return;
    int k = 0;
    for (int r = 0; r < H; r++)
        for (int c = 0; c < W; c++) {
            int i = r * W + c;
            wall[i] = LAYOUT[r][c] == '#';
            if (LAYOUT[r][c] == 'G') corners[k++] = i;
            if (LAYOUT[r][c] == 'S') start_cell = i;
        }
    for (int i = 0; i < NC; i++) {
        int r = i / W, c = i % W;
        nnb[i] = 0;
        for (int d = 0; d < 4; d++) {
            int nr = r + DR[d], nc = c + DC[d];
            int ok = nr >= 0 && nr < H && nc >= 0 && nc < W && !wall[nr * W + nc];
            step_to[i][d] = ok ? nr * W + nc : -1;
            if (ok) nb[i][nnb[i]++] = nr * W + nc;
        }
    }
    /* distances de marche (BFS) entre toutes les cases */
    for (int s = 0; s < NC; s++) {
        int q[NC], qh = 0, qt = 0;
        for (int i = 0; i < NC; i++) dist[s][i] = 9999;
        if (wall[s]) continue;
        dist[s][s] = 0;
        q[qt++] = s;
        while (qh < qt) {
            int u = q[qh++];
            for (int j = 0; j < nnb[u]; j++) {
                int v = nb[u][j];
                if (dist[s][v] > dist[s][u] + 1) { dist[s][v] = dist[s][u] + 1; q[qt++] = v; }
            }
        }
    }
    inited = 1;
}

static void trim(State *s) {
    for (int k = s->tlen - 1; k >= 0; k--)
        if (s->grid[s->traj[k]] == EMPTY) {
            if (k > 0) {
                memmove(s->traj, s->traj + k, s->tlen - k);
                s->tlen -= k;
            }
            return;
        }
}

static int push(State *s, int cell) {
    if (s->tlen >= TMAX) return 0;
    s->traj[s->tlen++] = (uint8_t)cell;
    return 1;
}

/* Applique un bond ; 0 si impossible (hors plateau ou pile pleine). */
static int apply_jump(const State *src, int d, State *dst) {
    int pos = src->traj[src->tlen - 1];
    int t = step_to[pos][d];
    if (t < 0) return 0;
    *dst = *src;
    if (!push(dst, t)) return 0;
    if (dst->grid[t] == EMPTY) { trim(dst); return 1; }
    int dr = DR[d], dc = DC[d];
    uint8_t seen[NC * 8 / 8 + NC]; /* bitset (case, couleur) */
    memset(seen, 0, sizeof seen);
    for (;;) {
        int idx = dst->traj[dst->tlen - 1];
        int col = dst->grid[idx];
        if (col == EMPTY) break;
        int key = idx * 6 + col;
        if (seen[key >> 3] & (1 << (key & 7))) break;
        seen[key >> 3] |= (uint8_t)(1 << (key & 7));
        int r = idx / W, c = idx % W;
        if (col == YELLOW) {
            dst->grid[idx] = RED;
            int nr = r + dr, nc = c + dc;
            if (nr < 0 || nr >= H || nc < 0 || nc >= W || wall[nr * W + nc]) break;
            if (!push(dst, nr * W + nc)) return 0;
        } else if (col == GREEN) {
            dst->grid[idx] = YELLOW;
            if (dst->tlen < 2) break;
            dst->tlen--;
            int p = dst->traj[dst->tlen - 1];
            dr = p / W - r;
            dc = p % W - c;
        } else if (col == RED) {
            dst->grid[idx] = GREEN;
            for (int j = 0; j < nnb[idx]; j++) dst->grid[nb[idx][j]] = CYCLE[dst->grid[nb[idx][j]]];
            break;
        } else if (col == BLACK) {
            dst->grid[idx] = RED;
            for (int k = dst->tlen - 2; k >= 0; k--)
                if (dst->grid[dst->traj[k]] == EMPTY) {
                    if (dst->traj[k] != idx && !push(dst, dst->traj[k])) return 0;
                    break;
                }
            break;
        } else { /* PINK */
            dst->grid[idx] = EMPTY;
            dst->pinks--;
            break;
        }
    }
    trim(dst);
    return 1;
}

/* Tournée la plus courte depuis pos par les coins roses restants (au plus 4 : on essaie tous les ordres). */
static int tour(const State *s) {
    int left[4], n = 0;
    for (int k = 0; k < 4; k++)
        if (s->grid[corners[k]] == PINK) left[n++] = corners[k];
    if (n == 0) return 0;
    int pos = s->traj[s->tlen - 1];
    int best = 1 << 30;
    int perm[4] = {0, 1, 2, 3};
    /* permutations de n éléments (n <= 4) par algorithme de Heap simplifié : on énumère 4! et on ignore >= n */
    static const int P24[24][4] = {
        {0,1,2,3},{0,1,3,2},{0,2,1,3},{0,2,3,1},{0,3,1,2},{0,3,2,1},{1,0,2,3},{1,0,3,2},{1,2,0,3},{1,2,3,0},
        {1,3,0,2},{1,3,2,0},{2,0,1,3},{2,0,3,1},{2,1,0,3},{2,1,3,0},{2,3,0,1},{2,3,1,0},{3,0,1,2},{3,0,2,1},
        {3,1,0,2},{3,1,2,0},{3,2,0,1},{3,2,1,0}};
    (void)perm;
    for (int p = 0; p < 24; p++) {
        int ok = 1;
        for (int j = 0; j < n; j++) if (P24[p][j] >= n) { ok = 0; break; }
        if (!ok) continue;
        int cur = pos, tot = 0;
        for (int j = 0; j < n; j++) { tot += dist[cur][left[P24[p][j]]]; cur = left[P24[p][j]]; }
        if (tot < best) best = tot;
    }
    return best;
}

static uint64_t hash_state(const State *s) {
    uint64_t h = 1469598103934665603ULL;
    for (int i = 0; i < NC; i++) { h ^= s->grid[i]; h *= 1099511628211ULL; }
    h ^= 0xFF; h *= 1099511628211ULL;
    for (int i = 0; i < s->tlen; i++) { h ^= s->traj[i]; h *= 1099511628211ULL; }
    return h ^ (h >> 29);
}

static int same(const State *a, const State *b) {
    return a->tlen == b->tlen && a->pinks == b->pinks && memcmp(a->grid, b->grid, NC) == 0 &&
           memcmp(a->traj, b->traj, a->tlen) == 0;
}

typedef struct {
    int64_t score;
    int32_t idx;
} Cand;

static int cmp_cand(const void *a, const void *b) {
    const Cand *x = a, *y = b;
    if (x->score != y->score) return x->score < y->score ? -1 : 1;
    return x->idx - y->idx;
}

static int64_t score_of(const State *s, uint64_t h, uint64_t seed) {
    /* plus petit = meilleur ; le hachage départage les égalités sans biais de direction */
    uint64_t t = (h ^ seed) * 0x9E3779B97F4A7C15ULL;
    return ((int64_t)s->pinks * 1000 + tour(s)) * 64 + (int64_t)(t >> 58);
}

/* Résout. grid : 121 octets (0 vide, 1 jaune, 2 rouge, 3 vert, 4 noir, 5 rose ; murs ignorés).
 * Renvoie la longueur de la solution (bonds écrits dans moves : 0 N, 1 S, 2 O, 3 E), 0 si départ déjà gagné,
 * -1 si aucune trouvée, -2 si mémoire insuffisante. stats[0] = états générés, stats[1] = profondeur atteinte. */
static int search(State s0, int width, int max_depth, uint8_t *moves, int64_t *stats, uint64_t seed);

/* Depuis un état quelconque : grille + pile du trajet (la case du joueur en dernier). */
EXPORT int rk_solve_from(const uint8_t *grid, const uint8_t *traj, int tlen, int width, int max_depth,
                                        uint8_t *moves, int64_t *stats, uint64_t seed) {
    init();
    State s0;
    memset(&s0, 0, sizeof s0);
    if (tlen < 1 || tlen > TMAX) return -3;
    for (int i = 0; i < NC; i++) s0.grid[i] = wall[i] ? 0 : grid[i];
    for (int k = 0; k < 4; k++) s0.pinks += s0.grid[corners[k]] == PINK;
    memcpy(s0.traj, traj, tlen);
    s0.tlen = (uint8_t)tlen;
    trim(&s0);
    stats[0] = 0;
    stats[1] = 0;
    if (s0.pinks == 0) return 0;
    return search(s0, width, max_depth, moves, stats, seed);
}

EXPORT int rk_solve(const uint8_t *grid, int width, int max_depth, uint8_t *moves,
                                   int64_t *stats, uint64_t seed) {
    uint8_t g[NC], t[1];
    init();
    memcpy(g, grid, NC);
    g[start_cell] = EMPTY;
    t[0] = (uint8_t)start_cell;
    return rk_solve_from(g, t, 1, width, max_depth, moves, stats, seed);
}

static int search(State s0, int width, int max_depth, uint8_t *moves, int64_t *stats, uint64_t seed) {
    if (width < 1) width = 1;
    if (max_depth > 250) max_depth = 250;
    size_t maxc = (size_t)width * 4;
    State *beam = malloc(sizeof(State) * (size_t)width);
    State *kids = malloc(sizeof(State) * maxc);
    int32_t *kid_parent = malloc(sizeof(int32_t) * maxc);
    uint8_t *kid_move = malloc(maxc);
    size_t tsize = 1;
    while (tsize < maxc * 2) tsize <<= 1;
    int32_t *table = malloc(sizeof(int32_t) * tsize);
    uint64_t *khash = malloc(sizeof(uint64_t) * maxc);
    Cand *cand = malloc(sizeof(Cand) * maxc);
    int32_t *per_pos = malloc(sizeof(int32_t) * NC);
    uint8_t *taken = malloc(maxc);
    Link **links = calloc((size_t)max_depth + 1, sizeof(Link *));
    int ok_mem = beam && kids && kid_parent && kid_move && table && khash && cand && per_pos && taken && links;
    int result = -1;
    if (!ok_mem) { result = -2; goto done; }

    beam[0] = s0;
    int nbeam = 1;
    for (int depth = 1; depth <= max_depth; depth++) {
        stats[1] = depth;
        memset(table, 0xFF, sizeof(int32_t) * tsize);
        size_t nk = 0;
        int win = -1;
        for (int b = 0; b < nbeam && win < 0; b++) {
            for (int d = 0; d < 4; d++) {
                State *k = &kids[nk];
                if (!apply_jump(&beam[b], d, k)) continue;
                stats[0]++;
                uint64_t h = hash_state(k);
                size_t slot = h & (tsize - 1);
                int dup = 0;
                while (table[slot] >= 0) {
                    if (khash[table[slot]] == h && same(&kids[table[slot]], k)) { dup = 1; break; }
                    slot = (slot + 1) & (tsize - 1);
                }
                if (dup) continue;
                table[slot] = (int32_t)nk;
                khash[nk] = h;
                kid_parent[nk] = b;
                kid_move[nk] = (uint8_t)d;
                if (k->pinks == 0) { win = (int)nk; nk++; break; }
                nk++;
            }
        }
        links[depth] = malloc(sizeof(Link) * (nk ? nk : 1));
        if (!links[depth]) { result = -2; goto done; }
        if (win >= 0) {
            /* remonte les parents */
            int idx = win;
            for (int dd = depth; dd >= 1; dd--) {
                if (dd == depth) { moves[dd - 1] = kid_move[idx]; idx = kid_parent[idx]; }
                else { moves[dd - 1] = links[dd][idx].move; idx = links[dd][idx].parent; }
            }
            result = depth;
            goto done;
        }
        if (nk == 0) break;
        /* sélection */
        for (size_t i = 0; i < nk; i++) { cand[i].score = score_of(&kids[i], khash[i], seed); cand[i].idx = (int32_t)i; }
        qsort(cand, nk, sizeof(Cand), cmp_cand);
        size_t keep = nk < (size_t)width ? nk : (size_t)width;
        memset(taken, 0, nk);
        memset(per_pos, 0, sizeof(int32_t) * NC);
        size_t nsel = 0;
        if (keep < nk) {
            size_t global = keep * 6 / 10;
            for (size_t i = 0; i < global; i++) { taken[i] = 1; nsel++; }
            int quota = (int)((keep - global) / 40) + 1; /* places réservées par case du joueur */
            for (size_t i = global; i < nk && nsel < keep; i++) {
                const State *k = &kids[cand[i].idx];
                int p = k->traj[k->tlen - 1];
                if (per_pos[p] < quota) { per_pos[p]++; taken[i] = 1; nsel++; }
            }
            for (size_t i = global; i < nk && nsel < keep; i++)
                if (!taken[i]) { taken[i] = 1; nsel++; }
        } else {
            memset(taken, 1, nk);
            nsel = nk;
        }
        /* nouveau faisceau, en gardant le lien vers le parent */
        int nb2 = 0;
        for (size_t i = 0; i < nk; i++) {
            if (!taken[i]) continue;
            int ki = cand[i].idx;
            links[depth][nb2].parent = kid_parent[ki];
            links[depth][nb2].move = kid_move[ki];
            nb2++;
        }
        /* copie des états : d'abord dans kids réordonnés, sans écraser -> on passe par beam directement */
        nb2 = 0;
        for (size_t i = 0; i < nk; i++)
            if (taken[i]) beam[nb2++] = kids[cand[i].idx];
        nbeam = nb2;
        /* les liens de la profondeur suivante pointent sur les indices de ce faisceau : il faut que
         * links[depth][j] corresponde à beam[j] ; c'est le cas car les deux boucles parcourent le même ordre. */
    }
done:
    if (links) {
        for (int dd = 0; dd <= max_depth; dd++) free(links[dd]);
        free(links);
    }
    free(beam); free(kids); free(kid_parent); free(kid_move); free(table); free(khash); free(cand);
    free(per_pos); free(taken);
    return result;
}

/* Pour les tests : rejoue des bonds ; écrit la grille finale (121 o) puis tlen puis la pile. -1 si bond refusé. */
EXPORT int rk_replay(const uint8_t *grid, const uint8_t *moves, int n, uint8_t *out) {
    init();
    State s;
    memset(&s, 0, sizeof s);
    for (int i = 0; i < NC; i++) s.grid[i] = wall[i] ? 0 : grid[i];
    s.grid[start_cell] = EMPTY;
    for (int k = 0; k < 4; k++) s.pinks += s.grid[corners[k]] == PINK;
    s.traj[0] = (uint8_t)start_cell;
    s.tlen = 1;
    for (int i = 0; i < n; i++) {
        State t;
        if (!apply_jump(&s, moves[i], &t)) return -1;
        s = t;
    }
    memcpy(out, s.grid, NC);
    out[NC] = s.tlen;
    memcpy(out + NC + 1, s.traj, s.tlen);
    return s.pinks;
}
