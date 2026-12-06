/* Recherche : un faisceau par nombre de feux restants (manger un feu ne coûte aucun PV net), positions identiques
 * fusionnées, départage avec un coup d'avance.
 * Poids (grand = meilleur) : 0 PV, 1 PA, 2 doubles restants, 3 distance moyenne, 4 feux mangeables, 5 sauts sûrs,
 * 6 feu le plus proche, 7 paires de feux collés */
#ifndef CHAIN_DEPTH
#define CHAIN_DEPTH 6
#define CHAIN_BUDGET 40
#define FREE_BUDGET 60
#endif
static float cheap(const State *s, const float *w) {
    static __thread uint8_t occ[N + 2 * W + 2];
    int px = s->player % W, py = s->player / W, best = 99, sum = 0, adj = 0;
    for (int i = 0; i < s->nf; i++) {
        int m = abs(s->f[i] % W - px) + abs(s->f[i] / W - py);
        if (m < best) best = m;
        sum += m;
        occ[s->f[i]] = 1;
    }
    for (int i = 0; i < s->nf; i++) {
        const uint8_t *o = occ + s->f[i];
        adj += o[1] + o[W] + o[W + 1] + o[W - 1];
    }
    for (int i = 0; i < s->nf; i++) occ[s->f[i]] = 0;
    for (int i = 0; i < s->ng; i++) sum += abs(s->g[i] % W - px) + abs(s->g[i] / W - py);
    int n = s->nf + s->ng;
    return w[0] * s->pv + w[1] * s->pa + w[2] * (2 - s->dbl) - w[3] * sum / (n ? n : 1) -
           w[6] * (s->nf ? best : 0) - w[7] * adj;
}
/* plus longue suite de feux mangeables d'affilee (bornee en profondeur et en positions visitees) */
static int chain(const State *s, int d, int *budget) {
    int best = 0;
    if (!d || !s->pa) return 0;
    for (int a = 0; a < 8 && *budget > 0 && best < d; a++) {
        int dx = OX[a & 3], dy = OY[a & 3], t = sh(s->player, dx, dy);
        if (t >= 0 && a >= 4) t = sh(t, dx, dy);
        if (t < 0 || !has(s, t)) continue;
        State n;
        --*budget;
        if (!bg_step(s, a, &n)) continue;
        int k = 1 + chain(&n, d - 1, budget);
        if (k > best) best = k;
    }
    return best;
}
static float look(const State *s, const float *w) {
    State t;
    int safe = 0, budget = CHAIN_BUDGET, eat = chain(s, CHAIN_DEPTH, &budget);
    for (int a = 0; a < 8; a++)
        if (bg_step(s, a, &t)) safe++;
    return w[4] * eat + w[5] * (safe > 4 ? 4 : safe);
}
typedef struct { float v; int i; } Cand;
static int cmpc(const void *a, const void *b) {
    const Cand *x = a, *y = b;
    return x->v > y->v ? -1 : x->v < y->v ? 1 : x->i - y->i;
}
typedef struct { State s; uint64_t h; float v; int link; uint32_t fam; } Node;
typedef struct { int par; uint8_t a; } Link;
typedef struct { Node *n; int cnt, cap; int *tab; size_t tn; } Pool;
static int pinit(Pool *p, int cap) {
    p->cap = cap; p->cnt = 0; p->tn = 1;
    while (p->tn < (size_t)cap * 2) p->tn <<= 1;
    p->n = malloc(sizeof(Node) * (size_t)cap);
    p->tab = malloc(sizeof(int) * p->tn);
    return p->n && p->tab;
}
static void pclear(Pool *p) { p->cnt = 0; memset(p->tab, 255, sizeof(int) * p->tn); }
/* quota > 0 : au plus `quota` noeuds par famille (meme position du joueur et memes derniers feux manges) */
static int psel(Pool *p, int k, const float *w, Cand *c, Node *out, int quota) {
    for (int i = 0; i < p->cnt; i++) { c[i].i = i; c[i].v = p->n[i].v; }
    qsort(c, p->cnt, sizeof(Cand), cmpc);
    int m = p->cnt < 3 * k ? p->cnt : 3 * k;
    if (quota && p->cnt > m) {      /* les 3k premiers sous quota large */
        uint16_t *cnt = calloc(65536, 2);
        if (cnt) {
            int q = 0;
            for (int i = 0; i < p->cnt && q < m; i++) {
                uint16_t *f = &cnt[(p->n[c[i].i].fam * 2654435761u) >> 16];
                if (*f < 3 * quota) { ++*f; Cand t = c[i]; c[i] = c[q]; c[q++] = t; }
            }
            m = q;
            free(cnt);
        }
    }
    for (int i = 0; i < m; i++) c[i].v += look(&p->n[c[i].i].s, w);
    qsort(c, m, sizeof(Cand), cmpc);
    int q = 0;
    uint16_t *cnt = quota ? calloc(65536, 2) : NULL;
    for (int i = 0; i < m && q < k; i++) {
        Node *n = &p->n[c[i].i];
        if (cnt) { uint16_t *f = &cnt[(n->fam * 2654435761u) >> 16]; if (*f >= quota) continue; ++*f; }
        out[q++] = *n;
    }
    free(cnt);
    return q;
}
/* plein : on garde la meilleure moitié */
static void compact(Pool *p, Cand *c) {
    for (int i = 0; i < p->cnt; i++) { c[i].i = i; c[i].v = p->n[i].v; }
    qsort(c, p->cnt, sizeof(Cand), cmpc);
    int k = p->cap / 2;
    Node *t = malloc(sizeof(Node) * (size_t)p->cap);
    if (t) {
        for (int i = 0; i < k; i++) t[i] = p->n[c[i].i];
        free(p->n);
        p->n = t;
    }
    pclear(p);
    p->cnt = k;
    for (int i = 0; i < k; i++) {
        size_t q = p->n[i].h & (p->tn - 1);
        while (p->tab[q] >= 0) q = (q + 1) & (p->tn - 1);
        p->tab[q] = i;
    }
}
/* depth : actions au plus entre deux feux mangés. out : 250 octets. Nombre d'actions, -1 si rien, -2 si mémoire. */
EXPORT int bg_solve(const State *s0, int width, int depth, const float *w, uint64_t seed, uint8_t *out, int *left,
                    const volatile int *stop) {
    Pool kill, stay;
    int cap = width * 24, nl = 0, lcap = 1 << 16, res = -1, nc = 1;
    Node *cur = malloc(sizeof(Node) * (size_t)width);
    Cand *c = malloc(sizeof(Cand) * (size_t)cap);
    Link *ln = malloc(sizeof(Link) * (size_t)lcap);
    int ok = pinit(&kill, cap), ok2 = pinit(&stay, cap);
    *left = s0->nf + s0->ng;
    if (!cur || !c || !ln || !ok || !ok2) { res = -2; goto out; }
    cur[0].s = *s0;
    cur[0].link = -1;
    cur[0].fam = 0;
    while (nc) {
        pclear(&kill);
        int menaces = cur[0].s.nf + cur[0].s.ng;
        if (menaces < *left) *left = menaces;
        for (int d = 0; d < depth && nc; d++) {
            pclear(&stay);
            for (int b = 0; b < nc; b++) {
                if (*stop) goto out;
                for (int a = 0; a <= END; a++) {
                    State k;
                    if (!bg_step(&cur[b].s, a, &k)) continue;
                    int m = k.nf + k.ng;
                    if (m < menaces - 1 && m) continue; /* plusieurs glyphes étouffés d'un coup : hors des groupes */
                    uint64_t h = hash(&k);
                    Pool *p = m < menaces ? &kill : &stay;
                    size_t q = h & (p->tn - 1);
                    while (p->tab[q] >= 0 && p->n[p->tab[q]].h != h) q = (q + 1) & (p->tn - 1);
                    Node *n;
                    if (p->tab[q] >= 0) {
                        n = &p->n[p->tab[q]];
                        if (n->s.pv >= k.pv) continue;
                    } else {
                        if (p->cnt >= p->cap) {
                            compact(p, c);
                            q = h & (p->tn - 1);
                            while (p->tab[q] >= 0) q = (q + 1) & (p->tn - 1);
                        }
                        p->tab[q] = p->cnt;
                        n = &p->n[p->cnt++];
                    }
                    if (nl >= lcap) {
                        Link *t = realloc(ln, sizeof(Link) * (size_t)(lcap *= 2));
                        if (!t) { res = -2; goto out; }
                        ln = t;
                    }
                    ln[nl].par = cur[b].link;
                    ln[nl].a = a;
                    n->s = k; n->h = h; n->link = nl++;
                    n->fam = cur[b].fam;
                    n->v = cheap(&k, w);
                    if (seed) n->v += (float)(((h ^ seed) * 0x9E3779B97F4A7C15ULL) >> 56) / 256.0f * w[0] * w[8];
                    if (!m) {
                        int L = 0;
                        for (int j = n->link; j >= 0; j = ln[j].par) L++;
                        *left = 0;
                        if (L > 250) goto out;
                        res = L;
                        for (int j = n->link; j >= 0; j = ln[j].par) out[--L] = ln[j].a;
                        goto out;
                    }
                }
            }
            nc = psel(&stay, width, w, c, cur, w[9] > 0 ? (int)(width / w[9]) + 1 : 0);
        }
        nc = psel(&kill, width, w, c, cur, w[9] > 0 ? (int)(width / w[9]) + 1 : 0);
        for (int b = 0; b < nc; b++) cur[b].fam = (cur[b].fam << 12 & 0xFFF000) + cur[b].s.player;
    }
out:
    free(kill.n); free(kill.tab); free(stay.n); free(stay.tab);
    free(cur); free(c); free(ln);
    return res;
}
/* Un seul tour : manger le plus de feux possible avant de passer, en gardant des PV et une bonne place pour la suite.
 * w : 0 feu restant, 1 PV, 2 feux enchainables au tour suivant, 3 sauts surs au tour suivant, 4 distance moyenne,
 * 5 feux enchainables pendant la recherche, 6 fin de tour sur un glyphe. out : actions, sans la fin de tour. */
