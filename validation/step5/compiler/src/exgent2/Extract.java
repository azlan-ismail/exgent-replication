package exgent2;

import exgent2.Model.*;

import java.util.*;
import java.util.regex.*;

/**
 * Extract step: TCOF-ADL (Scala) source + abstraction spec -> TCOEL v2 model.
 * Structural/behavioural constructs come from the Scala source; finite-domain
 * abstractions of opaque knowledge, actuation/environment effects and trait
 * bindings come from the spec. Every construct is recorded in the coverage list.
 */
public final class Extract {

    public static final class Coverage {
        public final String construct, name, status, note;
        Coverage(String c, String n, String s, String note) { construct = c; name = n; status = s; this.note = note; }
    }

    public final List<Coverage> coverage = new ArrayList<>();
    public final List<String> errors = new ArrayList<>();
    private String src;            // sanitised source
    private final Set<String> enumLiterals = new LinkedHashSet<>();

    private void cov(String c, String n, String s, String note) { coverage.add(new Coverage(c, n, s, note)); }

    // ---------------------------------------------------------------- source helpers

    static String sanitise(String s) {
        StringBuilder b = new StringBuilder(s.length());
        int i = 0;
        while (i < s.length()) {
            char c = s.charAt(i);
            if (c == '/' && i + 1 < s.length() && s.charAt(i + 1) == '/') {
                while (i < s.length() && s.charAt(i) != '\n') { b.append(' '); i++; }
            } else if (c == '/' && i + 1 < s.length() && s.charAt(i + 1) == '*') {
                while (i < s.length() && !(s.charAt(i) == '*' && i + 1 < s.length() && s.charAt(i + 1) == '/')) {
                    b.append(s.charAt(i) == '\n' ? '\n' : ' '); i++;
                }
                b.append("  "); i += 2;
            } else if (c == '"') {
                b.append('"'); i++;
                while (i < s.length() && s.charAt(i) != '"') { b.append(s.charAt(i) == '\n' ? '\n' : ' '); if (s.charAt(i) == '\\') { b.append(' '); i++; } i++; }
                b.append('"'); i++;
            } else { b.append(c); i++; }
        }
        return b.toString();
    }

    static int matching(String s, int open) {
        char o = s.charAt(open), cl = o == '{' ? '}' : ')';
        int depth = 0;
        for (int i = open; i < s.length(); i++) {
            char c = s.charAt(i);
            if (c == o) depth++;
            else if (c == cl && --depth == 0) return i;
        }
        throw new IllegalArgumentException("unbalanced " + o + " at " + open);
    }

    /** Body of the first `keyword {` block inside text (without braces), or null. */
    static String block(String text, String keyword) {
        Matcher m = Pattern.compile("\\b" + keyword + "\\s*\\{").matcher(text);
        if (!m.find()) return null;
        int open = m.end() - 1;
        return text.substring(open + 1, matching(text, open));
    }

    static String norm(String e) { return e.replaceAll("\\s+", " ").trim(); }

    // ---------------------------------------------------------------- extraction

