package io.github.dakotaplayz.wineem;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;

public final class PeInfo {
    public final String architecture, format;
    public final long bytes;
    private PeInfo(String architecture,String format,long bytes) {
        this.architecture=architecture; this.format=format; this.bytes=bytes;
    }
    private static int u16(RandomAccessFile f) throws IOException {
        return f.readUnsignedByte() | (f.readUnsignedByte()<<8);
    }
    private static long u32(RandomAccessFile f) throws IOException {
        return (long)u16(f) | ((long)u16(f)<<16);
    }
    public static PeInfo read(File file) throws IOException {
        try(RandomAccessFile f=new RandomAccessFile(file,"r")) {
            long size=f.length();
            if(size<64 || u16(f)!=0x5a4d) throw new IOException("Missing DOS MZ header");
            f.seek(60);
            long offset=u32(f);
            if(offset<64 || offset>size-26) throw new IOException("Invalid PE header offset");
            f.seek(offset);
            if(u32(f)!=0x4550) throw new IOException("Missing PE signature");
            int machine=u16(f);
            int sections=u16(f);
            f.seek(offset+20);
            int optionalSize=u16(f), flags=u16(f);
            if((flags&2)==0 || (flags&0x2000)!=0 || sections==0) throw new IOException("Not a Windows executable image");
            if(optionalSize<2 || offset+24+optionalSize+40L*sections>size) throw new IOException("Truncated PE headers");
            int magic=u16(f);
            String arch,format;
            if(machine==0x14c && magic==0x10b) {arch="x86 (32-bit)";format="PE32";}
            else if(machine==0x8664 && magic==0x20b) {arch="x86-64 (64-bit)";format="PE32+";}
            else if(machine==0xaa64 && magic==0x20b) {arch="ARM64";format="PE32+";}
            else throw new IOException("Unsupported PE machine or format");
            if(optionalSize<(magic==0x10b?96:112)) throw new IOException("Incomplete optional header");
            return new PeInfo(arch,format,size);
        }
    }
}
