package dev.nxnative.android;

/** Pure geometry for the two-thumb FPS preset; Android-free for regression tests.
 * Positions use the shorter landscape dimension so wide phones retain thumb reach.
 * Keys refer to the existing Switch inputs; no game bindings are changed. */
final class VaultFpsLayout {
    static final String[] KEYS = {"MOVE","DPAD","L3","L","ZR","ZL","Y","B","A","X","R3","R","−","+"};
    private VaultFpsLayout() {}
    static boolean supported(int w,int h) { return h > 0 && w >= 1.5f*h; }
    static float[][] positions(int w,int h,float scale) {
        float u=Math.min(h,w/1.70f), y=h-u;
        float[][] a={
            {.20f*u,y+.77f*u,.098f*u}, // walk
            {.13f*u,y+.37f*u,.055f*u}, // compact directional menu / weapon shortcuts
            {.35f*u,y+.56f*u,.045f*u}, // sprint
            {.43f*u,y+.79f*u,.056f*u}, // skill
            {w-.15f*u,y+.59f*u,.080f*u}, // large primary fire
            {w-.34f*u,y+.46f*u,.058f*u}, // ADS
            {w-.15f*u,y+.35f*u,.055f*u}, // reload / use
            {w-.13f*u,y+.82f*u,.065f*u}, // jump
            {w-.31f*u,y+.84f*u,.060f*u}, // crouch
            {w-.50f*u,y+.91f*u,.049f*u}, // swap
            {w-.49f*u,y+.68f*u,.052f*u}, // melee
            {w-.35f*u,y+.24f*u,.050f*u}, // grenade
            {.30f*w,.095f*u,.041f*u}, // ECHO
            {.75f*w,.095f*u,.041f*u} // pause (inset from performance overlay)
        };
        // Respect the native stick/D-pad grab rings when scaling controls.
        scale=Math.max(.60f,Math.min(1.50f,scale));
        float[] radii=new float[a.length];
        for(int i=0;i<a.length;i++) {
            float grab=grab(i);
            radii[i]=Math.min(a[i][2]*scale, .96f*Math.min(Math.min(a[i][0],w-a[i][0]),Math.min(a[i][1],h-a[i][1]))/grab);
        }
        for(int i=0;i<a.length;i++) for(int j=i+1;j<a.length;j++) {
            float dist=(float)Math.hypot(a[i][0]-a[j][0],a[i][1]-a[j][1]);
            float needed=radii[i]*grab(i)+radii[j]*grab(j);
            if(needed>dist*.93f) {
                float k=dist*.93f/needed; radii[i]*=k; radii[j]*=k;
            }
        }
        for(int i=0;i<a.length;i++) a[i][2]=radii[i];
        return a;
    }
    static float grab(int i) { return i==0?1.4f:i==1?1.3f:1f; }
}
