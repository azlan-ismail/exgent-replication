package exgent2;

import exgent2.Expr.*;
import exgent2.Model.*;

import java.util.*;
import java.util.function.Function;

/**
 * Transform step: TCOEL v2 model -> PRISM-CTMC model.
 *
 * Rules (each recorded in trace links):
 *  R1 Model2CTMC        parameters/enumerations -> constants
 *  R2 Knowledge2Var     finite knowledge -> bounded variables (per instance or per configuration count)
 *  R3 Predicate2Formula abstraction predicates -> formulas
 *  R4 Resolution2Formula TCOEL state resolution (constraints + utility, solved per abstract valuation)
 *                        -> in_<State> formulas
 *  R5 Sync2Command      syncFields write-back -> guarded commands at the control (half-period) rate
 *  R6 Action2Command    actuation/environment effects -> rated commands; the rate comes from
 *                        TR-* trait rules (aware) or the default-rate rule (agnostic)
 *  R7 Ensemble2Coordination membership eligibility, cardinality bounds and utility priority
 *                        -> cross-agent guards on the initiator effect (join) commands
 *  R8 Environment2Module environment variables/effects -> environment module
 *  R9 Label/Reward/Requirement -> labels, reward structures, CSL properties
 *  R10 Terminal         terminal condition -> absorbing guard on every command
 * Encodings: product (one module per agent) and counting (one counter per local configuration).
 */
public final class Transform {

    static final Set<String> PRISM_RESERVED = Set.of("A", "C", "E", "F", "G", "I", "P", "R", "S", "U", "W", "X",
            "bool", "clock", "const", "ctmc", "double", "dtmc", "false", "formula", "filter", "func", "global", "init",
            "int", "label", "max", "min", "module", "rate", "rewards", "system", "true", "mdp");

    static final class LVar { String name, type; int lo, hi, init; }

    static final class LCmd {
        String action, rule, src;
        Expr guard, rate, prob;      // prob: per-period success probability (join commands)
        EnsembleType ens;            // join commands: the ensemble (for the DTMC within-step selection)
        LinkedHashMap<String, Expr> upd = new LinkedHashMap<>();
    }

    static final class Tmpl {
        ComponentType ct;
        boolean env;
        int n;
        List<LVar> vars = new ArrayList<>();
        LinkedHashMap<String, Expr> formulas = new LinkedHashMap<>();
        List<LCmd> cmds = new ArrayList<>();
        Set<String> localNames() {
            Set<String> s = new LinkedHashSet<>(formulas.keySet());
            for (LVar v : vars) s.add(v.name);
            return s;
        }
    }

    final TcoelModel m;
    final boolean aware, counting;
    final Map<String, Object> spec;
    final Map<String, Double> P = new LinkedHashMap<>();
    final Map<String, Integer> lit = new LinkedHashMap<>();
    final List<Tmpl> tmpls = new ArrayList<>();
    Tmpl env;
    final LinkedHashMap<String, Expr> labels = new LinkedHashMap<>(), rewards = new LinkedHashMap<>();
    Expr terminal;
    public final List<String[]> trace = new ArrayList<>();
    public final List<String> warnings = new ArrayList<>(), errors = new ArrayList<>();
    public final Map<String, Object> resolution = new LinkedHashMap<>();
    public final Map<String, Object> traitFacts = new LinkedHashMap<>();
    private Map<String, Map<String, Integer>> distances;   // Map2DTrait: place -> place -> shortest path

    public Transform(TcoelModel m, Map<String, Object> spec, boolean aware, boolean counting) {
        this.m = m; this.spec = spec; this.aware = aware; this.counting = counting;
    }

    private void tr(String src, String tgt, String rule) { trace.add(new String[]{src, tgt, rule}); }

    // ================================================================== build templates

    public void build() {
        for (Param p : m.params) P.put(p.name, p.value);                                                      // R1
        P.put("PERIOD", m.period);
        P.put("SYNC_RATE", 2.0 / m.period);
        P.put("DEFAULT_RATE", 1.0);
        for (EnumType e : m.enums)
            for (int i = 0; i < e.literals.size(); i++) {
                if (lit.containsKey(e.literals.get(i)) || P.containsKey(e.literals.get(i))) errors.add("name clash: " + e.literals.get(i));
                lit.put(e.literals.get(i), i);
                tr(e.name + "." + e.literals.get(i), "const " + e.literals.get(i), "R1 Model2CTMC");
            }
        for (ComponentType ct : m.componentTypes) if (!ct.initiatorOnly) tmpls.add(template(ct, false));
        env = template(m.environment, true);
        for (EnsembleType e : m.ensembles) if ("modelled".equals(e.status)) ensemble(e);
        for (NamedExpr l : m.labels) { labels.put(l.name, Expr.parse(l.expr)); tr("label " + l.name, "label \"" + l.name + "\"", "R9 Label"); }
        for (NamedExpr r : m.rewards) { rewards.put(r.name, Expr.parse(r.expr)); tr("reward " + r.name, "rewards \"" + r.name + "\"", "R9 Reward"); }
        terminal = Expr.parse(m.terminal);
        if (!(terminal instanceof Bool)) tr("terminal " + m.terminal, "guard conjunct on all commands", "R10 Terminal");
    }

    private double eval(String s) { return Expr.parse(s).eval(constCtx()); }

    private Expr.Ctx constCtx() {
        return name -> P.containsKey(name) ? new Num(P.get(name)) : lit.containsKey(name) ? new Num(lit.get(name)) : null;
    }

    private Tmpl template(ComponentType ct, boolean isEnv) {
        Tmpl t = new Tmpl();
        t.ct = ct; t.env = isEnv;
        t.n = isEnv ? 1 : (int) Math.round(eval(ct.count));
        for (KnowledgeVar kv : ct.knowledge) {                                                                   // R2
            if ("opaque".equals(kv.type)) continue;
            LVar v = new LVar();
            v.name = kv.name; v.type = kv.type;
            switch (kv.type) {
                case "enum" -> {
                    EnumType et = m.enums.stream().filter(x -> x.name.equals(kv.enumType)).findFirst().orElseThrow(() -> new IllegalStateException("unknown enum " + kv.enumType));
                    v.lo = 0; v.hi = et.literals.size() - 1;
                    v.init = lit.get(kv.init);
                }
                case "bool" -> { v.lo = 0; v.hi = 1; v.init = Boolean.parseBoolean(kv.init) ? 1 : 0; }
                default -> {
                    v.lo = (int) Math.round(eval(kv.min)); v.hi = (int) Math.round(eval(kv.max));
                    double iv = eval(kv.init);
                    if (Math.abs(iv - Math.rint(iv)) > 1e-9) errors.add("non-integral init for " + kv.name + ": " + iv);
                    v.init = (int) Math.rint(iv);
                    if (v.init < v.lo || v.init > v.hi) errors.add("init out of range for " + kv.name);
                }
            }
            t.vars.add(v);
            tr(ct.name + "." + kv.name, "var " + kv.name + (isEnv ? "" : "_i / counters"), "R2 Knowledge2Var");
        }
        for (Predicate p : ct.predicates) { t.formulas.put(p.name, Expr.parse(p.expr)); tr(ct.name + "." + p.name, "formula " + p.name, "R3 Predicate2Formula"); }
        if (!ct.states.isEmpty()) resolve(t);
        Map<String, List<Expr>> phaseGuards = new LinkedHashMap<>();
        for (Action a : ct.actions) {                                                                            // R6 / R8
            int k = a.phases == null ? 1 : (int) Math.round(eval(a.phases));
            if (k > 1) {                                                                                         // R6' Erlang-k refinement
                if (t.vars.stream().noneMatch(v -> v.name.equals(a.phaseVar))) {
                    LVar pv = new LVar(); pv.name = a.phaseVar; pv.type = "int"; pv.lo = 0; pv.hi = k - 1; pv.init = 0;
                    t.vars.add(pv);
                    tr(ct.name + "." + a.name + " timing", "var " + a.phaseVar + " [0.." + (k - 1) + "]", "R6' PhaseRefinement (Erlang-" + k + ")");
                }
                phaseGuards.computeIfAbsent(a.phaseVar, x -> new ArrayList<>()).add(Expr.parse(a.guard));
            }
            LCmd c = new LCmd();
            c.action = a.name;
            c.guard = Expr.parse(a.guard);
            for (Update u : a.updates) c.upd.put(u.var, Expr.parse(u.expr));
            if (!aware && !a.trait.isEmpty()) {
                c.rate = new Id("DEFAULT_RATE");
                c.rule = "R6 Action2Command + default-rate rule (trait " + a.trait + " ignored)";
            } else {
                c.rate = Expr.parse(a.rate);
                c.rule = "R6 Action2Command + TR-" + (a.trait.isEmpty() ? "core" : a.trait);
            }
            c.src = ct.name + "." + a.name;
            if (k > 1) {
                Expr kr = Expr.bin("*", new Num(k), c.rate);
                Id pv = new Id(a.phaseVar);
                LCmd stage = new LCmd();
                stage.action = a.name + "_phase"; stage.rule = c.rule + " / R6' phase"; stage.src = c.src;
                stage.guard = Expr.and(c.guard, Expr.bin("<", pv, new Num(k - 1)));
                stage.upd.put(a.phaseVar, Expr.bin("+", pv, new Num(1)));
                stage.rate = kr;
                t.cmds.add(stage);
                c.guard = Expr.and(c.guard, Expr.bin("==", pv, new Num(k - 1)));
                c.upd.put(a.phaseVar, new Num(0));
                c.rate = kr;
            }
            t.cmds.add(c);
            tr(c.src, "command " + a.name, isEnv ? "R8 Environment2Module / " + c.rule : c.rule);
        }
        for (Map.Entry<String, List<Expr>> pg : phaseGuards.entrySet()) {
            LCmd r = new LCmd();
            r.action = "reset_" + pg.getKey(); r.rule = "R6' PhaseRefinement (interrupted)"; r.src = ct.name;
            r.guard = Expr.and(Expr.bin(">", new Id(pg.getKey()), new Num(0)), Expr.not(Expr.orAll(pg.getValue())));
            r.upd.put(pg.getKey(), new Num(0));
            r.rate = new Id("SYNC_RATE");
            t.cmds.add(r);
        }
        return t;
    }

