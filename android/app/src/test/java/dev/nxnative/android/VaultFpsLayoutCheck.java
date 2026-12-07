package dev.nxnative.android;

/** Standalone JVM check for the shipped preset; no Android SDK required. */
public final class VaultFpsLayoutCheck {
    public static void main(String[] args) {
        int[][] screens={{1536,708},{2400,1080},{2560,1440},{1920,1200},{1600,1066},{1280,720}};
        for(int[] s:screens) for(float scale:new float[]{.6f,1f,1.5f}) {
            float[][] a=VaultFpsLayout.positions(s[0],s[1],scale);
            if(a.length!=14||a.length!=VaultFpsLayout.KEYS.length) throw new AssertionError("action count");
            for(int i=0;i<a.length;i++) {
                float r=a[i][2]*VaultFpsLayout.grab(i);
                if(r<=0||a[i][0]-r<0||a[i][0]+r>s[0]||a[i][1]-r<0||a[i][1]+r>s[1]) throw new AssertionError("out of bounds "+i);
                for(int j=0;j<i;j++) {
                    float d=(float)Math.hypot(a[i][0]-a[j][0],a[i][1]-a[j][1]);
                    if(d+0.001f<r+a[j][2]*VaultFpsLayout.grab(j)) throw new AssertionError("overlapping hit areas "+i+" "+j);
                }
            }
            if(a[4][2]<=a[6][2]||a[0][1]<s[1]*.65f||a[4][0]<s[0]*.75f) throw new AssertionError("primary control priority");
        }
        if(VaultFpsLayout.supported(1080,2400)||!VaultFpsLayout.supported(2400,1080)) throw new AssertionError("orientation");
        System.out.println("FPS Mobile layout: 18 configurations passed");
    }
}