    public TcoelModel run(String scala, Map<String, Object> spec, Map<String, Double> overrides) {
        src = sanitise(scala);
        TcoelModel m = new TcoelModel();
        m.name = Json.str(spec.get("scenario"));
        m.sourceFile = Json.str(spec.get("source"));
        m.period = spec.containsKey("period") ? (Double) spec.get("period") : 1.0;

        // model-level traits
        Matcher mm = Pattern.compile("class\\s+(\\w+)\\s*(?:\\([^)]*\\))?\\s*extends\\s+Model((?:\\s+with\\s+[\\w\\[\\]]+)*)").matcher(src);
        if (mm.find()) {
            for (String t : mm.group(2).split("\\bwith\\b")) {
                t = t.replaceAll("\\[.*", "").trim();
                if (!t.isEmpty()) { m.traits.add(t); cov("Trait", t, "extracted", "mixed into model " + mm.group(1)); }
            }
        } else errors.add("no `extends Model` class found");

        // enumerations
        Matcher em = Pattern.compile("object\\s+(\\w+)\\s+extends\\s+Enumeration\\s*\\{").matcher(src);
        while (em.find()) {
            int open = em.end() - 1;
            String body = src.substring(open + 1, matching(src, open));
            Matcher vm = Pattern.compile("val\\s+([\\w\\s,]+?)\\s*=\\s*Value").matcher(body);
            EnumType et = new EnumType();
            et.name = em.group(1);
            if (vm.find()) for (String l : vm.group(1).split(",")) { et.literals.add(l.trim()); enumLiterals.add(l.trim()); }
            m.enums.add(et);
            cov("Enumeration", et.name, "extracted", et.literals.toString());
        }

        // components
        Map<String, String> compBodies = new LinkedHashMap<>();
        Matcher cm = Pattern.compile("class\\s+(\\w+)\\s*(?:\\(([^)]*)\\))?\\s*extends\\s+Component\\s*\\{").matcher(src);
        while (cm.find()) {
            int open = cm.end() - 1;
            compBodies.put(cm.group(1), src.substring(open + 1, matching(src, open)));
            ComponentType ct = component(cm.group(1), cm.group(2) == null ? "" : cm.group(2), compBodies.get(cm.group(1)), m);
            m.componentTypes.add(ct);
        }

        // ensembles
        Matcher en = Pattern.compile("class\\s+(\\w+)\\s*\\(([^)]*)\\)\\s*extends\\s+(Root)?Ensemble\\b[^{]*\\{").matcher(src);
        while (en.find()) {
            int open = en.end() - 1;
            m.ensembles.add(ensemble(en.group(1), en.group(3) != null, src.substring(open + 1, matching(src, open)), compBodies));
        }

        mergeSpec(m, spec, overrides);
        return m;
    }

