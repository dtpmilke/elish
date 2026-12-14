import ghidra.app.decompiler.DecompInterface;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import ghidra.program.model.symbol.Reference;
import java.io.PrintWriter;
import java.util.LinkedHashMap;
import java.util.Map;

public class RebootModePaths extends GhidraScript {
    @Override
    protected void run() throws Exception {
        String[] args = getScriptArgs();
        Map<Address, Function> procedures = new LinkedHashMap<>();
        DecompInterface decompiler = new DecompInterface();
        decompiler.openProgram(currentProgram);
        try (PrintWriter out = new PrintWriter(args[0], "UTF-8")) {
            for (int i = 1; i < args.length; i++) {
                Address address = currentProgram.getImageBase().add(Long.parseLong(args[i], 16));
                out.println("ANCHOR Rva=" + args[i] + " address=" + address);
                for (Reference ref : getReferencesTo(address)) {
                    Function f = getFunctionContaining(ref.getFromAddress());
                    out.println("  XREF " + ref.getFromAddress() + " procedure=" + f);
                    if (f != null) {
                        procedures.put(f.getEntryPoint(), f);
                    }
                }
            }
            for (Function f : procedures.values()) {
                out.println("\nFUNCTION " + f.getEntryPoint() + " " + f.getName());
                var result = decompiler.decompileFunction(f, 25, monitor);
                if (result.decompileCompleted()) {
                    out.print(result.getDecompiledFunction().getC());
                } else {
                    out.println("DECOMPILE_ERROR " + result.getErrorMessage());
                }
            }
        } finally {
            decompiler.dispose();
        }
    }
}
