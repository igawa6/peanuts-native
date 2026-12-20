"""Source and contract checks for the .pnk Settings/Build kits UI, About link, and update badges."""
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
UI = REPO / 'app/src/main/java/dev/peanuts/ui'

OWNED_JAVA = (
    'KitsUi.java',
    'LibrarySettings.java',
    'AboutData.java',
    'AboutPage.java',
    'GamePage.java',
    'GameSheet.java',
    'Library.java',
    'KitImportUi.java',
)


def read_ui(name):
    return (UI / name).read_text(encoding='utf-8')


class SettingsAndFeedUi(unittest.TestCase):
    def test_build_kits_and_mod_kits_rows(self):
        lib = read_ui('LibrarySettings.java')
        self.assertIn('if (dev.peanuts.build.Kits.remote()) card.addView(KitsUi.row(a));', lib)
        self.assertIn('else if (dev.peanuts.build.ModKits.fetches()) card.addView(KitsUi.modRow(a));', lib)
        self.assertIn('if (!dev.peanuts.build.Kits.remote()) card.addView(KitsUi.row(a));', lib)

    def test_kits_ui_wires_pnk_feed_trust_and_migration(self):
        kits = read_ui('KitsUi.java')
        for token in (
            'PnkFeedClient.feedAllowed(a)',
            'PnkFeedClient.allowFeed(a, on)',
            'PnkFeedClient.readCachedSnapshot(app)',
            'PnkFeedClient.syncFeed(app,',
            'PnkFeedClient.fetchKitToStage(app, entry,',
            'PnkFeedClient.entryFor(app, key)',
            'PnkTrust.trustStatus(app)',
            'PnkMigration.hasPendingLegacyMigration(app)',
            'PnkMigration.migrateLegacyIfNeeded(app,',
            'KitImportUi.pickPnk(a,',
            'KitImportUi.presentStagedPnk(a, staged, entry.titleId,',
            'Sheet.message(d,',
            'static void invalidateFeedCache()',
            'private static void safeDismiss(Activity a, android.app.AlertDialog d)',
            'static View modRow(Activity a)',
        ):
            self.assertIn(token, kits, f'KitsUi.java missing {token}')
        self.assertNotIn('d.setTitle(', kits)
        self.assertNotIn('d.setMessage(', kits)
        self.assertNotIn('PnkFeedClient.readCachedSnapshot(a)', kits)
        self.assertNotIn('PnkStore.listInstalled(a)', kits)
        self.assertNotIn('PnkMigration.hasPendingLegacyMigration(a)', kits)
        self.assertIn('if (Kits.remote()) {', kits)
        self.assertIn('if (KitsAhead.running()) progress(a, after[0]);', kits)
        self.assertIn('Use a legacy .zip kit', kits)
        self.assertIn('inFlightEntries', kits)

    def test_staged_pnk_handoff_uses_capability_sheet(self):
        imp = read_ui('KitImportUi.java')
        self.assertIn('public static void presentStagedPnk(', imp)
        self.assertIn('probeAndShowStagedPnk(', imp)
        self.assertIn('PnkCapabilitySheet.show(', imp)


class AboutEntries(unittest.TestCase):
    def test_about_data_lists_peanuts_kits(self):
        data = read_ui('AboutData.java')
        self.assertIn('"https://github.com/davdxpx/peanuts-kits"', data)
        self.assertIn('"GPL-3.0-only"', data)
        self.assertIn('{"Build Kits", "peanuts-kits signed kit feed", "GPL-3.0-only", "https://github.com/davdxpx/peanuts-kits"}', data)

    def test_about_page_explains_signed_verification(self):
        page = read_ui('AboutPage.java')
        self.assertIn('Signed build kits', page)
        self.assertIn('root keys', page)
        self.assertIn('delegation', page)
        self.assertIn('revocation', page)


class UpdateBadges(unittest.TestCase):
    def test_impact_classification_states(self):
        kits = read_ui('KitsUi.java')
        for state in (
            'PLAY_ONLY',
            'META_ONLY',
            'REBUILD_CONTENT',
            'REBUILD_SHADERS',
            'REBUILD_CODE',
            'NEEDS_NEWER_APP',
        ):
            self.assertIn(state, kits, f'KitsUi.java missing impact {state}')
        self.assertIn('Update ready, no rebuild', kits)
        self.assertIn('Update available, rebuild', kits)
        self.assertIn('Requires app version', kits)

    def test_game_page_game_sheet_and_library_never_block_ui_thread(self):
        page = read_ui('GamePage.java')
        self.assertIn('KitsUi.cachedEntry(f.titleId)', page)
        self.assertIn('KitsUi.refreshFeedEntryAsync(a, f.titleId,', page)
        self.assertIn('KitsUi.downloadPnkUpdate(a, entry, f.again)', page)
        self.assertNotIn('PnkFeedClient.entryFor(', page)

        sheet = read_ui('GameSheet.java')
        self.assertIn('KitsUi.cachedEntry(titleId)', sheet)
        self.assertIn('KitsUi.refreshFeedEntryAsync(a, titleId,', sheet)
        self.assertIn('KitsUi.downloadPnkUpdate(a, entry, this::afterPnkImported)', sheet)
        self.assertIn('r.view.setEnabled(false);', sheet)
        self.assertNotIn('PnkFeedClient.entryFor(', sheet)

        lib = read_ui('Library.java')
        kits_fn = lib[lib.index('private void kits() {'):]
        bg = kits_fn[kits_fn.index('new Thread(() -> {'):kits_fn.index('}, "kits-fixes-home").start();')]
        self.assertIn('PnkFeedClient.readCachedSnapshot(a)', bg)
        self.assertIn('KitsUi.cacheSnapshot(snap)', bg)
        self.assertNotIn('PnkFeedClient.entryFor(', bg)
        self.assertIn('KitsUi.downloadPnkUpdate(a, fe, this::kits)', lib)
        self.assertIn('KitsUi.pnkImpactBadge(', lib)
        self.assertIn('KitsUi.pnkCanDownload(', lib)

    def test_sheet_only_and_hygiene(self):
        clean_whole = ('KitsUi.java', 'AboutData.java', 'AboutPage.java', 'GamePage.java', 'GameSheet.java', 'KitImportUi.java')
        for name in OWNED_JAVA:
            raw = (UI / name).read_bytes()
            self.assertNotIn(b'\r', raw, f'{name} contains CR bytes')
            text = raw.decode('utf-8')
            self.assertNotIn('AlertDialog.Builder(', text, f'{name} uses AlertDialog.Builder')
            self.assertNotIn('PadFocus.Builder(', text, f'{name} uses PadFocus.Builder')
            if name in clean_whole:
                for ch, label in (('\u2014', 'em dash'), ('\u2013', 'en dash'), ('\u2022', 'bullet')):
                    self.assertNotIn(ch, text, f'{name} contains {label}')
            for s in re.findall(r'"((?:[^"\\]|\\.)*)"', text):
                for ch, label in (('\u2014', 'em dash'), ('\u2013', 'en dash'), ('\u2022', 'bullet')):
                    self.assertNotIn(ch, s, f'{name} string literal contains {label}: {s}')


if __name__ == '__main__':
    unittest.main()