    private ComponentType component(String name, String ctorParams, String body, TcoelModel m) {
        ComponentType ct = new ComponentType();
        ct.name = name;
        Matcher sm = Pattern.compile("var\\s+(\\w+)\\s*:\\s*State\\s*=\\s*_").matcher(body);
        while (sm.find()) {
            StateDecl sd = new StateDecl();
            sd.name = sm.group(1);
            ct.states.add(sd);
        }
        Matcher comp = Pattern.compile("(\\w+)\\s*=\\s*State(Or|And)\\s*\\(([^)]*)\\)").matcher(body);
        while (comp.find()) {
            for (StateDecl sd : ct.states) if (sd.name.equals(comp.group(1))) {
                sd.kind = comp.group(2).equals("Or") ? "or" : "and";
                for (String c : comp.group(3).split(",")) sd.children.add(c.trim());
            }
        }
        if (ct.states.isEmpty()) {
            ct.initiatorOnly = true;
            cov("Component", name, "initiator", "no states: acts only as ensemble initiator; no CTMC module");
            return ct;
        }
        for (StateDecl sd : ct.states)
            cov("State", name + "." + sd.name, "extracted", sd.kind.equals("atomic") ? "atomic" : "State" + (sd.kind.equals("or") ? "Or" : "And") + sd.children);

        // knowledge: enum-initialised vars and opaque typed vars / constructor fields
        Matcher km = Pattern.compile("(?m)^\\s*var\\s+(\\w+)\\s*=\\s*(\\w+)\\s*$").matcher(body);
        while (km.find()) {
            if (!enumLiterals.contains(km.group(2))) continue;
            KnowledgeVar kv = new KnowledgeVar();
            kv.name = km.group(1);
            kv.type = "enum";
            kv.init = km.group(2);
            for (EnumType et : m.enums) if (et.literals.contains(kv.init)) kv.enumType = et.name;
            kv.origin = "scala";
            ct.knowledge.add(kv);
            cov("Knowledge", name + "." + kv.name, "extracted", "enum " + kv.enumType + ", init " + kv.init);
        }
        Matcher om = Pattern.compile("var\\s+(\\w+)\\s*:\\s*([\\w\\[\\]]+)\\s*=").matcher(body);
        while (om.find()) opaque(ct, om.group(1), om.group(2));
        Matcher pm = Pattern.compile("(?:val|var)\\s+(\\w+)\\s*:\\s*([\\w\\[\\]]+)").matcher(ctorParams);
        while (pm.find()) opaque(ct, pm.group(1), pm.group(2));

        String cons = block(body, "constraints");
        if (cons != null) { ct.constraint = norm(cons); cov("Constraint", name, "extracted", ct.constraint); }

        String util = block(body, "utility");
        if (util != null) {
            Matcher um = Pattern.compile("if\\s*\\(\\s*s\\s*==\\s*(\\w+)\\s*\\)\\s*([\\d.]+)").matcher(util);
            while (um.find()) { UtilityTerm t = new UtilityTerm(); t.state = um.group(1); t.weight = Double.parseDouble(um.group(2)); ct.utility.add(t); }
            cov("Utility", name, ct.utility.isEmpty() ? "unsupported" : "extracted", norm(util));
        }

        Matcher sy = Pattern.compile("(\\w+)\\s*=\\s*if\\s*\\(\\s*states\\.selectedMembers\\.exists\\(\\s*_\\s*==\\s*(\\w+)\\s*\\)\\s*\\)\\s*\\{\\s*(\\w+)\\s*\\}").matcher(body);
        if (sy.find()) {
            ct.syncVar = sy.group(1);
            SyncRule r = new SyncRule(); r.state = sy.group(2); r.value = sy.group(3); ct.syncRules.add(r);
            String rest = body.substring(sy.end());
            Matcher ei = Pattern.compile("^\\s*else\\s+if\\s*\\(\\s*states\\.selectedMembers\\.exists\\(\\s*_\\s*==\\s*(\\w+)\\s*\\)\\s*\\)\\s*\\{\\s*(\\w+)\\s*\\}").matcher(rest);
            while (ei.find()) {
                SyncRule q = new SyncRule(); q.state = ei.group(1); q.value = ei.group(2); ct.syncRules.add(q);
                rest = rest.substring(ei.end());
                ei = Pattern.compile("^\\s*else\\s+if\\s*\\(\\s*states\\.selectedMembers\\.exists\\(\\s*_\\s*==\\s*(\\w+)\\s*\\)\\s*\\)\\s*\\{\\s*(\\w+)\\s*\\}").matcher(rest);
            }
            Matcher el = Pattern.compile("^\\s*else\\s*\\{\\s*(\\w+)\\s*\\}").matcher(rest);
            if (el.find()) ct.syncDefault = el.group(1);
            cov("SyncFields", name + "." + ct.syncVar, "extracted", ct.syncRules.size() + " rules, default " + ct.syncDefault);
        } else cov("SyncFields", name, "absent", "state selection is not written back to knowledge");

        Matcher dm = Pattern.compile("def\\s+(\\w+)\\s*:\\s*Boolean").matcher(body);
        while (dm.find()) {
            Predicate p = new Predicate(); p.name = dm.group(1); p.origin = "scala"; ct.predicates.add(p);
        }
        for (String blk : List.of("sensing", "actuation"))
            if (block(body, blk) != null) cov("Block", name + "." + blk, "abstracted", "imperative " + blk + " code: effects supplied by the abstraction spec");
        return ct;
    }

    private void opaque(ComponentType ct, String n, String type) {
        if (type.equals("State")) return;
        for (KnowledgeVar k : ct.knowledge) if (k.name.equals(n)) return;
        KnowledgeVar kv = new KnowledgeVar();
        kv.name = n; kv.type = "opaque"; kv.enumType = type; kv.origin = "scala";
        ct.knowledge.add(kv);
    }