    // ================================================================== R4/R5 resolution

    private static boolean isConnective(Expr e) {
        return e instanceof Un u && u.op.equals("!") || e instanceof Bin b && Set.of("&&", "||", "->", "<->").contains(b.op);
    }

    private static void atoms(Expr e, Set<String> states, LinkedHashMap<String, Expr> out) {
        if (e instanceof Bool) return;
        if (e instanceof Id i && states.contains(i.name)) return;
        if (isConnective(e)) {
            if (e instanceof Un u) atoms(u.e, states, out);
            else { atoms(((Bin) e).l, states, out); atoms(((Bin) e).r, states, out); }
            return;
        }
        out.putIfAbsent(e.src(), e);
    }

    private static Expr replaceAtoms(Expr e, Map<String, Boolean> val) {
        if (val.containsKey(e.src()) && !isConnective(e)) return new Bool(val.get(e.src()));
        return e.mapChildren(x -> replaceAtoms(x, val));
    }

    private void resolve(Tmpl t) {
        ComponentType ct = t.ct;
        List<String> atomic = new ArrayList<>();
        Map<String, StateDecl> composite = new LinkedHashMap<>();
        for (StateDecl s : ct.states) if (s.kind.equals("atomic")) atomic.add(s.name); else composite.put(s.name, s);
        Set<String> stateNames = new HashSet<>(atomic);
        stateNames.addAll(composite.keySet());
        Expr cons = Expr.parse(ct.constraint);
        LinkedHashMap<String, Expr> at = new LinkedHashMap<>();
        atoms(cons, stateNames, at);
        List<String> ak = new ArrayList<>(at.keySet());
        Map<String, Double> w = new HashMap<>();
        for (UtilityTerm u : ct.utility) w.put(u.state, u.weight);

        int k = ak.size(), s = atomic.size();
        List<Map<String, Object>> rows = new ArrayList<>();
        Map<String, List<Integer>> inMin = new LinkedHashMap<>(), wantMin = new LinkedHashMap<>();
        for (String a : atomic) inMin.put(a, new ArrayList<>());
        for (int v = 0; v < (1 << k); v++) {
            Map<String, Boolean> val = new HashMap<>();
            for (int j = 0; j < k; j++) val.put(ak.get(j), ((v >> j) & 1) == 1);
            Expr cv = replaceAtoms(cons, val);
            double bestU = Double.NEGATIVE_INFINITY;
            List<Integer> best = new ArrayList<>();
            for (int sub = 0; sub < (1 << s); sub++) {
                final int fs = sub;
                // TCOF StateSetOr is exclusive; StateSetAnd selects all children.
                // Child membership also implies membership in its parent group.
                boolean validGroups = true;
                for (StateDecl group : composite.values()) {
                    if (!Set.of("or", "and").contains(group.kind) || group.children.isEmpty())
                        throw new IllegalArgumentException("unsupported composite state: " + group.name);
                    int selectedChildren = 0;
                    for (String child : group.children) {
                        int childIndex = atomic.indexOf(child);
                        if (childIndex < 0)
                            throw new IllegalArgumentException("nested or unknown state child requires explicit semantics: " + child);
                        if (((fs >> childIndex) & 1) == 1) selectedChildren++;
                    }
                    if ((group.kind.equals("or") && selectedChildren > 1)
                            || (group.kind.equals("and") && selectedChildren > 0 && selectedChildren < group.children.size())) {
                        validGroups = false;
                        break;
                    }
                }
                if (!validGroups) continue;
                Expr r = cv.pe(name -> {
                    int ix = atomic.indexOf(name);
                    if (ix >= 0) return new Bool(((fs >> ix) & 1) == 1);
                    StateDecl cd = composite.get(name);
                    if (cd != null) {
                        boolean or = cd.kind.equals("or"), acc = !or;
                        for (String ch : cd.children) { boolean x = ((fs >> atomic.indexOf(ch)) & 1) == 1; acc = or ? acc || x : acc && x; }
                        return new Bool(acc);
                    }
                    return null;
                });
                if (!Expr.isConst(r)) throw new IllegalStateException("constraint not decidable after atom abstraction: " + r);
                if (!Expr.b(r)) continue;
                double u = 0;
                for (int ix = 0; ix < s; ix++) if (((sub >> ix) & 1) == 1) u += w.getOrDefault(atomic.get(ix), 0.0);
                if (u > bestU + 1e-12) { bestU = u; best.clear(); best.add(sub); }
                else if (Math.abs(u - bestU) <= 1e-12) best.add(sub);
            }
            Map<String, Object> row = new LinkedHashMap<>();
            Map<String, Object> av = new LinkedHashMap<>();
            for (String a : ak) av.put(a, val.get(a));
            row.put("atoms", av);
            if (best.isEmpty()) {
                row.put("selected", "UNSATISFIABLE");
                warnings.add(ct.name + ": no consistent state selection for " + av + " (state unchanged)");
                rows.add(row);
                continue;
            }
            // deterministic tie-break: fewest states, then declaration order
            best.sort(Comparator.comparingInt(Integer::bitCount).thenComparingInt(x -> x));
            int chosen = best.get(0);
            List<String> sel = new ArrayList<>();
            for (int ix = 0; ix < s; ix++) if (((chosen >> ix) & 1) == 1) sel.add(atomic.get(ix));
            row.put("selected", sel);
            for (String a : sel) inMin.get(a).add(v);
            if (ct.syncVar != null) {
                String sv = syncValue(ct, chosen, atomic);
                Set<String> alt = new TreeSet<>();
                for (int b : best) alt.add(syncValue(ct, b, atomic));
                if (alt.size() > 1) warnings.add(ct.name + ": optimal selections disagree on " + ct.syncVar + " for " + av + " -> " + alt + " (resolved by tie-break)");
                row.put(ct.syncVar, sv);
                wantMin.computeIfAbsent(sv, x -> new ArrayList<>()).add(v);
            }
            rows.add(row);
        }
        Map<String, Object> tbl = new LinkedHashMap<>();
        tbl.put("atoms", ak);
        tbl.put("tieBreak", "max utility, then fewest states, then smallest state bitmask (declaration order)");
        tbl.put("rows", rows);
        resolution.put(ct.name, tbl);

        for (String a : atomic) {
            t.formulas.put("in_" + a, dnf(inMin.get(a), ak, at));
            tr(ct.name + "." + a, "formula in_" + a, "R4 Resolution2Formula");
        }
        for (StateDecl cd : composite.values()) {
            List<Expr> ch = new ArrayList<>();
            for (String c : cd.children) ch.add(new Id("in_" + c));
            t.formulas.put("in_" + cd.name, cd.kind.equals("or") ? Expr.orAll(ch) : Expr.andAll(ch));
            tr(ct.name + "." + cd.name, "formula in_" + cd.name, "R4 Resolution2Formula");
        }
        if (ct.syncVar != null) {
            for (Map.Entry<String, List<Integer>> e : wantMin.entrySet()) {
                String fn = "want_" + e.getKey();
                t.formulas.put(fn, dnf(e.getValue(), ak, at));
                int self = ak.indexOf(Expr.bin("==", new Id(ct.syncVar), new Id(e.getKey())).src());
                if (self >= 0 && e.getValue().stream().allMatch(v -> ((v >> self) & 1) == 1)) {
                    tr(ct.name + ".syncFields -> " + e.getKey(), "formula " + fn + " (no command: value only retained, never raised)", "R5 Sync2Command");
                    continue;
                }
                LCmd c = new LCmd();
                c.action = "sync_" + e.getKey();
                c.guard = Expr.and(Expr.bin("!=", new Id(ct.syncVar), new Id(e.getKey())), new Id(fn));
                c.upd.put(ct.syncVar, new Id(e.getKey()));
                c.rate = new Id("SYNC_RATE");
                c.rule = "R5 Sync2Command";
                c.src = ct.name + ".syncFields";
                t.cmds.add(c);
                tr(c.src + " -> " + e.getKey(), "formula " + fn + " + sync command", "R5 Sync2Command");
            }
        }
    }

