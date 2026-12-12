package dev.nxnative.android;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.media.projection.MediaProjection;
import android.media.projection.MediaProjectionManager;
import android.os.Build;
import android.os.IBinder;
import android.util.Log;

/**
 * PEANUTS: Remote Play's foreground service. Android hands out the screen capture (MediaProjection) only to a process running a foreground service of type
 * mediaProjection, so this one runs in the game's process (":game") from the player's consent until Remote Play stops, with a quiet notification that says
 * the screen is being sent.
 */
public final class RemotePlayService extends Service {
    private static final String CHANNEL = "peanuts_remote_play";
    private static final int NOTE = 7102;

    static void start(Context c, int resultCode, Intent consent) {
        c.startForegroundService(new Intent(c, RemotePlayService.class).putExtra("code", resultCode).putExtra("consent", consent));
    }

    static void stop(Context c) {
        try { c.stopService(new Intent(c, RemotePlayService.class)); } catch (RuntimeException ignored) {}
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        NotificationManager nm = getSystemService(NotificationManager.class);
        nm.createNotificationChannel(new NotificationChannel(CHANNEL, "Play Together", NotificationManager.IMPORTANCE_LOW));
        Notification n = new Notification.Builder(this, CHANNEL)
                .setSmallIcon(android.R.drawable.ic_menu_share)
                .setContentTitle("Play Together")
                .setContentText("Sending the game to Moonlight on this network")
                .setOngoing(true)
                .build();
        startForeground(NOTE, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION);
        Intent consent = intent == null ? null : consent(intent);
        MediaProjection projection = null;
        if (consent != null) {
            try {
                projection = getSystemService(MediaProjectionManager.class).getMediaProjection(intent.getIntExtra("code", 0), consent);
            } catch (RuntimeException e) {
                Log.w(RemotePlay.TAG, "screen capture refused: " + e);
            }
        }
        RemotePlay.projectionReady(this, projection);
        return START_NOT_STICKY;
    }

    @SuppressWarnings("deprecation")
    private static Intent consent(Intent intent) {   // the typed getParcelableExtra is Android 13's; the app runs from Android 12
        return Build.VERSION.SDK_INT >= 33 ? intent.getParcelableExtra("consent", Intent.class) : intent.getParcelableExtra("consent");
    }

    @Override
    public IBinder onBind(Intent intent) { return null; }
}