    private EnsembleType ensemble(String name, boolean root, String body, Map<String, String> compBodies) {
        EnsembleType e = new EnsembleType();
        e.name = name;
        e.root = root;
        Matcher rm = Pattern.compile("val\\s+(\\w+)\\s*=\\s*role\\(\\s*\"\\s*\\w*\\s*\"\\s*,\\s*components\\.select\\[(\\w+)\\]\\s*\\)").matcher(body);
        if (rm.find()) { e.roleName = rm.group(1); e.memberType = rm.group(2); }
        String mem = block(body, "membership");
        if (mem == null) {
            e.status = "no-behaviour";
            cov("Ensemble", name, "no-behaviour", "no membership condition: never formed in this scenario");
            return e;
        }
        mem = norm(mem);
        if (root || e.roleName == null) {
            e.status = "discharged";
            cov("Ensemble", name, "discharged", "root ensemble constraint `" + mem + "` holds by construction (one team instance; one knowledge value per member)");
            return e;
        }
        Matcher all = Pattern.compile(Pattern.quote(e.roleName) + "\\.all\\(\\s*(\\w+)\\s*=>").matcher(mem);
        if (all.find()) {
            int open = mem.indexOf('(', all.start());
            String lam = mem.substring(all.end(), matching(mem, open)).trim();
            e.eligibility = lam.replaceAll("\\b" + all.group(1) + "\\.", "");
        } else e.eligibility = "true";
        Matcher lo = Pattern.compile(Pattern.quote(e.roleName) + "\\.cardinality\\s*>=\\s*(\\d+)").matcher(mem);
        Matcher hi = Pattern.compile(Pattern.quote(e.roleName) + "\\.cardinality\\s*<=\\s*(\\d+)").matcher(mem);
        e.minCard = lo.find() ? Integer.parseInt(lo.group(1)) : 1;
        e.maxCard = hi.find() ? Integer.parseInt(hi.group(1)) : Integer.MAX_VALUE / 4;
        String util = block(body, "utility");
        if (util != null) {
            Matcher u = Pattern.compile(Pattern.quote(e.roleName) + "\\.sum\\(\\s*(\\w+)\\s*\\)").matcher(util);
            if (u.find()) e.utilityFn = u.group(1);
        }
        // initiator effect: for (x <- <owner>.<role>.selectedMembers) { x.<var> = <value>
        Matcher fx = Pattern.compile("for\\s*\\(\\s*(\\w+)\\s*<-\\s*([\\w.]+)\\.(\\w+)\\.selectedMembers\\s*\\)\\s*\\{?\\s*\\1\\.(\\w+)\\s*=\\s*(\\w+)").matcher(src);
        while (fx.find()) {
            if (!fx.group(3).equals(e.roleName) || !ownerIs(fx.group(2), name)) continue;
            e.effectVar = fx.group(4);
            e.effectValue = fx.group(5);
            for (Map.Entry<String, String> cb : compBodies.entrySet())
                if (cb.getValue().contains(fx.group(0).substring(0, Math.min(fx.group(0).length(), 20)))) e.initiator = cb.getKey();
        }
        e.status = e.effectVar == null ? "no-behaviour" : "modelled";
        cov("Ensemble", name, e.status, "role " + e.roleName + ":" + e.memberType + " [" + e.minCard + ".." + e.maxCard + "], eligibility `" + e.eligibility
                + "`, utility " + e.utilityFn + ", effect " + e.effectVar + " := " + e.effectValue + ", initiator " + e.initiator);
        return e;
    }

    /** Does the owner expression of a selectedMembers loop denote an instance of ensemble `ens`? */
    private boolean ownerIs(String owner, String ens) {
        String head = owner.split("\\.")[0];
        // direct: val head = root(new Ens(...)) or val head = ensembles(... new Ens(...))
        Matcher d = Pattern.compile("val\\s+" + Pattern.quote(head) + "\\s*=\\s*(?:root|ensembles)\\(.*?new\\s+(\\w+)\\(").matcher(src);
        if (d.find()) return d.group(1).equals(ens);
        // indirect: for (head <- X.coll.selectedMembers) and val coll = ensembles(... new Ens(...))
        Matcher f = Pattern.compile("for\\s*\\(\\s*" + Pattern.quote(head) + "\\s*<-\\s*[\\w.]*?(\\w+)\\.selectedMembers").matcher(src);
        if (f.find()) {
            Matcher v = Pattern.compile("val\\s+" + Pattern.quote(f.group(1)) + "\\s*=\\s*ensembles\\(.*?new\\s+(\\w+)\\(").matcher(src);
            return v.find() && v.group(1).equals(ens);
        }
        return false;
    }