    private static String syncValue(ComponentType ct, int sub, List<String> atomic) {
        for (SyncRule r : ct.syncRules) { int ix = atomic.indexOf(r.state); if (ix >= 0 && ((sub >> ix) & 1) == 1) return r.value; }
        return ct.syncDefault;
    }

    /** Quine-McCluskey minimisation of a set of minterms over the atoms -> sum of products. */
    private static Expr dnf(List<Integer> minterms, List<String> ak, Map<String, Expr> at) {
        int k = ak.size();
        if (minterms.isEmpty()) return Expr.FALSE;
        if (minterms.size() == (1 << k)) return Expr.TRUE;
        // implicant = (value, mask) where mask bits are "don't care"
        Set<long[]> primes = new LinkedHashSet<>();
        Set<String> seenP = new HashSet<>();
        List<long[]> cur = new ArrayList<>();
        for (int mt : minterms) cur.add(new long[]{mt, 0});
        while (!cur.isEmpty()) {
            List<long[]> next = new ArrayList<>();
            Set<String> seen = new HashSet<>();
            boolean[] used = new boolean[cur.size()];
            for (int i = 0; i < cur.size(); i++)
                for (int j = i + 1; j < cur.size(); j++) {
                    long[] a = cur.get(i), b = cur.get(j);
                    if (a[1] != b[1]) continue;
                    long diff = a[0] ^ b[0];
                    if (Long.bitCount(diff) != 1) continue;
                    used[i] = used[j] = true;
                    long[] c = {a[0] & ~diff, a[1] | diff};
                    if (seen.add(c[0] + "/" + c[1])) next.add(c);
                }
            for (int i = 0; i < cur.size(); i++)
                if (!used[i] && seenP.add(cur.get(i)[0] + "/" + cur.get(i)[1])) primes.add(cur.get(i));
            cur = next;
        }
        // greedy cover
        Set<Integer> left = new TreeSet<>(minterms);
        List<long[]> cover = new ArrayList<>();
        while (!left.isEmpty()) {
            long[] bestP = null;
            int bestC = -1;
            for (long[] p : primes) {
                int c = 0;
                for (int mt : left) if ((mt & ~p[1]) == p[0]) c++;
                if (c > bestC) { bestC = c; bestP = p; }
            }
            cover.add(bestP);
            final long[] bp = bestP;
            left.removeIf(mt -> (mt & ~bp[1]) == bp[0]);
        }
        List<Expr> terms = new ArrayList<>();
        for (long[] p : cover) {
            List<Expr> lits = new ArrayList<>();
            for (int j = 0; j < k; j++) {
                if (((p[1] >> j) & 1) == 1) continue;
                Expr a = at.get(ak.get(j));
                lits.add(((p[0] >> j) & 1) == 1 ? a : Expr.not(a));
            }
            terms.add(Expr.andAll(lits));
        }
        return Expr.orAll(terms);
    }

    // ================================================================== R7 ensembles

    private void ensemble(EnsembleType e) {
        Tmpl t = tmpls.stream().filter(x -> x.ct.name.equals(e.memberType)).findFirst().orElse(null);
        if (t == null) { errors.add("ensemble " + e.name + ": member type " + e.memberType + " has no module"); return; }
        String elig = "elig_" + e.name, prio = "prio_" + e.name;
        t.formulas.put(elig, Expr.parse(e.eligibility));
        tr(e.name + ".membership(all)", "formula " + elig, "R7 Ensemble2Coordination");
        boolean usePrio = (aware || e.priorityTrait.isEmpty()) && factor("P");
        t.formulas.put(prio, usePrio ? Expr.parse(e.priority) : new Num(0));
        tr(e.name + ".utility(" + e.utilityFn + ")", "formula " + prio + (usePrio ? "" : " = 0 (trait " + e.priorityTrait + " ignored)"), "R7 Ensemble2Coordination");
        Expr cntElig = new Call("count", List.of(new Id(e.memberType), new Id(elig)));
        List<Expr> g = new ArrayList<>();
        g.add(new Id(elig));
        g.add(Expr.bin("!=", new Id(e.effectVar), new Id(e.effectValue)));
        g.add(Expr.bin(">=", cntElig, new Num(e.minCard)));
        if (e.maxCard < Integer.MAX_VALUE / 8) {
            // candidates ranked ahead of self: strictly higher priority, or equal priority and already a member
            // (stability tie-break; TCOF leaves ties to the solver, which a CTMC cannot express)
            Expr ahead = Expr.or(Expr.bin(">", new Id(prio), new Id("self." + prio)),
                    Expr.and(Expr.bin("==", new Id(prio), new Id("self." + prio)), Expr.bin("==", new Id(e.effectVar), new Id(e.effectValue))));
            Expr better = new Call("count", List.of(new Id(e.memberType), Expr.and(new Id(elig), ahead)));
            g.add(Expr.bin("<", better, new Num(e.maxCard)));
        }
        LCmd c = new LCmd();
        c.action = "join_" + e.name;
        c.guard = Expr.andAll(g);
        c.upd.put(e.effectVar, new Id(e.effectValue));
        boolean useDel = (aware || e.deliveryTrait.isEmpty()) && factor("D");
        // periodic decision with per-period success probability p: mean latency PERIOD * (1/p - 1/2)
        Expr pr = useDel ? Expr.parse(e.deliveryProb) : new Num(1);
        c.rate = Expr.bin("/", new Num(1), Expr.bin("*", new Id("PERIOD"), Expr.bin("-", Expr.bin("/", new Num(1), pr), new Num(0.5))));
        c.prob = pr;
        c.ens = e;
        c.rule = "R7 Ensemble2Coordination" + (useDel ? (e.deliveryTrait.isEmpty() ? "" : " + TR-" + e.deliveryTrait) : " (delivery trait ignored)");
        c.src = e.initiator + ".actuation(" + e.name + ")";
        t.cmds.add(c);
        tr(c.src, "command join_" + e.name + " in " + e.memberType, c.rule);
    }

    // ================================================================== Map2DTrait

