package exgent2;

import java.math.BigDecimal;
import java.util.*;
import java.util.function.Function;

/**
 * Expression IR shared by the extractor (Scala constraint/membership expressions),
 * the abstraction spec (guards, updates, rates) and the PRISM serialiser.
 * Supports partial evaluation, which the counting encoding relies on.
 */
public abstract class Expr {

    public static final class Num extends Expr {
        public final double v;
        public Num(double v) { this.v = v; }
    }

    public static final class Bool extends Expr {
        public final boolean v;
        public Bool(boolean v) { this.v = v; }
    }

    public static final class Id extends Expr {
        public final String name;
        public Id(String name) { this.name = name; }
    }

    public static final class Un extends Expr {
        public final String op;
        public final Expr e;
        public Un(String op, Expr e) { this.op = op; this.e = e; }
    }

    public static final class Bin extends Expr {
        public final String op;
        public final Expr l, r;
        public Bin(String op, Expr l, Expr r) { this.op = op; this.l = l; this.r = r; }
    }

    public static final class Ite extends Expr {
        public final Expr c, a, b;
        public Ite(Expr c, Expr a, Expr b) { this.c = c; this.a = a; this.b = b; }
    }

    public static final class Call extends Expr {
        public final String fn;
        public final List<Expr> args;
        public Call(String fn, List<Expr> args) { this.fn = fn; this.args = args; }
    }

    public static final Expr TRUE = new Bool(true), FALSE = new Bool(false);

    public static Expr num(double v) { return new Num(v); }
    public static Expr id(String n) { return new Id(n); }
    public static Expr and(Expr a, Expr b) { return new Bin("&&", a, b); }
    public static Expr or(Expr a, Expr b) { return new Bin("||", a, b); }
    public static Expr not(Expr a) { return new Un("!", a); }
    public static Expr bin(String op, Expr a, Expr b) { return new Bin(op, a, b); }

    public static Expr andAll(List<Expr> es) {
        Expr r = TRUE;
        for (Expr e : es) r = (r == TRUE) ? e : and(r, e);
        return r;
    }

    public static Expr orAll(List<Expr> es) {
        Expr r = FALSE;
        for (Expr e : es) r = (r == FALSE) ? e : or(r, e);
        return r;
    }

    // ------------------------------------------------------------------ parsing

    public static Expr parse(String text) { return new Parser(text).all(); }

    private static final class Parser {
        private final List<String> t = new ArrayList<>();
        private int p;
        private final String src;

        Parser(String s) {
            src = s;
            String[] ops = {"<->", "->", "||", "&&", "==", "!=", "<=", ">=", "<", ">", "+", "-", "*", "/", "!", "(", ")", ",", "?", ":"};
            int i = 0;
            outer:
            while (i < s.length()) {
                char c = s.charAt(i);
                if (Character.isWhitespace(c)) { i++; continue; }
                if (Character.isDigit(c) || (c == '.' && i + 1 < s.length() && Character.isDigit(s.charAt(i + 1)))) {
                    int st = i;
                    while (i < s.length() && (Character.isDigit(s.charAt(i)) || s.charAt(i) == '.')) i++;
                    t.add(s.substring(st, i));
                    continue;
                }
                if (Character.isLetter(c) || c == '_' || c == '@') {
                    int st = i;
                    while (i < s.length() && (Character.isLetterOrDigit(s.charAt(i)) || "_@.".indexOf(s.charAt(i)) >= 0)) i++;
                    t.add(s.substring(st, i));
                    continue;
                }
                for (String op : ops) if (s.startsWith(op, i)) { t.add(op); i += op.length(); continue outer; }
                throw new IllegalArgumentException("bad char '" + c + "' in: " + s);
            }
        }

        String peek() { return p < t.size() ? t.get(p) : ""; }
        boolean eat(String x) { if (peek().equals(x)) { p++; return true; } return false; }
        void expect(String x) { if (!eat(x)) throw new IllegalArgumentException("expected " + x + " at token " + p + " in: " + src); }

