package exgent2;

import java.util.*;

/**
 * In-memory models. Class and field names mirror the Ecore metamodels in
 * ../metamodels (tcoel2.ecore, prismctmc.ecore); Xmi exports them reflectively
 * and validates the result against those metamodels.
 */
public final class Model {
    private Model() {}

    // ======================================================== TCOEL v2 (source)

    public static class TcoelModel {
        public String name;
        public String sourceFile;
        public List<String> traits = new ArrayList<>();
        public List<EnumType> enums = new ArrayList<>();
        public List<ComponentType> componentTypes = new ArrayList<>();
        public List<EnsembleType> ensembles = new ArrayList<>();
        public ComponentType environment;
        public List<Param> params = new ArrayList<>();
        public List<NamedExpr> labels = new ArrayList<>();
        public List<NamedExpr> rewards = new ArrayList<>();
        public List<Requirement> requirements = new ArrayList<>();
        public String terminal = "false";
        public double period = 1.0;
    }

    public static class EnumType { public String name; public List<String> literals = new ArrayList<>(); }

    public static class Param { public String name; public double value; public String origin; }

    public static class ComponentType {
        public String name;
        public String count = "1";
        public boolean initiatorOnly;
        public List<StateDecl> states = new ArrayList<>();
        public List<KnowledgeVar> knowledge = new ArrayList<>();
        public List<Predicate> predicates = new ArrayList<>();
        public String constraint = "true";
        public List<UtilityTerm> utility = new ArrayList<>();
        public String syncVar;
        public List<SyncRule> syncRules = new ArrayList<>();
        public String syncDefault;
        public List<Action> actions = new ArrayList<>();
    }

    public static class StateDecl { public String name; public String kind = "atomic"; public List<String> children = new ArrayList<>(); }

    public static class KnowledgeVar {
        public String name;
        public String type;          // enum | int | bool | opaque
        public String enumType;
        public String min, max, init;
        public String origin;        // scala | abstraction
    }

    public static class Predicate { public String name; public String expr; public String origin; }

    public static class UtilityTerm { public String state; public double weight; }

    public static class SyncRule { public String state; public String value; }

    public static class Action {
        public String name;
        public String guard = "true";
        public List<Update> updates = new ArrayList<>();
        public String trait = "";
        public String rate = "1";
        public String origin = "abstraction";
        public String phaseVar;      // Erlang-k refinement: shared progress variable
        public String phases;        // number of phases (expression), null = exponential
    }

    public static class Update { public String var; public String expr; }

    public static class EnsembleType {
        public String name;
        public boolean root;
        public String initiator;
        public String roleName;
        public String memberType;
        public String eligibility;
        public int minCard, maxCard;
        public String utilityFn;
        public String effectVar, effectValue;
        public String deliveryTrait = "", deliveryProb = "1";
        public String priorityTrait = "", priority = "0";
        public String status;        // modelled | discharged | no-behaviour
    }

    public static class NamedExpr { public String name; public String expr; }

    public static class Requirement { public String id; public String text; public String csl; }

    // ======================================================== PRISM-CTMC (target)

    public static class PrismModel {
        public String name;
        public String encoding;
        public String mode;
        public List<Constant> constants = new ArrayList<>();
        public List<Formula> formulas = new ArrayList<>();
        public List<PModule> modules = new ArrayList<>();
        public List<Label> labels = new ArrayList<>();
        public List<Reward> rewards = new ArrayList<>();
        public List<Property> properties = new ArrayList<>();
        public List<TraceLink> traces = new ArrayList<>();
    }

    public static class Constant { public String name; public String type; public String value; }

    public static class Formula { public String name; public String expr; }

    public static class PModule {
        public String name;
        public List<Variable> variables = new ArrayList<>();
        public List<Command> commands = new ArrayList<>();
    }

    public static class Variable { public String name; public String type; public int low, high; public String init; }

    public static class Command {
        public String action = "";
        public String guard;
        public String rate;
        public List<Assignment> assignments = new ArrayList<>();
        public List<Branch> branches = new ArrayList<>();   // DTMC probabilistic branches
    }

    public static class Branch { public String prob; public List<Assignment> assignments = new ArrayList<>(); }

    public static class Assignment { public String var; public String expr; }

    public static class Label { public String name; public String expr; }

    public static class Reward { public String name; public String expr; }

    public static class Property { public String id; public String formula; public String requirement; }

    public static class TraceLink { public String source; public String target; public String rule; }
}