static float endval(const State *s, const float *w) {
    State e;
    float v = -w[0] * s->nf + w[1] * s->pv;
    for (int i = 0; i < s->ng; i++) if (s->g[i] == s->player) v -= w[6];
    if (s->nf + s->ng && bg_step(s, END, &e)) {
        int budget = 300, sum = 0, safe = 0;
        State t;
        v += w[2] * chain(&e, 8, &budget);
        for (int a = 0; a < 8; a++) if (bg_step(&e, a, &t)) safe++;
        v += w[3] * (safe > 4 ? 4 : safe);
        for (int i = 0; i < e.nf; i++) sum += abs(e.f[i] % W - e.player % W) + abs(e.f[i] / W - e.player / W);
        v -= w[4] * sum / (e.nf ? e.nf : 1);
    }
    return v;
}
EXPORT int bg_turn(const State *s0, int width, const float *w, uint8_t *out, float *value) {
    Pool next;
    int cap = width * 14, nl = 0, best = -1, res = -1, nc = 1, sel = width > 1500 ? 1500 : width;
    Node *cur = malloc(sizeof(Node) * (size_t)width);
    Cand *c = malloc(sizeof(Cand) * (size_t)cap);
    Link *ln = malloc(sizeof(Link) * (size_t)(cap * 13));
    int ok = pinit(&next, cap);
    State e;
    *value = -1e9f;
    if (!cur || !c || !ln || !ok) goto out;
    cur[0].s = *s0;
    cur[0].link = -1;
    if (bg_step(s0, END, &e)) { *value = endval(s0, w); res = 0; }
    for (int d = 0; d < 11 && nc; d++) {
        pclear(&next);
        for (int b = 0; b < nc; b++)
            for (int a = 0; a < END; a++) {
                State k;
                if (!bg_step(&cur[b].s, a, &k)) continue;
                uint64_t h = hash(&k);
                size_t q = h & (next.tn - 1);
                while (next.tab[q] >= 0 && next.n[next.tab[q]].h != h) q = (q + 1) & (next.tn - 1);
                Node *n;
                if (next.tab[q] >= 0) {
                    n = &next.n[next.tab[q]];
                    if (n->s.pv >= k.pv) continue;
                } else {
                    next.tab[q] = next.cnt;
                    n = &next.n[next.cnt++];
                }
                if (nl >= cap * 13) goto done;
                ln[nl].par = cur[b].link;
                ln[nl].a = a;
                n->s = k; n->h = h; n->link = nl++;
                int sum = 0, m = 99;
                for (int i = 0; i < k.nf; i++) {
                    int q2 = abs(k.f[i] % W - k.player % W) + abs(k.f[i] / W - k.player / W);
                    sum += q2;
                    if (q2 < m) m = q2;
                }
                n->v = -w[0] * k.nf + w[1] * k.pv - (k.nf ? w[4] * sum / k.nf + m : 0);
            }
        for (int i = 0; i < next.cnt; i++) { c[i].i = i; c[i].v = next.n[i].v; }
        qsort(c, next.cnt, sizeof(Cand), cmpc);
        int m = next.cnt < 3 * width ? next.cnt : 3 * width;
        for (int i = 0; i < m; i++) {
            int budget = 40;
            c[i].v += w[5] * chain(&next.n[c[i].i].s, 5, &budget);
        }
        qsort(c, m, sizeof(Cand), cmpc);
        nc = m < width ? m : width;
        for (int i = 0; i < nc; i++) cur[i] = next.n[c[i].i];
        for (int i = 0; i < nc && i < sel; i++) {
            if (!bg_step(&cur[i].s, END, &e)) continue;
            float v = endval(&cur[i].s, w);
            if (v > *value) { *value = v; best = cur[i].link; res = 1; }
        }
    }
done:
    if (best >= 0) {
        int L = 0;
        for (int j = best; j >= 0; j = ln[j].par) L++;
        res = L;
        for (int j = best; j >= 0; j = ln[j].par) out[--L] = ln[j].a;
    }
out:
    free(next.n); free(next.tab); free(cur); free(c); free(ln);
    return res;
}