    private Map<String, Map<String, Integer>> distances() {
        if (distances != null) return distances;
        distances = new LinkedHashMap<>();
        Map<String, Object> mp = Json.obj(spec.get("map"));
        if (mp.isEmpty()) return distances;
        int W = (int) Math.round((Double) mp.get("width")), H = (int) Math.round((Double) mp.get("height"));
        boolean[][] blocked = new boolean[W][H];
        for (Object o : Json.arr(mp.get("blocked"))) {
            List<Object> r = Json.arr(o);
            for (int x = (int) Math.round((Double) r.get(0)); x <= (int) Math.round((Double) r.get(2)); x++)
                for (int y = (int) Math.round((Double) r.get(1)); y <= (int) Math.round((Double) r.get(3)); y++) blocked[x][y] = true;
        }
        Map<String, int[]> places = new LinkedHashMap<>();
        for (Map.Entry<String, Object> e : Json.obj(mp.get("places")).entrySet()) {
            List<Object> xy = Json.arr(e.getValue());
            places.put(e.getKey(), new int[]{(int) Math.round((Double) xy.get(0)), (int) Math.round((Double) xy.get(1))});
        }
        for (Map.Entry<String, int[]> a : places.entrySet()) {
            int[][] d = new int[W][H];
            for (int[] row : d) Arrays.fill(row, -1);
            ArrayDeque<int[]> q = new ArrayDeque<>();
            d[a.getValue()[0]][a.getValue()[1]] = 0;
            q.add(a.getValue());
            while (!q.isEmpty()) {
                int[] c = q.poll();
                for (int[] dd : new int[][]{{1, 0}, {-1, 0}, {0, 1}, {0, -1}}) {
                    int x = c[0] + dd[0], y = c[1] + dd[1];
                    if (x < 0 || y < 0 || x >= W || y >= H || blocked[x][y] || d[x][y] >= 0) continue;
                    d[x][y] = d[c[0]][c[1]] + 1;
                    q.add(new int[]{x, y});
                }
            }
            Map<String, Integer> row = new LinkedHashMap<>();
            for (Map.Entry<String, int[]> b : places.entrySet()) row.put(b.getKey(), d[b.getValue()[0]][b.getValue()[1]]);
            distances.put(a.getKey(), row);
        }
        traitFacts.put("Map2DTrait.shortestPaths", distances);
        return distances;
    }

    /** TR-Map2DTrait: travel(locVar, Dest) and proximity(locVar, Dest) as case expressions over the location enum. */
    private Expr map2d(Call c) {
        String locVar = ((Id) c.args.get(0)).name, dest = ((Id) c.args.get(1)).name;
        Map<String, Map<String, Integer>> d = distances();
        if (d.isEmpty()) throw new IllegalStateException(c.fn + " needs a Map2DTrait map binding");
        Expr acc = new Num(0);
        List<String> places = new ArrayList<>(d.keySet());
        Collections.reverse(places);
        for (String p : places) {
            int dist = d.get(p).get(dest);
            double val;
            if (c.fn.equals("travel")) {
                if (dist <= 0) continue;
                // periodic movement: ceil(d / SPEED) successful periods, each succeeding with probability TRAFFIC
                val = P.get("TRAFFIC") / (P.get("PERIOD") * Math.ceil(dist / P.get("SPEED") - 1e-9));
            } else if (c.fn.equals("geometricPriority")) {
                Map<String,Object> binding = Json.obj(spec.get("sourceGeometry"));
                Map<String,Object> coords = Json.obj(binding.get("positions"));
                List<Object> xy = Json.arr(coords.get(p)), uv = Json.arr(coords.get(dest));
                if (xy.size()!=2 || uv.size()!=2) throw new IllegalArgumentException("Missing source coordinates for " + p + " or " + dest);
                double dx=((Number)xy.get(0)).doubleValue()-((Number)uv.get(0)).doubleValue();
                double dy=((Number)xy.get(1)).doubleValue()-((Number)uv.get(1)).doubleValue();
                val=100-Math.round(Math.hypot(dx,dy)/10000.0);
            } else val = -dist;
            acc = new Ite(Expr.bin("==", new Id(locVar), new Id(p)), new Num(val), acc);
        }
        return acc;
    }

    // ================================================================== encoding

    private String pn(String name) { return PRISM_RESERVED.contains(name) ? name + "_c" : name; }

    private boolean isGlobalName(String n) {
        if (P.containsKey(n) || lit.containsKey(n) || n.equals("ph")) return true;   // ph: DTMC period phase
        return env != null && env.localNames().contains(n);
    }

    // ---------- product encoding helpers

    private final LinkedHashMap<String, Expr> aggFormulas = new LinkedHashMap<>();
    private final Map<String, String> aggByKey = new HashMap<>();

    private Tmpl tmplOf(String type) {
        for (Tmpl t : tmpls) if (t.ct.name.equals(type)) return t;
        throw new IllegalStateException("unknown component type in count(): " + type);
    }

    /** Render an expression of template t for instance i (i = 0 for globals) in product encoding. */
    private Expr renderP(Expr e, Tmpl t, int i, int selfI) {
        if (e instanceof Id id) {
            String n = id.name;
            if (n.startsWith("self.")) return new Id(n.substring(5) + "_" + selfI);
            if (t != null && !t.env && t.localNames().contains(n)) return new Id(n + "_" + i);
            if (P.containsKey(n)) return new Id(pn(n));
            if (isGlobalName(n)) return id;
            throw new IllegalStateException("unresolved identifier '" + n + "'" + (t == null ? "" : " in " + t.ct.name));
        }
        if (e instanceof Call c) {
            if (c.fn.equals("count")) {
                String type = ((Id) c.args.get(0)).name;
                Tmpl mt = tmplOf(type);
                Expr pred = c.args.get(1);
                Set<String> ids = new HashSet<>();
                pred.collectIds(ids);
                boolean selfRef = ids.stream().anyMatch(x -> x.startsWith("self."));
                String key = type + "|" + pred.src() + "|" + (selfRef ? i : 0);
                String name = aggByKey.get(key);
                if (name == null) {
                    name = "cnt_" + (aggByKey.size() + 1) + (selfRef ? "_" + i : "");
                    aggByKey.put(key, name);
                    List<Expr> terms = new ArrayList<>();
                    for (int j = 1; j <= mt.n; j++) terms.add(new Ite(renderP(pred, mt, j, i), new Num(1), new Num(0)));
                    Expr sum = terms.get(0);
                    for (int j = 1; j < terms.size(); j++) sum = Expr.bin("+", sum, terms.get(j));
                    aggFormulas.put(name, sum);
                }
                return new Id(name);
            }
            if (c.fn.equals("travel") || c.fn.equals("proximity") || c.fn.equals("geometricPriority")) return renderP(map2d(c), t, i, selfI);
            if (t != null && t.formulas.containsKey(c.fn)) return renderP(new Id(c.fn), t, i, selfI);   // Scala predicate call with args
            return c.mapChildren(x -> renderP(x, t, i, selfI));
        }
        return e.mapChildren(x -> renderP(x, t, i, selfI));
    }

    // ---------- counting encoding helpers

    private final Map<String, List<Map<String, Integer>>> configs = new HashMap<>();

    private boolean probing;
    public final Map<String, Object> configStats = new LinkedHashMap<>();

    /** Locally reachable configurations of an agent type: closure of the initial configuration under the
     *  type's own commands, treating guards on other agents/environment as possibly true (sound over-approximation). */
    private List<Map<String, Integer>> configsOf(Tmpl t) {
        List<Map<String, Integer>> have = configs.get(t.ct.name);
        if (have != null) return have;
        long full = 1;
        for (LVar v : t.vars) full *= (v.hi - v.lo + 1);
        Map<String, Integer> init = new LinkedHashMap<>();
        for (LVar v : t.vars) init.put(v.name, v.init);
        List<Map<String, Integer>> out = new ArrayList<>();
        Set<Map<String, Integer>> seen = new HashSet<>();
        ArrayDeque<Map<String, Integer>> q = new ArrayDeque<>();
        out.add(init); seen.add(init); q.add(init);
        boolean was = probing;
        probing = true;
        configs.put(t.ct.name, out);            // allow self-referencing count() during probing
        while (!q.isEmpty()) {
            Map<String, Integer> c = q.poll();
            for (LCmd cmd : t.cmds) {
                Expr g = evalC(cmd.guard, t, c, null);
                if (Expr.isConst(g) && !Expr.b(g)) continue;
                Map<String, Integer> nx = new LinkedHashMap<>(c);
                boolean ok = true;
                for (Map.Entry<String, Expr> u : cmd.upd.entrySet()) {
                    Expr val = evalC(u.getValue(), t, c, null);
                    int x = (int) Math.round(Expr.d(val));
                    LVar lv = t.vars.stream().filter(v -> v.name.equals(u.getKey())).findFirst().orElseThrow();
                    if (x < lv.lo || x > lv.hi) { ok = false; break; }
                    nx.put(u.getKey(), x);
                }
                if (ok && seen.add(nx)) { out.add(nx); q.add(nx); }
            }
        }
        probing = was;
        configStats.put(t.ct.name, Map.of("fullProduct", full, "locallyReachable", out.size()));
        return out;
    }

    private String cvar(Tmpl t, int k) { return "n_" + t.ct.name + "_" + k; }

