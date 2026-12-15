package exgent2;

import java.nio.file.*;
import java.util.*;

/**
 * ExGenT v2 command line:
 *   java -cp "lib/*:build" exgent2.Main --spec specs/firebrigade.json --mode aware|agnostic
 *        --encoding product|counting --out out/dir [--set KEY=VALUE ...] [--no-xmi]
 * Writes tcoel.xmi, ctmc.xmi, model.sm, model.props, trace.csv and report.json.
 */
public final class Main {

    public static void main(String[] args) throws Exception {
        String specPath = null, mode = "aware", enc = "product", out = "out", target = "ctmc";
        boolean xmi = true;
        Map<String, Double> sets = new LinkedHashMap<>();
        for (int i = 0; i < args.length; i++) {
            switch (args[i]) {
                case "--spec" -> specPath = args[++i];
                case "--mode" -> mode = args[++i];
                case "--encoding" -> enc = args[++i];
                case "--target" -> target = args[++i];
                case "--out" -> out = args[++i];
                case "--no-xmi" -> xmi = false;
                case "--set" -> { String[] kv = args[++i].split("="); sets.put(kv[0], Double.parseDouble(kv[1])); }
                default -> throw new IllegalArgumentException("unknown argument " + args[i]);
            }
        }
        if (specPath == null) throw new IllegalArgumentException("--spec required");
        if (!Set.of("aware", "agnostic").contains(mode) || !Set.of("product", "counting").contains(enc))
            throw new IllegalArgumentException("bad --mode/--encoding");
        Path outDir = Paths.get(out);
        Files.createDirectories(outDir);
        Path spec = Paths.get(specPath).toAbsolutePath();
        Path mm = Paths.get(System.getProperty("exgent.metamodels", spec.getParent().resolveSibling("metamodels").toString()));
        Map<String, Object> report = new LinkedHashMap<>();
        Map<String, Object> timing = new LinkedHashMap<>();
        report.put("spec", specPath);
        report.put("mode", mode);
        report.put("encoding", enc);
        report.put("target", target);
        report.put("overrides", sets);

        long t0 = System.nanoTime();
        Map<String, Object> sp = Json.obj(Json.parse(Files.readString(spec)));
        if (sp.containsKey("step5Factors")) {
            if (!target.equals("dtmc") || !mode.equals("aware") || !enc.equals("product"))
                throw new IllegalArgumentException("Step 5 factors require aware/product/DTMC");
            Map<String,Object> f=Json.obj(sp.get("step5Factors"));
            if (!f.keySet().equals(Set.of("T","D","P")) || f.values().stream().anyMatch(v -> !(v instanceof Boolean)))
                throw new IllegalArgumentException("Step 5 factors require exactly boolean T, D, P");
            report.put("step5Factors", f);
            report.put("sourceGeometry", sp.get("sourceGeometry"));
        }
        String scala = Files.readString(spec.getParent().resolve(Json.str(sp.get("source"))).normalize());
        Extract ex = new Extract();
        Model.TcoelModel tm = ex.run(scala, sp, sets);
        long t1 = System.nanoTime();
        timing.put("extract_ms", (t1 - t0) / 1e6);

        Transform tf = new Transform(tm, sp, mode.equals("aware"), enc.equals("counting"));
        tf.build();
        long t2 = System.nanoTime();
        timing.put("rules_ms", (t2 - t1) / 1e6);
        if (target.equals("dtmc")) {
            // DTMC progress variables count discrete moves: size them to the longest trip
            int steps = tf.maxTravelSteps();
            for (Model.ComponentType ct : tm.componentTypes)
                for (Model.Action a : ct.actions) if (a.phaseVar != null) a.phases = String.valueOf(Math.max(2, steps));
            tf = new Transform(tm, sp, mode.equals("aware"), false);
            tf.build();
        }
        Model.PrismModel pm = target.equals("dtmc") ? tf.encodeDtmc() : tf.encode();
        long t3 = System.nanoTime();
        timing.put("encode_ms", (t3 - t2) / 1e6);
        String sm = Transform.prismText(pm), props = Transform.propsText(pm);
        Files.writeString(outDir.resolve("model.sm"), sm);
        Files.writeString(outDir.resolve("model.props"), props);
        long t4 = System.nanoTime();
        timing.put("write_ms", (t4 - t3) / 1e6);
        timing.put("transformation_total_ms", (t4 - t0) / 1e6);

        StringBuilder tr = new StringBuilder("source,target,rule\n");
        for (String[] t : tf.trace) tr.append(csv(t[0])).append(',').append(csv(t[1])).append(',').append(csv(t[2])).append('\n');
        Files.writeString(outDir.resolve("trace.csv"), tr.toString());

        if (xmi) {
            List<String> p1 = Xmi.exportAndValidate(tm, mm.resolve("tcoel2.ecore").toString(), outDir.resolve("tcoel.xmi").toString());
            List<String> p2 = Xmi.exportAndValidate(pm, mm.resolve("prismctmc.ecore").toString(), outDir.resolve("ctmc.xmi").toString());
            timing.put("xmi_ms", (System.nanoTime() - t4) / 1e6);
            Map<String, Object> v = new LinkedHashMap<>();
            v.put("tcoel2", p1.isEmpty() ? "valid" : p1);
            v.put("prismctmc", p2.isEmpty() ? "valid" : p2);
            report.put("conformance", v);
        }

        List<Object> cov = new ArrayList<>();
        for (Extract.Coverage c : ex.coverage) cov.add(new LinkedHashMap<>(Map.of("construct", c.construct, "name", c.name, "status", c.status, "note", c.note)));
        report.put("coverage", cov);
        report.put("resolution", tf.resolution);
        report.put("traitFacts", tf.traitFacts);
        Map<String, Object> st = new LinkedHashMap<>();
        st.put("modules", pm.modules.size());
        st.put("variables", pm.modules.stream().mapToInt(x -> x.variables.size()).sum());
        st.put("commands", pm.modules.stream().mapToInt(x -> x.commands.size()).sum());
        st.put("formulas", pm.formulas.size());
        st.put("traceLinks", pm.traces.size());
        report.put("targetSize", st);
        report.put("countingConfigurations", tf.configStats);
        report.put("timing", timing);
        List<String> errs = new ArrayList<>(ex.errors);
        errs.addAll(tf.errors);
        report.put("warnings", tf.warnings);
        report.put("errors", errs);
        Files.writeString(outDir.resolve("report.json"), toJson(report, 0));
        System.out.println("ExGenT v2: " + tm.name + " " + mode + "/" + enc + " -> " + outDir + "  (" + st + ", " + String.format("%.1f", (t4 - t0) / 1e6) + " ms)"
                + (errs.isEmpty() ? "" : "  ERRORS: " + errs) + (tf.warnings.isEmpty() ? "" : "  WARNINGS: " + tf.warnings.size()));
        if (!errs.isEmpty()) System.exit(2);
    }

    private static String csv(String s) { return "\"" + s.replace("\"", "\"\"") + "\""; }

    static String toJson(Object o, int ind) {
        String pad = "  ".repeat(ind + 1), end = "  ".repeat(ind);
        if (o == null) return "null";
        if (o instanceof String s) return "\"" + s.replace("\\", "\\\\").replace("\"", "\\\"").replace("\n", "\\n") + "\"";
        if (o instanceof Double d) return Expr.fmt(d);
        if (o instanceof Number || o instanceof Boolean) return o.toString();
        if (o instanceof Map<?, ?> mp) {
            if (mp.isEmpty()) return "{}";
            StringJoiner j = new StringJoiner(",\n", "{\n", "\n" + end + "}");
            for (Map.Entry<?, ?> e : mp.entrySet()) j.add(pad + toJson(e.getKey().toString(), 0) + ": " + toJson(e.getValue(), ind + 1));
            return j.toString();
        }
        if (o instanceof Collection<?> c) {
            if (c.isEmpty()) return "[]";
            StringJoiner j = new StringJoiner(", ", "[", "]");
            for (Object x : c) j.add(toJson(x, ind + 1));
            return j.toString();
        }
        return toJson(o.toString(), ind);
    }
}


