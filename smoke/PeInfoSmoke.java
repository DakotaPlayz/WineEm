import io.github.dakotaplayz.wineem.PeInfo;
import java.io.File;
import java.nio.file.Files;
public final class PeInfoSmoke {
    public static void main(String[] args) throws Exception {
        if(!PeInfo.read(new File(args[0])).architecture.equals("x86 (32-bit)")) throw new AssertionError("x86");
        if(!PeInfo.read(new File(args[1])).architecture.equals("x86-64 (64-bit)")) throw new AssertionError("x64");
        File bad=File.createTempFile("invalid",".exe");
        try {
            Files.write(bad.toPath(),new byte[]{77,90});
            try { PeInfo.read(bad); throw new AssertionError("Invalid file accepted"); }
            catch(java.io.IOException expected) {}
        } finally {bad.delete();}
        System.out.println("PE parser smoke tests passed");
    }
}