    /** Partially evaluate an expression of template t with own configuration `self` (may be null for globals). */
    private Expr evalC(Expr e, Tmpl t, Map<String, Integer> self, Map<String, Integer> other) {
        Map<String, Integer> me = other != null ? other : self;
        Expr.Ctx ctx = new Expr.Ctx() {
            public Expr id(String n) {
                if (n.equals("__aggregate__") || n.matches("n_\\w+_\\d+")) return null;   // counters stay symbolic
                if (n.startsWith("self.")) {
                    if (self == null) throw new IllegalStateException("self reference outside an agent context: " + n);
                    return evalC(new Id(n.substring(5)), t, self, null);
                }
                if (t != null && !t.env && me != null && t.localNames().contains(n)) return localValue(t, n, me, this);
                if (P.containsKey(n)) return new Num(P.get(n));
                if (lit.containsKey(n)) return new Num(lit.get(n));
                if (env != null && env.localNames().contains(n)) return null;
                throw new IllegalStateException("unresolved identifier '" + n + "'" + (t == null ? "" : " in " + t.ct.name));
            }
            public Expr call(Call c, Expr.Ctx s) {
                if (c.fn.equals("count")) {
                    if (probing) return new Id("__aggregate__");
                    Tmpl mt = tmplOf(((Id) c.args.get(0)).name);
                    List<Map<String, Integer>> cs = configsOf(mt);
                    Expr sum = null;
                    for (int k = 0; k < cs.size(); k++) {
                        Expr r = evalC(c.args.get(1), mt, mt == t ? self : null, cs.get(k));
                        if (!Expr.isConst(r)) throw new IllegalStateException("count() predicate must be local: " + c.args.get(1).src());
                        if (Expr.b(r)) sum = sum == null ? new Id(cvar(mt, k)) : Expr.bin("+", sum, new Id(cvar(mt, k)));
                    }
                    return sum == null ? new Num(0) : sum;
                }
                if (c.fn.equals("travel") || c.fn.equals("proximity") || c.fn.equals("geometricPriority")) return map2d(c);
                if (t != null && t.formulas.containsKey(c.fn)) return new Id(c.fn);
                return null;
            }
        };
        return e.pe(ctx);
    }

    private Expr localValue(Tmpl t, String n, Map<String, Integer> cfg, Expr.Ctx ctx) {
        for (LVar v : t.vars) if (v.name.equals(n)) return v.type.equals("bool") ? new Bool(cfg.get(n) == 1) : new Num(cfg.get(n));
        Expr f = t.formulas.get(n);
        if (f != null) return f.pe(ctx);
        return null;
    }

    // ---------- assemble target model

    public PrismModel encode() {
        PrismModel pm = new PrismModel();
        pm.name = m.name;
        pm.encoding = counting ? "counting" : "product";
        pm.mode = aware ? "trait-aware" : "trait-agnostic";
        for (Map.Entry<String, Double> e : P.entrySet()) {
            Constant c = new Constant();
            c.name = pn(e.getKey());
            boolean integral = Math.abs(e.getValue() - Math.rint(e.getValue())) < 1e-12;
            c.type = integral ? "int" : "double";
            c.value = Expr.fmt(e.getValue());
            pm.constants.add(c);
        }
        for (Map.Entry<String, Integer> e : lit.entrySet()) { Constant c = new Constant(); c.name = e.getKey(); c.type = "int"; c.value = String.valueOf(e.getValue()); pm.constants.add(c); }

        Expr term = terminal instanceof Bool b && !b.v ? null : Expr.not(terminal);
        LinkedHashMap<String, Expr> formulas = new LinkedHashMap<>();
        // environment module (R8)
        for (Map.Entry<String, Expr> f : env.formulas.entrySet()) formulas.put(f.getKey(), counting ? evalC(f.getValue(), env, null, null) : renderP(f.getValue(), env, 0, 0));
        if (!env.vars.isEmpty() || !env.cmds.isEmpty()) {
            PModule em = new PModule();
            em.name = "Environment";
            for (LVar v : env.vars) em.variables.add(var(v.name, v));
            for (LCmd c : env.cmds) {
                Expr g = c.guard, r = c.rate;
                g = counting ? evalC(g, env, null, null) : renderP(g, env, 0, 0);
                r = counting ? evalC(r, env, null, null) : renderP(r, env, 0, 0);
                addCmd(em, c.action, g, term, r, constRate(c.rate), c.upd, x -> counting ? evalC(x, env, null, null) : renderP(x, env, 0, 0), null);
            }
            pm.modules.add(em);
        }
        for (Tmpl t : tmpls) {
            if (!counting) {
                for (int i = 1; i <= t.n; i++) {
                    final int fi = i;
                    for (Map.Entry<String, Expr> f : t.formulas.entrySet()) formulas.put(f.getKey() + "_" + i, renderP(f.getValue(), t, i, i));
                    PModule md = new PModule();
                    md.name = t.ct.name + "_" + i;
                    for (LVar v : t.vars) md.variables.add(var(v.name + "_" + i, v));
                    for (LCmd c : t.cmds)
                        addCmd(md, c.action, renderP(c.guard, t, i, i), term, renderP(c.rate, t, i, i), constRate(c.rate), c.upd, x -> renderP(x, t, fi, fi), n -> n + "_" + fi);
                    pm.modules.add(md);
                }
            } else {
                PModule md = new PModule();
                md.name = t.ct.name + "_counts";
                List<Map<String, Integer>> cs = configsOf(t);
                Map<String, Integer> init = new LinkedHashMap<>();
                for (LVar v : t.vars) init.put(v.name, v.init);
                for (int k = 0; k < cs.size(); k++) {
                    Variable v = new Variable();
                    v.name = cvar(t, k); v.type = "int"; v.low = 0; v.high = t.n;
                    v.init = cs.get(k).equals(init) ? String.valueOf(t.n) : "0";
                    md.variables.add(v);
                    tr(t.ct.name + " configuration " + cs.get(k), "var " + v.name, "R2 Knowledge2Var (counting)");
                }
                for (LCmd c : t.cmds) {
                    for (int k = 0; k < cs.size(); k++) {
                        Map<String, Integer> self = cs.get(k);
                        Expr g = evalC(c.guard, t, self, null);
                        if (Expr.isConst(g) && !Expr.b(g)) continue;
                        Map<String, Integer> nx = new LinkedHashMap<>(self);
                        boolean ok = true;
                        for (Map.Entry<String, Expr> u : c.upd.entrySet()) {
                            Expr val = evalC(u.getValue(), t, self, null);
                            if (!Expr.isConst(val)) throw new IllegalStateException("non-local update in counting encoding: " + u.getValue().src());
                            int x = (int) Math.round(Expr.d(val));
                            LVar lv = t.vars.stream().filter(v -> v.name.equals(u.getKey())).findFirst().orElseThrow();
                            if (x < lv.lo || x > lv.hi) { ok = false; break; }
                            nx.put(u.getKey(), x);
                        }
                        if (!ok || nx.equals(self)) continue;
                        int k2 = cs.indexOf(nx);
                        Expr r = evalC(c.rate, t, self, null);
                        if (Expr.isConst(r) && Expr.d(r) <= 0) continue;
                        Command cmd = new Command();
                        cmd.action = c.action;
                        Expr guard = Expr.and(Expr.and(Expr.bin(">", new Id(cvar(t, k)), new Num(0)), Expr.bin("<", new Id(cvar(t, k2)), new Num(t.n))), g);
                        if (term != null) guard = Expr.and(guard, term);
                        if (!Expr.isConst(r)) guard = Expr.and(guard, Expr.bin(">", r, new Num(0)));
                        cmd.guard = guard.pe(n -> null).prism();
                        cmd.rate = Expr.bin("*", new Id(cvar(t, k)), r).prism();
                        cmd.assignments.add(assign(cvar(t, k), cvar(t, k) + " - 1"));
                        cmd.assignments.add(assign(cvar(t, k2), cvar(t, k2) + " + 1"));
                        md.commands.add(cmd);
                    }
                }
                pm.modules.add(md);
            }
        }
        for (Map.Entry<String, Expr> l : labels.entrySet()) {
            Label lb = new Label(); lb.name = l.getKey();
            lb.expr = (counting ? evalC(l.getValue(), null, null, null) : renderP(l.getValue(), null, 0, 0)).prism();
            pm.labels.add(lb);
        }
        for (Map.Entry<String, Expr> r : rewards.entrySet()) {
            Reward rw = new Reward(); rw.name = r.getKey();
            rw.expr = (counting ? evalC(r.getValue(), null, null, null) : renderP(r.getValue(), null, 0, 0)).prism();
            pm.rewards.add(rw);
        }
        formulas.putAll(aggFormulas);
        for (String f : topo(formulas)) { Formula fo = new Formula(); fo.name = f; fo.expr = formulas.get(f).prism(); pm.formulas.add(fo); }
        for (Requirement q : m.requirements) {
            Property p = new Property(); p.id = q.id; p.formula = q.csl; p.requirement = q.text; pm.properties.add(p);
            tr("requirement " + q.id, "property " + q.csl, "R9 Requirement2Property");
        }
        for (String[] t : trace) { TraceLink tl = new TraceLink(); tl.source = t[0]; tl.target = t[1]; tl.rule = t[2]; pm.traces.add(tl); }
        return pm;
    }


