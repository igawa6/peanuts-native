package dev.nxnative.android;
// PEANUTS: new file. Every game's save in the system file picker (issue #1790): another app (a save editor such as PKForge, a file manager, a sync app that
// uses the picker) is granted the root once, for every game, without All files access or a save folder to set up. SaveDocs holds the rules (which folders are
// shown, the ids, a write's copy and commit), with no Android classes so its JVM test runs it; this is its Android side.

import android.content.Context;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.os.CancellationSignal;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.ParcelFileDescriptor;
import android.provider.DocumentsContract;
import android.provider.DocumentsContract.Document;
import android.provider.DocumentsContract.Root;
import android.provider.DocumentsProvider;
import android.util.Log;

import java.io.File;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/**
 * The saves as documents, at &lt;application ID&gt;.saves, in the launcher's process (SaveStore's lock works between it and the game's :game process). Exported,
 * guarded by MANAGE_DOCUMENTS (only the system picker reaches it; other apps get grants through it). The root has FLAG_SUPPORTS_IS_CHILD, so it can be granted as
 * a tree (ACTION_OPEN_DOCUMENT_TREE). No creating, renaming or deleting: an app opens an existing file and writes it ("w", "wt", "rw", "rwt").
 * <p>
 * A refused write is a FileNotFoundException from openDocument with a sentence (SaveDocs.RUNNING, SaveDocs.BUSY), which reaches the other app. The commit runs
 * after the other app's close() has returned, on this provider's own thread; a read of that save opened meanwhile waits for it (READ_WAIT_MS), so the app can
 * read its write back and compare.
 */
public final class SavesProvider extends DocumentsProvider {
    private static final String TAG = "nxsaves";
    private static final String ROOT_ID = "saves";
    /** How long a read waits for a write of the same save that is open or being committed */
    static final long READ_WAIT_MS = 15_000;

    private static final String[] ROOT_COLUMNS = {Root.COLUMN_ROOT_ID, Root.COLUMN_DOCUMENT_ID, Root.COLUMN_TITLE, Root.COLUMN_SUMMARY, Root.COLUMN_ICON, Root.COLUMN_FLAGS};
    private static final String[] DOC_COLUMNS = {Document.COLUMN_DOCUMENT_ID, Document.COLUMN_DISPLAY_NAME, Document.COLUMN_MIME_TYPE, Document.COLUMN_FLAGS,
            Document.COLUMN_SIZE, Document.COLUMN_LAST_MODIFIED};

    private SaveDocs docs;
    private Handler closes;

    @Override public boolean onCreate() {
        docs = new SaveDocs(this::games);
        HandlerThread t = new HandlerThread("nx-saves-provider");
        t.start();
        closes = new Handler(t.getLooper());
        return true;
    }

    /** The added games, each once, with the save folder its next start uses (Folders.save) */
    private List<SaveDocs.GameSave> games() {
        Context c = getContext();
        List<SaveDocs.GameSave> out = new ArrayList<>();
        if (c == null) return out;
        // the save folder set but out of reach: its saves are not shown, nor the app's older copies in their place (AppStorage.saveFolderProblem)
        boolean folderGone = AppStorage.saveFolderProblem(c) != null;
        for (Game g : Game.load(c)) {
            if (g.titleId == null) continue;
            if (folderGone && Prefs.folder(c, "save_" + g.titleId) == null) continue;
            File save = Folders.save(c, g);
            if (save == null) continue;
            String id = g.titleId.toUpperCase(Locale.ROOT);
            out.add(new SaveDocs.GameSave(id, DefaultSaves.folderName(id, g.name), save));
        }
        return out;
    }

    private String authority() { return getContext().getPackageName() + ".saves"; }

    @Override public Cursor queryRoots(String[] projection) {
        MatrixCursor c = new MatrixCursor(projection != null ? projection : ROOT_COLUMNS);
        Context ctx = getContext();
        MatrixCursor.RowBuilder r = c.newRow();
        r.add(Root.COLUMN_ROOT_ID, ROOT_ID);
        r.add(Root.COLUMN_DOCUMENT_ID, SaveDocs.ROOT);
        r.add(Root.COLUMN_TITLE, ctx.getApplicationInfo().loadLabel(ctx.getPackageManager()).toString());
        r.add(Root.COLUMN_SUMMARY, "Game saves");
        r.add(Root.COLUMN_ICON, ctx.getApplicationInfo().icon);
        r.add(Root.COLUMN_FLAGS, Root.FLAG_SUPPORTS_IS_CHILD | Root.FLAG_LOCAL_ONLY);
        return c;
    }