    // ---------------------------------------------------------------- spec merge

    private void mergeSpec(TcoelModel m, Map<String, Object> spec, Map<String, Double> overrides) {
        Map<String, Object> params = Json.obj(spec.get("params"));
        for (Map.Entry<String, Object> e : params.entrySet()) addParam(m, e.getKey(), (Double) e.getValue(), "environment", overrides);
        for (Map.Entry<String, Object> e : Json.obj(spec.get("abstraction")).entrySet()) addParam(m, e.getKey(), (Double) e.getValue(), "abstraction", overrides);
        for (String k : overrides.keySet()) if (m.params.stream().noneMatch(p -> p.name.equals(k))) errors.add("override of unknown parameter " + k);

        Map<String, Object> comps = Json.obj(spec.get("components"));
        for (ComponentType ct : m.componentTypes) {
            if (ct.initiatorOnly) continue;
            Map<String, Object> cs = Json.obj(comps.get(ct.name));
            if (cs.isEmpty()) { errors.add("spec has no abstraction for component " + ct.name); continue; }
            ct.count = Json.str(cs.get("count"));
            mergeComponent(m, ct, cs);
        }
        for (String k : comps.keySet())
            if (m.componentTypes.stream().noneMatch(c -> c.name.equals(k))) errors.add("spec component " + k + " not found in Scala source");

        Map<String, Object> env = Json.obj(spec.get("environment"));
        ComponentType ev = new ComponentType();
        ev.name = "Environment";
        mergeComponent(m, ev, env);
        m.environment = ev;

        Map<String, Object> ens = Json.obj(spec.get("ensembles"));
        for (EnsembleType e : m.ensembles) {
            Map<String, Object> es = Json.obj(ens.get(e.name));
            if (es.isEmpty()) continue;
            Map<String, Object> dp = Json.obj(es.get("deliveryProb")), pr = Json.obj(es.get("priority"));
            e.deliveryTrait = Json.str(dp.getOrDefault("trait", ""));
            e.deliveryProb = Json.str(dp.getOrDefault("expr", "1"));
            e.priorityTrait = Json.str(pr.getOrDefault("trait", ""));
            e.priority = Json.str(pr.getOrDefault("expr", "0"));
            if (e.utilityFn != null) cov("EnsembleUtility", e.name + "." + e.utilityFn, "abstracted", "priority `" + e.priority + "` via " + (e.priorityTrait.isEmpty() ? "core" : e.priorityTrait));
        }
        m.terminal = Json.str(spec.getOrDefault("terminal", "false"));
        for (Map.Entry<String, Object> e : Json.obj(spec.get("labels")).entrySet()) { NamedExpr n = new NamedExpr(); n.name = e.getKey(); n.expr = Json.str(e.getValue()); m.labels.add(n); }
        for (Map.Entry<String, Object> e : Json.obj(spec.get("rewards")).entrySet()) { NamedExpr n = new NamedExpr(); n.name = e.getKey(); n.expr = Json.str(e.getValue()); m.rewards.add(n); }
        for (Object o : Json.arr(spec.get("properties"))) {
            Map<String, Object> p = Json.obj(o);
            Requirement r = new Requirement(); r.id = Json.str(p.get("id")); r.text = Json.str(p.get("req")); r.csl = Json.str(p.get("csl"));
            m.requirements.add(r);
        }
    }