    // ================================================================== DTMC (periodic) encoding

    /** Synchronous discrete-time encoding of the TCOF period: phase 0 = ensemble initiator effects (R7),
     *  phase 1 = state resolution and write-back (R4/R5), phase 2 = actuation and environment (R6/R8).
     *  One period = 3 steps of the shared [step] action. Product encoding only. */
    public PrismModel encodeDtmc() {
        PrismModel pm = new PrismModel();
        pm.name = m.name;
        pm.encoding = "dtmc-product";
        pm.mode = aware ? "trait-aware" : "trait-agnostic";
        for (Map.Entry<String, Double> e : P.entrySet()) {
            Constant c = new Constant();
            c.name = pn(e.getKey());
            c.type = Math.abs(e.getValue() - Math.rint(e.getValue())) < 1e-12 ? "int" : "double";
            c.value = Expr.fmt(e.getValue());
            pm.constants.add(c);
        }
        for (Map.Entry<String, Integer> e : lit.entrySet()) { Constant c = new Constant(); c.name = e.getKey(); c.type = "int"; c.value = String.valueOf(e.getValue()); pm.constants.add(c); }
        LinkedHashMap<String, Expr> formulas = new LinkedHashMap<>();
        for (Map.Entry<String, Expr> f : env.formulas.entrySet()) formulas.put(f.getKey(), renderP(f.getValue(), env, 0, 0));
        for (Tmpl t : tmpls) for (int i = 1; i <= t.n; i++) for (Map.Entry<String, Expr> f : t.formulas.entrySet()) formulas.put(f.getKey() + "_" + i, renderP(f.getValue(), t, i, i));

        PModule clock = new PModule();
        clock.name = "Period";
        Variable ph = new Variable(); ph.name = "ph"; ph.type = "int"; ph.low = 0; ph.high = 2; ph.init = "0";
        clock.variables.add(ph);
        Command tick = new Command(); tick.action = "step"; tick.guard = "true"; tick.rate = "1";
        tick.assignments.add(assign("ph", "(ph = 2 ? 0 : ph + 1)"));
        clock.commands.add(tick);
        pm.modules.add(clock);
        Expr term = terminal instanceof Bool b && !b.v ? null : Expr.not(terminal);

        List<Tmpl> all = new ArrayList<>(tmpls);
        all.add(env);
        for (Tmpl t : all) {
            // variable groups: variables updated together by one action (union-find); one module per group
            Map<String, String> parent = new LinkedHashMap<>();
            for (LVar v : t.vars) parent.put(v.name, v.name);
            Function<String, String> find = new Function<>() { public String apply(String x) { while (!parent.get(x).equals(x)) x = parent.get(x); return x; } };
            for (Action a : t.ct.actions) {
                List<String> vs = new ArrayList<>();
                for (Update u : a.updates) vs.add(u.var);
                if (a.phaseVar != null && parent.containsKey(a.phaseVar)) vs.add(a.phaseVar);
                for (int j = 1; j < vs.size(); j++) parent.put(find.apply(vs.get(j)), find.apply(vs.get(0)));
            }
            LinkedHashMap<String, List<String>> groups = new LinkedHashMap<>();
            for (LVar v : t.vars) groups.computeIfAbsent(find.apply(v.name), x -> new ArrayList<>()).add(v.name);
            int copies = t.env ? 1 : t.n;
            for (int i = 1; i <= copies; i++) {
                final int fi = i, ii = t.env ? 0 : i;
                Function<Expr, Expr> R = x -> renderP(x, t, ii, ii);
                Function<String, String> V = n -> t.env ? n : n + "_" + fi;
                for (Map.Entry<String, List<String>> g : groups.entrySet()) {
                    PModule md = new PModule();
                    md.name = (t.env ? "Environment" : t.ct.name + "_" + i) + "_" + g.getKey();
                    for (LVar v : t.vars) if (g.getValue().contains(v.name)) md.variables.add(var(V.apply(v.name), v));
                    List<Expr> active = new ArrayList<>();
                    // phase 0: initiator effects (join) on this group
                    for (LCmd c : t.cmds) {
                        if (c.prob == null || !g.getValue().containsAll(c.upd.keySet())) continue;
                        Expr jg = R.apply(c.guard);
                        if (c.ens != null && !t.env) {
                            // synchronous step: the initiator selects within one period, so rank candidates
                            // by (priority, membership, index) instead of letting all tied candidates join at once
                            EnsembleType e = c.ens;
                            String el = "elig_" + e.name, pr = "prio_" + e.name;
                            List<Expr> terms = new ArrayList<>();
                            for (int j = 1; j <= t.n; j++) {
                                if (j == i) continue;
                                Expr pj = new Id(pr + "_" + j), pi = new Id(pr + "_" + i);
                                Expr ahead = Expr.or(Expr.bin(">", pj, pi), Expr.and(Expr.bin("==", pj, pi),
                                        Expr.or(Expr.bin("==", new Id(e.effectVar + "_" + j), new Id(e.effectValue)), new Bool(j < i))));
                                terms.add(new Ite(Expr.and(new Id(el + "_" + j), ahead), new Num(1), new Num(0)));
                            }
                            Expr sum = terms.isEmpty() ? new Num(0) : terms.get(0);
                            for (int j = 1; j < terms.size(); j++) sum = Expr.bin("+", sum, terms.get(j));
                            Expr cnt = renderP(new Call("count", List.of(new Id(e.memberType), new Id(el))), t, i, i);
                            jg = Expr.andAll(List.of(new Id(el + "_" + i), Expr.bin("!=", new Id(e.effectVar + "_" + i), new Id(e.effectValue)),
                                    Expr.bin(">=", cnt, new Num(e.minCard)), Expr.bin("<", sum, new Num(e.maxCard))));
                        }
                        Expr gd = Expr.and(Expr.bin("==", new Id("ph"), new Num(0)), jg);
                        if (term != null) gd = Expr.and(gd, Expr.not(renderP(terminal, null, 0, 0)));
                        active.add(gd);
                        Expr p = R.apply(c.prob);
                        List<Assignment> as = new ArrayList<>();
                        for (Map.Entry<String, Expr> u : c.upd.entrySet()) as.add(assign(V.apply(u.getKey()), R.apply(u.getValue()).prism()));
                        md.commands.add(dcmd(c.action, gd, List.of(p, Expr.bin("-", new Num(1), p)), List.of(as, List.of())));
                        tr(c.src, "phase-0 command in " + md.name, "R7 (DTMC: per-period delivery probability)");
                    }
                    // phase 1: write-back of the resolved states
                    if (t.ct.syncVar != null && g.getValue().contains(t.ct.syncVar)) {
                        Expr val = new Id(t.ct.syncVar);
                        List<String> wants = new ArrayList<>();
                        for (String f : t.formulas.keySet()) if (f.startsWith("want_")) wants.add(f);
                        Collections.reverse(wants);
                        for (String w : wants) val = new Ite(new Id(w), new Id(w.substring(5)), val);
                        Expr gd = Expr.bin("==", new Id("ph"), new Num(1));
                        if (term != null) gd = Expr.and(gd, Expr.not(renderP(terminal, null, 0, 0)));
                        active.add(gd);
                        md.commands.add(dcmd("sync", gd, List.of(new Num(1)), List.of(List.of(assign(V.apply(t.ct.syncVar), R.apply(val).prism())))));
                        tr(t.ct.name + ".syncFields", "phase-1 command in " + md.name, "R5 (DTMC: deterministic write-back)");
                    }
                    // phase 2: actuation / environment effects
                    Map<String, List<Expr>> phaseGuards = new LinkedHashMap<>();
                    Map<String, List<Object[]>> drifts = new LinkedHashMap<>();
                    for (Action a : t.ct.actions) {
                        if (a.updates.isEmpty() || !g.getValue().contains(a.updates.get(0).var)) continue;
                        Expr ga = Expr.and(Expr.bin("==", new Id("ph"), new Num(2)), Expr.parse(a.guard));
                        if (!(terminal instanceof Bool bb && !bb.v)) ga = Expr.and(ga, Expr.not(terminal));
                        boolean useTrait = aware || a.trait.isEmpty();
                        Expr rate = useTrait ? Expr.parse(a.rate) : new Id("DEFAULT_RATE");
                        if (rate instanceof Call c && c.fn.equals("travel") && a.phaseVar != null) {
                            // TR-Map2D (periodic): ceil(d/SPEED) successful moves, each with probability TRAFFIC
                            Expr steps = travelSteps(c), q = new Id("TRAFFIC");
                            Id pv = new Id(a.phaseVar);
                            Expr gs = Expr.and(ga, Expr.bin("<", pv, Expr.bin("-", steps, new Num(1))));
                            Expr gf = Expr.and(ga, Expr.bin("==", pv, Expr.bin("-", steps, new Num(1))));
                            active.add(R.apply(gs)); active.add(R.apply(gf));
                            md.commands.add(dcmd(a.name + "_progress", R.apply(gs), List.of(R.apply(q), R.apply(Expr.bin("-", new Num(1), q))),
                                    List.of(List.of(assign(V.apply(a.phaseVar), V.apply(a.phaseVar) + " + 1")), List.of())));
                            List<Assignment> fin = new ArrayList<>();
                            for (Update u : a.updates) fin.add(assign(V.apply(u.var), R.apply(Expr.parse(u.expr)).prism()));
                            fin.add(assign(V.apply(a.phaseVar), "0"));
                            md.commands.add(dcmd(a.name, R.apply(gf), List.of(R.apply(q), R.apply(Expr.bin("-", new Num(1), q))), List.of(fin, List.of())));
                            phaseGuards.computeIfAbsent(a.phaseVar, x -> new ArrayList<>()).add(Expr.parse(a.guard));
                            tr(t.ct.name + "." + a.name, "phase-2 travel commands in " + md.name, "R6 + TR-Map2DTrait (DTMC: ceil(d/v) moves w.p. TRAFFIC)");
                            continue;
                        }
                        if (rate instanceof Call c && c.fn.equals("travel")) rate = map2d(c);
                        Expr mu = Expr.bin("*", rate, new Id("PERIOD"));
                        Update u0 = a.updates.get(0);
                        Expr ue = Expr.parse(u0.expr);
                        int dir = 0;
                        if (a.updates.size() == 1 && ue instanceof Bin bu && bu.l instanceof Id li && li.name.equals(u0.var) && bu.r instanceof Num nr && nr.v == 1)
                            dir = bu.op.equals("+") ? 1 : bu.op.equals("-") ? -1 : 0;
                        LVar lv = t.vars.stream().filter(v -> v.name.equals(u0.var)).findFirst().orElseThrow();
                        Expr gr = R.apply(ga);
                        Expr rmu = R.apply(mu);
                        if (!Expr.isConst(rmu.pe(constCtx()))) gr = Expr.and(gr, Expr.bin(">", rmu, new Num(0)));
                        active.add(gr);
                        if (dir != 0) {
                            active.remove(active.size() - 1);
                            drifts.computeIfAbsent(u0.var, x -> new ArrayList<>()).add(new Object[]{R.apply(ga), rmu, dir, a, lv});
                            continue;
                        }
                        if (false) {
                            // (superseded by the net-drift command below)
                            String vn = V.apply(u0.var);
                            Expr fl = new Call("floor", List.of(rmu));
                            Expr frac = Expr.bin("-", rmu, fl);
                            String a1 = dir > 0 ? "min(" + lv.hi + ", " + vn + " + " + fl.prism() + ")" : "max(" + lv.lo + ", " + vn + " - " + fl.prism() + ")";
                            String a2 = dir > 0 ? "min(" + lv.hi + ", " + vn + " + " + fl.prism() + " + 1)" : "max(" + lv.lo + ", " + vn + " - " + fl.prism() + " - 1)";
                            md.commands.add(dcmd(a.name, gr, List.of(Expr.bin("-", new Num(1), frac), frac), List.of(List.of(assign(vn, a1)), List.of(assign(vn, a2)))));
                            tr(t.ct.name + "." + a.name, "phase-2 drift command in " + md.name, "R6 + TR-" + (a.trait.isEmpty() ? "core" : a.trait) + " (DTMC: mean-preserving integer jump)");
                        } else {
                            Expr p = new Call("min", List.of(new Num(1), rmu));
                            List<Assignment> as = new ArrayList<>();
                            for (Update u : a.updates) as.add(assign(V.apply(u.var), R.apply(Expr.parse(u.expr)).prism()));
                            md.commands.add(dcmd(a.name, gr, List.of(p, Expr.bin("-", new Num(1), p)), List.of(as, List.of())));
                            tr(t.ct.name + "." + a.name, "phase-2 command in " + md.name, "R6 + TR-" + (a.trait.isEmpty() ? "core" : a.trait) + " (DTMC: per-period probability)");
                        }
                    }
                    for (Map.Entry<String, List<Object[]>> dv : drifts.entrySet()) {
                        String vn = V.apply(dv.getKey());
                        LVar lv = (LVar) dv.getValue().get(0)[4];
                        List<Expr> gs = new ArrayList<>();
                        Expr mu = null;
                        StringBuilder names = new StringBuilder();
                        for (Object[] d : dv.getValue()) {
                            Expr gd = (Expr) d[0], m = (Expr) d[1];
                            int dir = (Integer) d[2];
                            gs.add(gd);
                            Expr dterm = new Ite(gd, dir > 0 ? m : Expr.bin("*", new Num(-1), m), new Num(0));
                            mu = mu == null ? dterm : Expr.bin("+", mu, dterm);
                            names.append(names.length() == 0 ? "" : "+").append(((Action) d[3]).name);
                            tr(t.ct.name + "." + ((Action) d[3]).name, "phase-2 net-drift command in " + md.name,
                                    "R6 + TR-" + (((Action) d[3]).trait.isEmpty() ? "core" : ((Action) d[3]).trait) + " (DTMC: mean-preserving integer jump; concurrent drifts on one variable add)");
                        }
                        Expr gor = Expr.orAll(gs);
                        active.add(gor);
                        Expr fl = new Call("floor", List.of(mu));
                        Expr frac = Expr.bin("-", mu, fl);
                        String a1 = "max(" + lv.lo + ", min(" + lv.hi + ", " + vn + " + " + fl.prism() + "))";
                        String a2 = "max(" + lv.lo + ", min(" + lv.hi + ", " + vn + " + " + fl.prism() + " + 1))";
                        md.commands.add(dcmd(names.toString(), gor, List.of(Expr.bin("-", new Num(1), frac), frac), List.of(List.of(assign(vn, a1)), List.of(assign(vn, a2)))));
                    }
                    for (Map.Entry<String, List<Expr>> pg : phaseGuards.entrySet()) {
                        if (!g.getValue().contains(pg.getKey())) continue;
                        Expr gd = R.apply(Expr.and(Expr.and(Expr.bin("==", new Id("ph"), new Num(2)), Expr.bin(">", new Id(pg.getKey()), new Num(0))), Expr.not(Expr.orAll(pg.getValue()))));
                        active.add(gd);
                        md.commands.add(dcmd("reset_" + pg.getKey(), gd, List.of(new Num(1)), List.of(List.of(assign(V.apply(pg.getKey()), "0")))));
                    }
                    Expr idle = active.isEmpty() ? Expr.TRUE : Expr.not(Expr.orAll(active));
                    md.commands.add(dcmd("idle", idle, List.of(new Num(1)), List.of(List.of())));
                    pm.modules.add(md);
                }
            }
        }
        for (Map.Entry<String, Expr> l : labels.entrySet()) { Label lb = new Label(); lb.name = l.getKey(); lb.expr = renderP(l.getValue(), null, 0, 0).prism(); pm.labels.add(lb); }
        for (Map.Entry<String, Expr> r : rewards.entrySet()) {
            Reward rw = new Reward(); rw.name = r.getKey();
            rw.expr = "ph = 2 : " + renderP(r.getValue(), null, 0, 0).prism();     // counted once per period
            pm.rewards.add(rw);
        }
        formulas.putAll(aggFormulas);
        for (String f : topo(formulas)) { Formula fo = new Formula(); fo.name = f; fo.expr = formulas.get(f).prism(); pm.formulas.add(fo); }
        for (Requirement q : m.requirements) {
            Property p = new Property(); p.id = q.id; p.requirement = q.text;
            // one period = 3 steps
            java.util.regex.Matcher mt = java.util.regex.Pattern.compile("([FCU])<=(\\d+)").matcher(q.csl);
            StringBuffer sb = new StringBuffer();
            while (mt.find()) mt.appendReplacement(sb, mt.group(1) + "<=" + (3 * Integer.parseInt(mt.group(2))));
            mt.appendTail(sb);
            p.formula = sb.toString();
            pm.properties.add(p);
        }
        for (String[] t : trace) { TraceLink tl = new TraceLink(); tl.source = t[0]; tl.target = t[1]; tl.rule = t[2]; pm.traces.add(tl); }
        return pm;
    }