        Expr all() { Expr e = ite(); if (p != t.size()) throw new IllegalArgumentException("trailing '" + peek() + "' in: " + src); return e; }
        Expr ite() { Expr c = equiv(); if (eat("?")) { Expr a = ite(); expect(":"); Expr b = ite(); return new Ite(c, a, b); } return c; }
        Expr equiv() { Expr l = impl(); while (eat("<->")) l = new Bin("<->", l, impl()); return l; }
        Expr impl() { Expr l = or(); if (eat("->")) return new Bin("->", l, impl()); return l; }
        Expr or() { Expr l = and(); while (eat("||")) l = new Bin("||", l, and()); return l; }
        Expr and() { Expr l = eq(); while (eat("&&")) l = new Bin("&&", l, eq()); return l; }
        Expr eq() {
            Expr l = rel();
            while (true) {
                if (eat("==")) l = new Bin("==", l, rel());
                else if (eat("!=")) l = new Bin("!=", l, rel());
                else return l;
            }
        }
        Expr rel() {
            Expr l = add();
            while (true) {
                String o = peek();
                if (o.equals("<") || o.equals("<=") || o.equals(">") || o.equals(">=")) { p++; l = new Bin(o, l, add()); }
                else return l;
            }
        }
        Expr add() {
            Expr l = mul();
            while (true) {
                if (eat("+")) l = new Bin("+", l, mul());
                else if (eat("-")) l = new Bin("-", l, mul());
                else return l;
            }
        }
        Expr mul() {
            Expr l = un();
            while (true) {
                if (eat("*")) l = new Bin("*", l, un());
                else if (eat("/")) l = new Bin("/", l, un());
                else return l;
            }
        }
        Expr un() {
            if (eat("!")) return new Un("!", un());
            if (eat("-")) return new Un("-", un());
            return prim();
        }
        Expr prim() {
            String x = peek();
            if (eat("(")) { Expr e = ite(); expect(")"); return e; }
            if (x.isEmpty()) throw new IllegalArgumentException("unexpected end in: " + src);
            p++;
            if (Character.isDigit(x.charAt(0)) || x.charAt(0) == '.') return new Num(Double.parseDouble(x));
            if (x.equals("true")) return TRUE;
            if (x.equals("false")) return FALSE;
            if (eat("(")) {
                List<Expr> args = new ArrayList<>();
                if (!eat(")")) {
                    do args.add(ite()); while (eat(","));
                    expect(")");
                }
                return new Call(x, args);
            }
            return new Id(x);
        }
    }

    // ------------------------------------------------------------------ printing

    public static String fmt(double v) {
        if (v == Math.rint(v) && Math.abs(v) < 1e15) return String.valueOf((long) v);
        return new BigDecimal(v).round(new java.math.MathContext(12)).stripTrailingZeros().toPlainString();
    }

    /** PRISM concrete syntax. */
    public String prism() {
        if (this instanceof Num n) return fmt(n.v);
        if (this instanceof Bool b) return b.v ? "true" : "false";
        if (this instanceof Id i) return i.name;
        if (this instanceof Un u) return u.op.equals("!") ? "!(" + u.e.prism() + ")" : "-(" + u.e.prism() + ")";
        if (this instanceof Ite q) return "(" + q.c.prism() + " ? " + q.a.prism() + " : " + q.b.prism() + ")";
        if (this instanceof Call c) {
            StringJoiner j = new StringJoiner(", ", c.fn + "(", ")");
            for (Expr a : c.args) j.add(a.prism());
            return j.toString();
        }
        Bin b = (Bin) this;
        String op = switch (b.op) {
            case "&&" -> "&";
            case "||" -> "|";
            case "==" -> "=";
            case "->" -> "=>";
            case "<->" -> "<=>";
            default -> b.op;
        };
        return "(" + b.l.prism() + " " + op + " " + b.r.prism() + ")";
    }

    /** Source-like syntax (used in reports and XMI). */
    public String src() {
        if (this instanceof Num n) return fmt(n.v);
        if (this instanceof Bool b) return b.v ? "true" : "false";
        if (this instanceof Id i) return i.name;
        if (this instanceof Un u) return u.op + u.e.src();
        if (this instanceof Ite q) return "(" + q.c.src() + " ? " + q.a.src() + " : " + q.b.src() + ")";
        if (this instanceof Call c) {
            StringJoiner j = new StringJoiner(", ", c.fn + "(", ")");
            for (Expr a : c.args) j.add(a.src());
            return j.toString();
        }
        Bin b = (Bin) this;
        return "(" + b.l.src() + " " + b.op + " " + b.r.src() + ")";
    }

    @Override public String toString() { return src(); }

    // ------------------------------------------------------------------ traversal

    public Expr mapChildren(Function<Expr, Expr> f) {
        if (this instanceof Un u) return new Un(u.op, f.apply(u.e));
        if (this instanceof Bin b) return new Bin(b.op, f.apply(b.l), f.apply(b.r));
        if (this instanceof Ite q) return new Ite(f.apply(q.c), f.apply(q.a), f.apply(q.b));
        if (this instanceof Call c) {
            List<Expr> a = new ArrayList<>();
            for (Expr x : c.args) a.add(f.apply(x));
            return new Call(c.fn, a);
        }
        return this;
    }

    public void collectIds(Set<String> out) {
        if (this instanceof Id i) out.add(i.name);
        else if (this instanceof Un u) u.e.collectIds(out);
        else if (this instanceof Bin b) { b.l.collectIds(out); b.r.collectIds(out); }
        else if (this instanceof Ite q) { q.c.collectIds(out); q.a.collectIds(out); q.b.collectIds(out); }
        else if (this instanceof Call c) for (Expr a : c.args) a.collectIds(out);
    }

    /** Rename identifiers (no partial evaluation). */
    public Expr rename(Function<String, String> f) {
        if (this instanceof Id i) return new Id(f.apply(i.name));
        return mapChildren(x -> x.rename(f));
    }

    // ------------------------------------------------------------------ partial evaluation

    /** Context for partial evaluation: id -> replacement (null keeps it), call -> replacement (null keeps it). */
    public interface Ctx {
        Expr id(String name);
        default Expr call(Call c, Ctx self) { return null; }
    }