    private void addParam(TcoelModel m, String k, double v, String origin, Map<String, Double> ov) {
        Param p = new Param(); p.name = k; p.value = ov.getOrDefault(k, v); p.origin = origin; m.params.add(p);
    }

    private void mergeComponent(TcoelModel m, ComponentType ct, Map<String, Object> cs) {
        for (Map.Entry<String, Object> e : Json.obj(cs.containsKey("knowledge") ? cs.get("knowledge") : cs.get("vars")).entrySet()) {
            Map<String, Object> d = Json.obj(e.getValue());
            KnowledgeVar kv = ct.knowledge.stream().filter(k -> k.name.equals(e.getKey())).findFirst().orElse(null);
            if (kv == null) { kv = new KnowledgeVar(); kv.name = e.getKey(); kv.origin = "abstraction"; ct.knowledge.add(kv); }
            if (d.containsKey("enum")) { kv.type = "enum"; kv.enumType = Json.str(d.get("enum")); }
            else if (d.containsKey("values")) {
                kv.type = "enum";
                EnumType et = new EnumType();
                et.name = ct.name + "_" + kv.name;
                for (Object v : Json.arr(d.get("values"))) { et.literals.add(Json.str(v)); enumLiterals.add(Json.str(v)); }
                m.enums.add(et);
                kv.enumType = et.name;
            } else if (d.containsKey("bool")) kv.type = "bool";
            else { kv.type = "int"; kv.min = Json.str(d.get("min")); kv.max = Json.str(d.get("max")); }
            if (d.containsKey("init")) kv.init = Json.str(d.get("init"));
            if (kv.origin.equals("abstraction")) cov("Knowledge", ct.name + "." + kv.name, "abstracted", "finite abstraction (" + kv.type + ")");
        }
        Map<String, Object> preds = Json.obj(cs.get("predicates"));
        for (Predicate p : ct.predicates) {
            if (preds.containsKey(p.name)) { p.expr = Json.str(preds.get(p.name)); cov("Predicate", ct.name + "." + p.name, "abstracted", "`" + p.expr + "`"); }
        }
        for (Map.Entry<String, Object> e : preds.entrySet()) {
            if (ct.predicates.stream().anyMatch(p -> p.name.equals(e.getKey()))) continue;
            Predicate p = new Predicate(); p.name = e.getKey(); p.expr = Json.str(e.getValue()); p.origin = "abstraction"; ct.predicates.add(p);
        }
        for (Object o : Json.arr(cs.get("actions"))) {
            Map<String, Object> a = Json.obj(o);
            Action ac = new Action();
            ac.name = Json.str(a.get("name"));
            ac.guard = Json.str(a.getOrDefault("guard", "true"));
            ac.trait = Json.str(a.getOrDefault("trait", ""));
            ac.rate = Json.str(a.getOrDefault("rate", "1"));
            Map<String, Object> ph = Json.obj(a.get("phases"));
            if (!ph.isEmpty()) { ac.phaseVar = Json.str(ph.get("var")); ac.phases = Json.str(ph.get("k")); }
            for (Map.Entry<String, Object> u : Json.obj(a.get("update")).entrySet()) { Update up = new Update(); up.var = u.getKey(); up.expr = Json.str(u.getValue()); ac.updates.add(up); }
            ct.actions.add(ac);
            cov("Action", ct.name + "." + ac.name, "abstracted", "timing via " + (ac.trait.isEmpty() ? "core" : ac.trait));
        }
        // opaque Scala knowledge must be abstracted or unused
        for (KnowledgeVar kv : ct.knowledge)
            if ("opaque".equals(kv.type)) cov("Knowledge", ct.name + "." + kv.name, "abstracted-away", "opaque " + kv.enumType + "; represented only through abstraction predicates/variables");
        for (Predicate p : ct.predicates)
            if (p.expr == null) cov("Predicate", ct.name + "." + p.name, "abstracted-away",
                    "no abstraction given; allowed only if not referenced by constraints/membership (checked by the rules)");
        ct.predicates.removeIf(p -> p.expr == null);
    }
}