    private Expr travelSteps(Call c) {
        if (!factor("T")) return new Num(commonTravelSteps());
        String locVar = ((Id) c.args.get(0)).name, dest = ((Id) c.args.get(1)).name;
        Map<String, Map<String, Integer>> d = distances();
        Expr acc = new Num(1);
        for (String p : d.keySet()) {
            int dist = d.get(p).get(dest);
            if (dist <= 0) continue;
            acc = new Ite(Expr.bin("==", new Id(locVar), new Id(p)), new Num(Math.ceil(dist / P.get("SPEED") - 1e-9)), acc);
        }
        return acc;
    }

    // Explicit Step 5 switches; absent switches preserve the legacy behaviour.
    private boolean factor(String key) {
        Map<String,Object> f = Json.obj(spec.get("step5Factors"));
        Object v = f.get(key);
        if (v == null) return true;
        if (!(v instanceof Boolean)) throw new IllegalArgumentException("Factor " + key + " must be boolean");
        return (Boolean)v;
    }

    private int commonTravelSteps() {
        List<Integer> counts = new ArrayList<>();
        for (Map<String,Integer> row : distances().values()) for (int d : row.values())
            if (d > 0) counts.add((int)Math.ceil(d/P.get("SPEED")-1e-9));
        if (counts.isEmpty()) throw new IllegalArgumentException("No positive route lengths");
        Collections.sort(counts);
        int n=counts.size();
        return (int)Math.ceil((counts.get((n-1)/2)+counts.get(n/2))/2.0);
    }