    @Override public Cursor queryDocument(String documentId, String[] projection) throws FileNotFoundException {
        MatrixCursor c = new MatrixCursor(projection != null ? projection : DOC_COLUMNS);
        row(c, docs.resolve(documentId));
        return c;
    }

    @Override public Cursor queryChildDocuments(String parentDocumentId, String[] projection, String sortOrder) throws FileNotFoundException {
        MatrixCursor c = new MatrixCursor(projection != null ? projection : DOC_COLUMNS);
        for (SaveDocs.Doc d : docs.children(parentDocumentId)) row(c, d);
        c.setNotificationUri(getContext().getContentResolver(), DocumentsContract.buildChildDocumentsUri(authority(), parentDocumentId));
        return c;
    }

    private void row(MatrixCursor c, SaveDocs.Doc d) {
        boolean dir = d.dir();
        MatrixCursor.RowBuilder r = c.newRow();
        r.add(Document.COLUMN_DOCUMENT_ID, d.id);
        r.add(Document.COLUMN_DISPLAY_NAME, d.root() ? getContext().getApplicationInfo().loadLabel(getContext().getPackageManager()).toString() : d.name);
        r.add(Document.COLUMN_MIME_TYPE, dir ? Document.MIME_TYPE_DIR : "application/octet-stream");
        r.add(Document.COLUMN_FLAGS, dir ? 0 : Document.FLAG_SUPPORTS_WRITE);
        r.add(Document.COLUMN_SIZE, dir ? null : d.size());
        r.add(Document.COLUMN_LAST_MODIFIED, d.root() ? null : d.modified());
    }

    @Override public boolean isChildDocument(String parentDocumentId, String documentId) { return docs.isChild(parentDocumentId, documentId); }

    @Override public ParcelFileDescriptor openDocument(String documentId, String mode, CancellationSignal signal) throws FileNotFoundException {
        SaveDocs.Doc d = docs.resolve(documentId);
        if (d.dir()) throw new FileNotFoundException(documentId + ": a folder");
        if (mode == null || mode.indexOf('w') < 0) {
            if (!docs.awaitWrite(d, READ_WAIT_MS)) Log.w(TAG, documentId + ": read opened while a write of its save is still open");
            return ParcelFileDescriptor.open(d.file, ParcelFileDescriptor.MODE_READ_ONLY);
        }
        SaveDocs.Write w;
        try {
            w = docs.beginWrite(documentId);
        } catch (FileNotFoundException e) {
            throw e;
        } catch (IOException | RuntimeException e) {
            Log.w(TAG, documentId + ": write refused: " + e.getMessage());
            throw new FileNotFoundException(e.getMessage());
        }
        try {
            String parent = d.id.contains("/") ? d.id.substring(0, d.id.lastIndexOf('/')) : SaveDocs.ROOT;
            return ParcelFileDescriptor.open(w.file, ParcelFileDescriptor.parseMode(mode), closes, e -> {
                if (e != null) {   // the other app failed (closeWithError) or died: the save was never touched
                    Log.w(TAG, documentId + ": write not saved, the app closed it with an error: " + e.getMessage());
                    w.abort();
                    return;
                }
                try {
                    w.commit();
                    Log.i(TAG, documentId + ": saved");
                } catch (IOException | RuntimeException x) {
                    // the other app saw its close succeed: the player is told here, and a read back (which waited for this commit) still shows the old save
                    Log.w(TAG, documentId + ": write could not be saved: " + x.getMessage());
                    String game = d.game != null ? d.game.label : documentId;
                    new Handler(android.os.Looper.getMainLooper()).post(() -> android.widget.Toast.makeText(getContext(),
                            "The save another app wrote for " + game + " could not be saved: " + x.getMessage() + ". Open it again in that app to see what is saved.", android.widget.Toast.LENGTH_LONG).show());
                }
                getContext().getContentResolver().notifyChange(DocumentsContract.buildChildDocumentsUri(authority(), parent), null);
                getContext().getContentResolver().notifyChange(DocumentsContract.buildDocumentUri(authority(), documentId), null);
            });
        } catch (IOException | RuntimeException e) {
            w.abort();
            throw new FileNotFoundException(documentId + ": " + e.getMessage());
        }
    }
}