    public static boolean isConst(Expr e) { return e instanceof Num || e instanceof Bool; }
    public static double d(Expr e) { return e instanceof Num n ? n.v : (((Bool) e).v ? 1 : 0); }
    public static boolean b(Expr e) { return e instanceof Bool bo ? bo.v : ((Num) e).v != 0; }

    public Expr pe(Ctx ctx) { return pe(ctx, 0); }

    private Expr pe(Ctx ctx, int depth) {
        if (depth > 200) throw new IllegalStateException("recursive definition while evaluating " + this);
        if (this instanceof Num || this instanceof Bool) return this;
        if (this instanceof Id i) {
            Expr r = ctx.id(i.name);
            return r == null ? this : r.pe(ctx, depth + 1);
        }
        if (this instanceof Call c) {
            Expr r = ctx.call(c, ctx);
            if (r != null) return r.pe(ctx, depth + 1);
            List<Expr> a = new ArrayList<>();
            boolean allConst = true;
            for (Expr x : c.args) { Expr y = x.pe(ctx, depth + 1); a.add(y); allConst &= isConst(y); }
            if (allConst) {
                switch (c.fn) {
                    case "max": return new Num(Math.max(d(a.get(0)), d(a.get(1))));
                    case "min": return new Num(Math.min(d(a.get(0)), d(a.get(1))));
                    case "ceil": return new Num(Math.ceil(d(a.get(0)) - 1e-9));
                    case "floor": return new Num(Math.floor(d(a.get(0)) + 1e-9));
                    case "round": return new Num(Math.round(d(a.get(0))));
                    case "abs": return new Num(Math.abs(d(a.get(0))));
                    default:
                }
            }
            return new Call(c.fn, a);
        }
        if (this instanceof Un u) {
            Expr e = u.e.pe(ctx, depth + 1);
            if (isConst(e)) return u.op.equals("!") ? new Bool(!b(e)) : new Num(-d(e));
            if (u.op.equals("!") && e instanceof Un v && v.op.equals("!")) return v.e;
            return new Un(u.op, e);
        }
        if (this instanceof Ite q) {
            Expr c = q.c.pe(ctx, depth + 1);
            if (isConst(c)) return (b(c) ? q.a : q.b).pe(ctx, depth + 1);
            return new Ite(c, q.a.pe(ctx, depth + 1), q.b.pe(ctx, depth + 1));
        }
        Bin bn = (Bin) this;
        Expr l = bn.l.pe(ctx, depth + 1);
        // short-circuit on the left operand before evaluating the right one
        switch (bn.op) {
            case "&&": if (isConst(l) && !b(l)) return FALSE; break;
            case "||": if (isConst(l) && b(l)) return TRUE; break;
            case "->": if (isConst(l) && !b(l)) return TRUE; break;
            default:
        }
        Expr r = bn.r.pe(ctx, depth + 1);
        if (isConst(l) && isConst(r)) {
            double x = d(l), y = d(r);
            return switch (bn.op) {
                case "&&" -> new Bool(b(l) && b(r));
                case "||" -> new Bool(b(l) || b(r));
                case "->" -> new Bool(!b(l) || b(r));
                case "<->" -> new Bool(b(l) == b(r));
                case "==" -> new Bool(Math.abs(x - y) < 1e-9);
                case "!=" -> new Bool(Math.abs(x - y) >= 1e-9);
                case "<" -> new Bool(x < y - 1e-12);
                case "<=" -> new Bool(x <= y + 1e-12);
                case ">" -> new Bool(x > y + 1e-12);
                case ">=" -> new Bool(x >= y - 1e-12);
                case "+" -> new Num(x + y);
                case "-" -> new Num(x - y);
                case "*" -> new Num(x * y);
                case "/" -> new Num(x / y);
                default -> throw new IllegalStateException(bn.op);
            };
        }
        switch (bn.op) {
            case "&&":
                if (isConst(l)) return r;                       // l is true here
                if (isConst(r)) return b(r) ? l : FALSE;
                break;
            case "||":
                if (isConst(l)) return r;                       // l is false here
                if (isConst(r)) return b(r) ? TRUE : l;
                break;
            case "->":
                if (isConst(l)) return r;                       // l is true here
                if (isConst(r)) return b(r) ? TRUE : new Un("!", l);
                break;
            case "*":
                if ((isConst(l) && d(l) == 0) || (isConst(r) && d(r) == 0)) return new Num(0);
                if (isConst(l) && d(l) == 1) return r;
                if (isConst(r) && d(r) == 1) return l;
                break;
            case "+":
                if (isConst(l) && d(l) == 0) return r;
                if (isConst(r) && d(r) == 0) return l;
                break;
            default:
        }
        return new Bin(bn.op, l, r);
    }

    /** Evaluate fully; throws if a free identifier remains. */
    public double eval(Ctx ctx) {
        Expr r = pe(ctx);
        if (!isConst(r)) throw new IllegalStateException("not constant: " + src() + " -> " + r.src());
        return d(r);
    }
}