    /** Max number of travel steps (domain of the DTMC progress variable). */
    public int maxTravelSteps() {
        Map<String, Map<String, Integer>> d = distances();
        int mx = 1;
        for (Map<String, Integer> row : d.values()) for (int x : row.values()) mx = Math.max(mx, (int) Math.ceil(x / P.getOrDefault("SPEED", 1.0) - 1e-9));
        return mx;
    }

    private static Command dcmd(String action, Expr guard, List<Expr> probs, List<List<Assignment>> branches) {
        Command c = new Command();
        c.action = action;
        c.guard = guard.prism();
        c.rate = probs.size() == 1 ? probs.get(0).prism() : "";
        for (int b = 0; b < probs.size(); b++) {
            Branch br = new Branch();
            br.prob = probs.get(b).prism();
            br.assignments.addAll(branches.get(b));
            c.branches.add(br);
        }
        return c;
    }

    private static Assignment assign(String v, String e) { Assignment a = new Assignment(); a.var = v; a.expr = e; return a; }

    private Variable var(String name, LVar v) {
        Variable x = new Variable();
        x.name = name;
        x.type = v.type.equals("bool") ? "bool" : "int";
        x.low = v.lo; x.high = v.hi;
        x.init = v.type.equals("bool") ? (v.init == 1 ? "true" : "false") : String.valueOf(v.init);
        return x;
    }

    /** Rate value if it is a positive constant independent of the state, else NaN. */
    private double constRate(Expr rate) {
        Expr r = rate.pe(constCtx());
        return Expr.isConst(r) ? Expr.d(r) : Double.NaN;
    }

    private void addCmd(PModule md, String action, Expr g, Expr term, Expr r, double constRate, Map<String, Expr> upd, Function<Expr, Expr> render, Function<String, String> varName) {
        Command cmd = new Command();
        cmd.action = action;
        Expr guard = g;
        if (term != null) guard = Expr.and(guard, term);
        Expr rr = r.pe(n -> null);
        if (constRate <= 0 || (Expr.isConst(rr) && Expr.d(rr) <= 0)) return;
        if (Double.isNaN(constRate) && !Expr.isConst(rr)) guard = Expr.and(guard, Expr.bin(">", rr, new Num(0)));
        cmd.guard = guard.prism();
        cmd.rate = rr.prism();
        for (Map.Entry<String, Expr> u : upd.entrySet())
            cmd.assignments.add(assign(varName == null ? u.getKey() : varName.apply(u.getKey()), render.apply(u.getValue()).prism()));
        md.commands.add(cmd);
    }

    private static List<String> topo(LinkedHashMap<String, Expr> fs) {
        List<String> out = new ArrayList<>();
        Set<String> done = new HashSet<>(), busy = new HashSet<>();
        for (String f : fs.keySet()) visit(f, fs, out, done, busy);
        return out;
    }

    private static void visit(String f, Map<String, Expr> fs, List<String> out, Set<String> done, Set<String> busy) {
        if (done.contains(f)) return;
        if (!busy.add(f)) throw new IllegalStateException("cyclic formula " + f);
        Set<String> ids = new HashSet<>();
        fs.get(f).collectIds(ids);
        for (String d : ids) if (fs.containsKey(d)) visit(d, fs, out, done, busy);
        done.add(f);
        out.add(f);
    }

    // ================================================================== PRISM text

    public static String prismText(PrismModel pm) {
        StringBuilder b = new StringBuilder();
        b.append("// Generated by ExGenT v2 (").append(pm.mode).append(", ").append(pm.encoding).append(" encoding) for ").append(pm.name).append("\n");
        boolean dtmc = pm.encoding.startsWith("dtmc");
        b.append(dtmc ? "dtmc\n\n" : "ctmc\n\n");
        for (Constant c : pm.constants) b.append("const ").append(c.type).append(" ").append(c.name).append(" = ").append(c.value).append(";\n");
        b.append("\n");
        for (Formula f : pm.formulas) b.append("formula ").append(f.name).append(" = ").append(f.expr).append(";\n");
        b.append("\n");
        for (PModule md : pm.modules) {
            b.append("module ").append(md.name).append("\n");
            for (Variable v : md.variables)
                b.append("  ").append(v.name).append(" : ").append(v.type.equals("bool") ? "bool" : "[" + v.low + ".." + v.high + "]").append(" init ").append(v.init).append(";\n");
            for (Command c : md.commands) {
                b.append(dtmc ? "  [step] " : "  [] ").append(c.guard).append(" -> ");
                if (!c.branches.isEmpty()) {
                    StringJoiner bj = new StringJoiner(" + ");
                    for (Branch br : c.branches) {
                        StringJoiner j = new StringJoiner(" & ");
                        for (Assignment a : br.assignments) j.add("(" + a.var + "'=" + a.expr + ")");
                        bj.add(br.prob + " : " + (br.assignments.isEmpty() ? "true" : j.toString()));
                    }
                    b.append(bj);
                } else {
                    b.append(c.rate).append(" : ");
                    StringJoiner j = new StringJoiner(" & ");
                    for (Assignment a : c.assignments) j.add("(" + a.var + "'=" + a.expr + ")");
                    b.append(c.assignments.isEmpty() ? "true" : j.toString());
                }
                b.append(";  // ").append(c.action).append("\n");
            }
            b.append("endmodule\n\n");
        }
        for (Label l : pm.labels) b.append("label \"").append(l.name).append("\" = ").append(l.expr).append(";\n");
        b.append("\n");
        for (Reward r : pm.rewards) b.append("rewards \"").append(r.name).append("\"\n  ").append(r.expr.contains(" : ") ? r.expr : "true : " + r.expr).append(";\nendrewards\n\n");
        return b.toString();
    }

    public static String propsText(PrismModel pm) {
        StringBuilder b = new StringBuilder("// Requirements -> CSL (generated by ExGenT v2)\n");
        for (Property p : pm.properties) b.append("// ").append(p.id).append(": ").append(p.requirement).append("\n").append(p.formula).append("\n\n");
        return b.toString();
    }
}


