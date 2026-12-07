package dev.peanuts.mods;
import java.io.*;
import java.nio.file.Files;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.zip.*;
public final class VaultTranslationCheck {
    static final String TITLE = VaultTranslation.TITLE;
    static final String BASE = "WillowGame/CookedSwitch/Coalesced_INT.bin";
    static final String DLC = "WillowGame/DLC/Switch/Anemone/Compat/Localization/INT/";
    static void check(boolean ok) { if (!ok) throw new AssertionError(); }
    static void put(File root, String name) throws Exception { File f = new File(root,name); f.getParentFile().mkdirs(); Files.write(f.toPath(),new byte[]{1}); }
    static ModStore.Mod mod(File root,String name,boolean translation,boolean code) throws Exception {
        File d = new File(root,name); put(d,translation?"romfs/"+BASE:"romfs/other.bin");
        if(code) put(d,"exefs/main");
        ModStore.Mod m = new ModStore.Mod(d); m.name=name; m.version="1"; m.enabled=true;
        m.kind=code?ModStore.KIND_CODE:ModStore.KIND_FILES; m.order=ModStore.list(root,TITLE).size(); ModStore.save(m); return m;
    }
    static void add(ZipOutputStream z,String n,String data) throws Exception { z.putNextEntry(new ZipEntry(n)); z.write(data.getBytes(StandardCharsets.UTF_16)); z.closeEntry(); }
    static File fixture(File temp,boolean full) throws Exception {
        File zip=File.createTempFile("fixture",".zip",temp);
        try(ZipOutputStream z=new ZipOutputStream(new FileOutputStream(zip))) {
            add(z,"atmosphere/contents/"+TITLE+"/romfs/"+BASE,"synthetic");
            if(full) {
                String p="atmosphere/contents/010096F00FF23002/romfs/"+DLC;
                add(z,p+"WillowMenu.int","NewBoostedNameFormat=<font color=\"#FF6F28\">Criar %class%</font>");
                add(z,p+"WillowGame.int","AnemoneStart=<font color=\"#FFAA11\">AVISO</font>");
                add(z,p+"Ake_Anemone_VO.int","a=b"); add(z,p+"Subtitles.int","a=b");
                for(int i=0;i<178;i++) add(z,p+"Extra_"+i+".int","a=b");
                add(z,"Auditoria/report.tsv","audit");
            }
        }
        return zip;
    }
    public static void main(String[] args) throws Exception {
        File temp=Files.createTempDirectory("vault-lang").toFile(),root=new File(temp,"mods"); root.mkdirs();
        ModStore.Mod old=mod(root,"diagnostic",true,false);
        mod(root,"other",false,false); mod(root,"code",true,true);
        check(VaultTranslation.legacy(old)&&!VaultTranslation.candidate(old));
        check(VaultTranslation.automaticPending(root));
        try { VaultTranslation.importZip(fixture(temp,false),root,TITLE); throw new AssertionError(); } catch(IOException expected) {}
        check(ModStore.list(root,TITLE).stream().allMatch(m->m.enabled));
        // No valid local archive: disable diagnostic, keep pending. A mismatched archive never auto-installs.
        File fake = new File(temp,VaultTranslation.REV4_FILE);
        Files.copy(fixture(temp,true).toPath(),fake.toPath());
        check(VaultTranslation.autoApply(root,TITLE,temp).contains("not found"));
        check(VaultTranslation.automaticPending(root));
        check(ModStore.list(root,TITLE).stream().filter(m->m.dir.getName().equals("diagnostic")).noneMatch(m->m.enabled));
        String selected=VaultTranslation.importZip(fixture(temp,true),root,TITLE);
        List<ModStore.Mod> mods=ModStore.list(root,TITLE);
        check(mods.get(0).dir.getName().equals(selected)&&mods.get(0).enabled&&VaultTranslation.candidate(mods.get(0)));
        check(!mods.get(0).hasSdcard()&&ModStore.enabledAddOnRomfsDirs(mods).containsKey(2));
        check(mods.stream().filter(m->m.dir.getName().equals("diagnostic")).noneMatch(m->m.enabled));
        VaultTranslation.select(root,TITLE,null);
        mods=ModStore.list(root,TITLE);
        check(VaultTranslation.candidates(mods).stream().noneMatch(m->m.enabled));
        check(mods.stream().filter(m->m.dir.getName().equals("other")||m.dir.getName().equals("code")).allMatch(m->m.enabled));
        check(!VaultTranslation.automaticPending(root));
        check(VaultTranslation.autoApply(root,TITLE,temp).equals("saved language selection"));
        check(VaultTranslation.candidates(ModStore.list(root,TITLE)).stream().noneMatch(m->m.enabled));
        VaultTranslation.requestAutomatic(root);
        check(VaultTranslation.autoApply(root,TITLE,temp).startsWith("activated existing"));
        check(VaultTranslation.candidates(ModStore.list(root,TITLE)).stream().anyMatch(m->m.enabled));
        System.out.println("Vault language ZIP, automatic migration and explicit English selection checks passed");
    }
}
