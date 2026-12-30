# App language PR review and revision plan

This assessment covers [PR #3362](https://github.com/igawa6/peanuts-native/pull/3362) and the maintainer's
integration feedback. It is checked on December 20, 2026 against the following revisions.

| Revision | Commit |
|---|---|
| Reviewed `feat/app-language` head | `f5c060ef69758b9fd35b91bcd1e48871740524c1` |
| Reviewed `upstream/dev` | `ba5eb6f58a8e66a4ca8f3b9e36b07f7302922e71` |
| Their merge base | `91903aed7f19ea427429943d10e57ba9aa558ef9` |

The recommendation is to retain the language architecture and complete the integration and regression fixes
below before merge. No fundamental architecture defect is confirmed within this review's scope. The review
reproduces four test problems and finds conflicts with the reviewed `dev` revision. The proposed code and test
changes remain unimplemented in this documentation update.

## Maintainer feedback

| Source | Feedback | Assessment |
|---|---|---|
| [December 18, 2026, 11:10 UTC](https://github.com/igawa6/peanuts-native/pull/3362#issuecomment-7838615364) | The maintainer merges `dev`, resolves the package-move conflicts from #3436 in `InGamePanel.java`, `CompanionSection.java` and `LibrarySettings.java`, preserves translations and updates class names. The maintainer reports successful app compilation and asks the author to pull before pushing. | The reviewed head includes this integration. Its compilation report applies to that earlier state. |
| Same December 18 comment | Adapt the English-literal assertions in `tests/test_companion_beside.py` and `tests/test_controllers_join.py`. | Both assertions still fail on the reviewed head. |
| [December 19, 2026, 18:06 UTC](https://github.com/igawa6/peanuts-native/pull/3362#issuecomment-7872085564) | Merge updated `dev` once more, preserve both sides, and omit `PEANUTS` markers from new comments following #3464. | A merge simulation reports 37 conflicted files. Resolve each behavior and resource change together, and retain the comment cleanup. |

The second merge is the maintainer's specific request for this integration. The repository's general
[contribution rules](../../../AGENTS.md) remain rebase-based. This review applies no merge or rebase.

## Architecture to preserve

The [Android app languages guide](app-languages.md) describes the implementation and translation process.
The integration should preserve these properties.

| Area | Required preservation |
|---|---|
| Platform locale selection | Android 12 and 12L use an Activity-local override. Android 13 and later use `LocaleManager`. Keep the one-time legacy-preference migration and clearing behavior. |
| Game and title language | Automatic game language and title metadata use the actual system locale. Keep app language independent from saved console and game choices, native language mapping and build outputs. Avoid introducing `Locale.setDefault`. |
| Resource lifetime | Retain the Activity-owned localized resource cache and refresh it when the Activity changes. |
| Busy state | Preserve the guard against changing the app language through the in-app picker during a build or live gameplay. |
| Identity and search | Keep stable setting keys, view IDs, action state and controller focus. Retain search across all registered languages. |
| Chinese matching | An explicit script takes precedence. Without a script, Taiwan, Hong Kong and Macao select Traditional Chinese. |

## Integration findings

The read-only simulation uses the two pinned tips above.

```sh
git merge-tree --write-tree --name-only upstream/dev HEAD
```

It reports 37 conflicted files. The working tree remains unchanged. The following files have behavior that
needs particular attention during resolution.

| File | Behavior and localization to preserve |
|---|---|
| [BuildService.java](../../../app/src/main/java/dev/peanuts/build/BuildService.java) | Keep the upstream fallback to an installed `.pnk` when kit retrieval fails. Also keep the logic that skips downloads for other programs with an installed `.pnk`. Localize the resulting UI text without removing those paths. |
| [KitImportUi.java](../../../app/src/main/java/dev/peanuts/ui/KitImportUi.java) | Keep staged imports, `.pnk` recognition, rejection of raw profiles, temporary-file cleanup and Activity lifetime checks. Audit all UI strings introduced by the resolution. |
| [GameSettings.java](../../../app/src/main/java/dev/peanuts/app/GameSettings.java) | The simulation identifies fifteen conflict regions. Keep upstream `frameGen(...)` and `Lsfg.summary`, the localized labels and stable IDs such as `game_shader_card`. |
| Other conflicts | Review `GameActivity` and the comment-only `SettingsPage` conflicts individually. Preserve runtime behavior, resource wiring and upstream comment cleanup. |

Taking an entire conflicted file from either side risks losing behavior or translations. Resolve the
individual changes, then review the resulting diff against both parents.

## Reproduced test problems

All four problems below reproduce on the reviewed PR head. They block the affected checks. These results
describe that head, and merged-tree behavior remains unverified.

| Location and test | Evidence and cause | Recommended change | Confidence |
|---|---|---|---|
| [test_companion_beside.py](../../../tests/test_companion_beside.py), line 98, `Menus.test_arrange_screens` | The assertion expects the literal **Arrange screens**. Production code uses `ui(a, R.string.menu_arrange)`. | Assert the resource wiring while retaining coverage of the stable `panel` identity and `ArrangeScreens` callback. | High |
| [test_controllers_join.py](../../../tests/test_controllers_join.py), line 73, `Source.test_page_is_wired` | The assertion expects the literal **Controllers**. Production code uses `R.string.setting_controls_controllers_title`. | Adapt the resource assertion and preserve the stable identity, `ControllersActivity` callback, focus, ordering and layout checks. | High |
| [test_android_applanguage.py](../../../packer/tests/test_android_applanguage.py), lines 125-126, `Resources.test_actions_do_not_depend_on_translated_button_text` | The test opens the old `dev/peanuts/CatalogActivity.java` path after the package move. | Read `dev/peanuts/companion/CatalogActivity.java`. Retain installed-version state checks, the `if (remove)` branch and rejection of button-text-based action selection. | High |
| [test_android_preparetext.py](../../../packer/tests/test_android_preparetext.py), lines 111-112, `Wiring.test_guest_vulkan_version_ends_without_retry` | The regular expression expects an unbraced one-line `if (!inArea)` followed immediately by `break`. The `VERSION_UNPLAYABLE` branch now has braces and sets `pageThere = true`. The `with_labels` helper already resolves translated resources. | Adapt the structural assertion to the current branch. Preserve game-page navigation and the absence of **Retry** in that branch. Replacing a label alone leaves the mismatch. | High |

### Comment cleanup

Remove `PEANUTS` prefixes from newly added comments while preserving their explanations. One example is the
comment about shared item keys and localized labels in `Overlay.java`. Keep identifiers and inherited moved
content outside the cleanup unless their integration requires an edit.

`tests/test_companion_beside.py`, line 45, still requires `// PEANUTS` on three hooks. Upstream removes that
marker requirement and retains the behavior checks. Preserve that upstream change when integrating #3464.

## Recommended revision scope

| Order | Revision | Acceptance evidence |
|---|---|---|
| 1 | Follow the maintainer's one-time request to integrate updated `dev`. Resolve conflicts while retaining upstream behavior, translated resources and stable identities. | Review every conflict resolution against both parents and confirm that no conflict markers remain. |
| 2 | Adapt the four tests above and retain upstream comment cleanup. | The targeted suite passes with its Java checks enabled. Each assertion continues to protect the behavior described above. |
| 3 | Audit newly introduced UI text and resource definitions. | Check resource keys, duplicate or blank entries, numbered placeholders and types, plural messages and array lengths in all registered languages. |
| 4 | Validate the integrated tree and compare it with `dev` alone. | Run the full applicable tests, app compilation, PR readiness and publishing checks. Record inherited failures separately. |
| 5 | Exercise Android behavior. | Record the device, OS, driver, build and observed results using the matrix below and the [device testing guide](TESTING.md). |

| Device coverage | Scenarios |
|---|---|
| Android 12 and 12L | System default and all four supported languages, Activity reuse and recreation, cold starts and legacy-preference handling. |
| Android 13 and later | In-app and platform language settings, one-time migration, clearing the override, recreation and restart. |
| Settings and game language | Multilingual search, controller focus and navigation, automatic and explicit game languages, and title metadata with a fixed device locale. |
| Integrated UI paths | Import, kit fallback, build status and frame-generation controls with translated labels. |
| Gameplay and second display | Quick menu during a running game, busy-state behavior and the companion on a physical second display. Follow the device guide's test-install and copied-save rules. |

## Verification record

The targeted run on the reviewed PR head uses the following command.

```sh
python -m unittest -v \
  tests.test_companion_beside \
  tests.test_controllers_join \
  packer.tests.test_android_applanguage \
  packer.tests.test_android_gamelanguage \
  tests.test_settings_search \
  tests.test_settings_sections \
  tests.test_settings_explain \
  tests.test_ui_sounds \
  packer.tests.test_android_audiofocus \
  packer.tests.test_android_hud \
  packer.tests.test_android_preparetext \
  packer.tests.test_android_recommend \
  tests.test_home_views
```

| Check | Observed result |
|---|---|
| Targeted tests | 113 tests, comprising 91 passes, 3 failures, 1 error and 18 skips. Exit status 1. The four problems are listed above. |
| Java-dependent coverage | The environment lacks a JDK and `javac`. Some coverage also requires `android.jar`. Skipped checks provide no execution evidence for those paths. |
| `python scripts/pr_ready.py --base upstream/dev` | Exit status 1 with one must-fix finding and 182 warnings before this documentation update. The branch is 62 commits behind the reviewed `dev` tip and has conflicts. |
| Readiness warning scope | The baseline includes translated-resource punctuation, shared-code scope, change size, an existing merge commit and historical committer metadata. The reviewed range contains six PR commits, 276 files and about 23,641 changed lines. These warnings need individual classification. |
| Publishing baseline | The default publishing scan flags two existing Android storage aliases in `Frontend.java` and `FrontendJvmTest.java`. Both files are unchanged against the origin branch and contain the same aliases in the reviewed `dev` tip. The scanner's default base includes unrelated upstream changes. A scan using the actual PR merge base reports no publishing finding. |
| File scope inspection | No new binary, vendored-code change, APK, shared library or shader-chain change is identified in the reviewed PR scope. |

This review does not run the complete test suites, compile an APK, execute the skipped JVM checks, test a
merged tree, or run on an Android device or GPU driver. The maintainer's earlier compilation report remains
historical evidence. Existing device evidence in the language guide belongs to its recorded builds.

The branch still needs integration, the four regression-test repairs and the validation above before it is
ready to merge. This documentation commit changes no app code, resource or test behavior.
