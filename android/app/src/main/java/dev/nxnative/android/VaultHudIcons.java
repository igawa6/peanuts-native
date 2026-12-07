package dev.nxnative.android;

import android.graphics.Canvas;
import android.graphics.Paint;

/** Original, compact action pictograms. They describe the default BL2 Switch
 * bindings, without changing the input bit or the game's own remapping. */
final class VaultHudIcons {
    private VaultHudIcons() {}
    private static void line(Canvas c, Paint p, float x, float y, float a, float b) {
        c.drawLine(x,y,a,b,p);
    }
    private static void person(Canvas c, Paint p, boolean crouch) {
        if (crouch) {
            c.drawCircle(2,-5,2,p); line(c,p,0,-3,-3,1);
            line(c,p,-3,1,3,2); line(c,p,3,2,0,6); line(c,p,0,6,6,6);
            line(c,p,-1,-1,5,0);
        } else {
            c.drawCircle(0,-6,2,p); line(c,p,0,-4,0,1);
            line(c,p,0,-3,-5,-6); line(c,p,0,-3,5,-6);
            line(c,p,0,1,-4,5); line(c,p,0,1,4,4);
        }
    }
    static boolean draw(Canvas c, Paint p, String key, float x, float y, float radius, int color) {
        int oldColor=p.getColor(); float oldWidth=p.getStrokeWidth();
        Paint.Cap cap=p.getStrokeCap(); Paint.Join join=p.getStrokeJoin();
        c.save(); c.translate(x,y); c.scale(radius/10f,radius/10f);
        p.setColor(color); p.setStrokeWidth(1.35f); p.setStrokeCap(Paint.Cap.ROUND); p.setStrokeJoin(Paint.Join.ROUND);
        boolean found=true;
        switch (key) {
            case "ZR": // bullet
                c.drawRoundRect(-6,-2,5,2,1,1,p); line(c,p,5,-2,8,0); line(c,p,8,0,5,2); line(c,p,-3,-2,-3,2); break;
            case "ZL": // aim
                c.drawCircle(0,0,5,p); c.drawCircle(0,0,1,p);
                line(c,p,-8,0,-3,0); line(c,p,3,0,8,0); line(c,p,0,-8,0,-3); line(c,p,0,3,0,8); break;
            case "B": person(c,p,false); break;
            case "A": person(c,p,true); break;
            case "Y": // reload/use
                c.drawArc(-6,-6,6,6,35,290,false,p); line(c,p,6,-4,6,0); line(c,p,6,0,2,-1); break;
            case "X": // alternate use / swap
                line(c,p,-6,-3,6,-3); line(c,p,6,-3,3,-6); line(c,p,6,-3,3,0);
                line(c,p,6,3,-6,3); line(c,p,-6,3,-3,0); line(c,p,-6,3,-3,6); break;
            case "L": // action skill
                line(c,p,2,-7,-4,1); line(c,p,-4,1,0,1); line(c,p,0,1,-2,7);
                line(c,p,-2,7,5,-2); line(c,p,5,-2,1,-2); line(c,p,1,-2,2,-7); break;
            case "R": // grenade
                c.drawOval(-4,-3,4,7,p); c.drawRect(-2,-6,2,-3,p);
                c.drawCircle(4,-5,2,p); line(c,p,-3,1,3,1); line(c,p,-3,4,3,4); break;
            case "L3": // sprint
                c.drawCircle(3,-6,1.6f,p); line(c,p,1,-4,-1,1); line(c,p,-1,1,-6,5);
                line(c,p,-1,1,4,3); line(c,p,4,3,6,6); line(c,p,1,-3,6,-1); line(c,p,-1,-2,-5,-1); break;
            case "R3": // melee
                line(c,p,-6,6,5,-5); line(c,p,5,-5,7,-7); line(c,p,7,-7,6,0);
                line(c,p,6,0,-2,4); line(c,p,-5,0,0,5); break;
            case "+": // pause menu
                for(int i=-4;i<=4;i+=4) line(c,p,-6,i,6,i); break;
            case "−": // ECHO / inventory
                c.drawRoundRect(-6,-4,6,7,2,2,p); c.drawRoundRect(-3,-7,3,-4,1,1,p); c.drawRect(-3,1,3,4,p); break;
            default: found=false;
        }
        c.restore(); p.setColor(oldColor); p.setStrokeWidth(oldWidth); p.setStrokeCap(cap); p.setStrokeJoin(join);
        return found;
    }
}
