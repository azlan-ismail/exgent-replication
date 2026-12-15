package exgent2;

import org.eclipse.emf.common.util.Diagnostic;
import org.eclipse.emf.common.util.EList;
import org.eclipse.emf.common.util.URI;
import org.eclipse.emf.ecore.*;
import org.eclipse.emf.ecore.resource.Resource;
import org.eclipse.emf.ecore.resource.ResourceSet;
import org.eclipse.emf.ecore.resource.impl.ResourceSetImpl;
import org.eclipse.emf.ecore.util.Diagnostician;
import org.eclipse.emf.ecore.xmi.impl.EcoreResourceFactoryImpl;
import org.eclipse.emf.ecore.xmi.impl.XMIResourceFactoryImpl;

import java.io.File;
import java.lang.reflect.Field;
import java.util.*;

/** Exports in-memory models as XMI against an Ecore metamodel and validates them with EMF's Diagnostician. */
public final class Xmi {
    private Xmi() {}

    private static ResourceSet rs(EPackage[] holder, String ecorePath) {
        ResourceSet rs = new ResourceSetImpl();
        Map<String, Object> f = rs.getResourceFactoryRegistry().getExtensionToFactoryMap();
        f.put("ecore", new EcoreResourceFactoryImpl());
        f.put("xmi", new XMIResourceFactoryImpl());
        if (holder[0] == null) {
            Resource er = rs.getResource(URI.createFileURI(new File(ecorePath).getAbsolutePath()), true);
            holder[0] = (EPackage) er.getContents().get(0);
        }
        rs.getPackageRegistry().put(holder[0].getNsURI(), holder[0]);
        return rs;
    }

    /** @return list of problems (empty = exported and valid). */
    public static List<String> exportAndValidate(Object root, String ecorePath, String outPath) throws Exception {
        List<String> problems = new ArrayList<>();
        EPackage[] pkg = new EPackage[1];
        ResourceSet rs = rs(pkg, ecorePath);
        EObject eo = toEObject(root, pkg[0], problems);
        Resource out = rs.createResource(URI.createFileURI(new File(outPath).getAbsolutePath()));
        out.getContents().add(eo);
        out.save(Collections.emptyMap());
        // reload from disk and validate against the metamodel
        ResourceSet rs2 = rs(pkg, ecorePath);
        Resource in = rs2.getResource(URI.createFileURI(new File(outPath).getAbsolutePath()), true);
        Diagnostic d = Diagnostician.INSTANCE.validate(in.getContents().get(0));
        if (d.getSeverity() != Diagnostic.OK) for (Diagnostic c : d.getChildren()) problems.add(c.getMessage());
        return problems;
    }

    @SuppressWarnings("unchecked")
    private static EObject toEObject(Object o, EPackage pkg, List<String> problems) throws IllegalAccessException {
        EClass ec = (EClass) pkg.getEClassifier(o.getClass().getSimpleName());
        if (ec == null) { problems.add("class not in metamodel: " + o.getClass().getSimpleName()); return EcoreFactory.eINSTANCE.createEObject(); }
        EObject eo = pkg.getEFactoryInstance().create(ec);
        for (Field f : o.getClass().getFields()) {
            EStructuralFeature sf = ec.getEStructuralFeature(f.getName());
            if (sf == null) { problems.add("feature not in metamodel: " + ec.getName() + "." + f.getName()); continue; }
            Object v = f.get(o);
            if (v == null) continue;
            if (v instanceof List<?> l) {
                EList<Object> target = (EList<Object>) eo.eGet(sf);
                for (Object x : l) target.add(simple(x) ? x : toEObject(x, pkg, problems));
            } else eo.eSet(sf, simple(v) ? v : toEObject(v, pkg, problems));
        }
        return eo;
    }

    private static boolean simple(Object v) { return v instanceof String || v instanceof Number || v instanceof Boolean; }
}


