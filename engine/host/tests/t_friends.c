// nn::friends availability, ensure-available, cut-object and no-Uid overloads (hle_friends.c): every hook registers the expected Switch mangled symbol in swforce,
// reports lists unavailable without touching friend:u, clears output pointers safely, and fails async requests immediately.
#include "../hle_friends.c"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static int g_bind_calls, g_signal_calls;
void hle_bind_system_event(void *g, int signaled) { (void)g; (void)signaled; g_bind_calls++; }
void hle_signal_system_event(void *g) { (void)g; g_signal_calls++; }

int main(void) {
    // Availability queries without a Uid: report unavailable (0) and return RES_OK, safely accepting NULL
    uint8_t avail = 1;
    assert(h_fr_ListAvailNoUid(&avail) == RES_OK && avail == 0);
    assert(h_fr_ListAvailNoUid(NULL) == RES_OK);
    avail = 1;
    assert(h_fr_BlockedAvailNoUid(&avail) == RES_OK && avail == 0);
    assert(h_fr_BlockedAvailNoUid(NULL) == RES_OK);

    // Ensure-available calls (with and without Uid): fail at once without connecting to friend:u
    uint8_t ctx[64] = {0}, uid[16] = {1};
    assert(h_fr_ListEnsureNoUid(ctx) == RES_FAIL);
    assert(h_fr_BlockedEnsure(ctx, uid) == RES_FAIL);
    assert(h_fr_BlockedEnsureNoUid(ctx) == RES_FAIL);

    // AsyncContext: completion event signals immediately, Cancel succeeds on a cut object, result is RES_FAIL
    uint8_t ev[64] = {0};
    h_fr_AcCtor(ctx);
    assert(h_fr_AcGetEv(ctx, ev) == RES_OK && g_signal_calls == 1);
    assert(h_fr_AcResult(ctx) == RES_FAIL);
    assert(h_fr_AcCancel(ctx) == RES_OK);
    h_fr_AcDtor(ctx);

    // Remaining no-Uid overloads, Friend/Profile service hooks, and NotificationQueue cut-object methods
    uint8_t buf[64] = {0};
    size_t img_sz = 99;
    assert(h_fr_GetProfileListNoUid(ctx, buf, buf, 1) == RES_FAIL);
    assert(h_fr_UpdateFriendInfoNoUid(buf, buf, 1) == RES_FAIL);
    assert(h_fr_FriendUpdate(buf) == RES_FAIL);
    assert(h_fr_FriendProfileImg(buf, &img_sz, buf, sizeof buf) == RES_FAIL && img_sz == 0);
    assert(h_fr_FriendProfileImg(buf, NULL, buf, sizeof buf) == RES_FAIL);
    assert(h_fr_ProfileImgUrl(buf, buf, 0) == RES_FAIL);
    assert(h_fr_NqInitNoUid(buf) == RES_FAIL);
    h_fr_NqFin(buf);
    assert(h_fr_NqClear(buf) == RES_FAIL);
    assert(h_fr_OpenSessionNoUid() == RES_FAIL);
    assert(h_fr_CloseSessionNoUid() == RES_FAIL);
    assert(h_fr_UpInitNoUid(buf) == RES_FAIL);

    // List helpers zero count and accept NULL
    int count = 99;
    assert(h_fr_GetBlocked(&count, buf, uid, 0, 4) == RES_FAIL && count == 0);
    assert(h_fr_GetBlocked(NULL, buf, uid, 0, 4) == RES_FAIL);
    count = 99;
    assert(h_fr_GetBlocked4(&count, buf, 0, 4) == RES_OK && count == 0);

    // Quiet notification events bind without signaling
    assert(h_fr_NqGetEv(buf) == g_ev_notify && g_bind_calls == 1);
    assert(h_fr_InvEv() == g_ev_invite && g_bind_calls == 2);

    // Verify exact mangled symbol names registered by HLE_FORCE for all 17 added hooks
    assert(strcmp(hle_force_h_fr_AcCancel.name, "_ZN2nn7friends12AsyncContext6CancelEv") == 0);
    assert(strcmp(hle_force_h_fr_ListAvailNoUid.name, "_ZN2nn7friends27CheckFriendListAvailabilityEPb") == 0);
    assert(strcmp(hle_force_h_fr_BlockedAvailNoUid.name, "_ZN2nn7friends32CheckBlockedUserListAvailabilityEPb") == 0);
    assert(strcmp(hle_force_h_fr_ListEnsureNoUid.name, "_ZN2nn7friends25EnsureFriendListAvailableEPNS0_12AsyncContextE") == 0);
    assert(strcmp(hle_force_h_fr_BlockedEnsure.name, "_ZN2nn7friends30EnsureBlockedUserListAvailableEPNS0_12AsyncContextERKNS_7account3UidE") == 0);
    assert(strcmp(hle_force_h_fr_BlockedEnsureNoUid.name, "_ZN2nn7friends30EnsureBlockedUserListAvailableEPNS0_12AsyncContextE") == 0);
    assert(strcmp(hle_force_h_fr_GetProfileListNoUid.name, "_ZN2nn7friends14GetProfileListEPNS0_12AsyncContextEPNS0_7ProfileEPKNS_7account23NetworkServiceAccountIdEi") == 0);
    assert(strcmp(hle_force_h_fr_UpdateFriendInfoNoUid.name, "_ZN2nn7friends16UpdateFriendInfoEPNS0_6FriendEPKNS_7account23NetworkServiceAccountIdEi") == 0);
    assert(strcmp(hle_force_h_fr_FriendUpdate.name, "_ZN2nn7friends6Friend6UpdateEv") == 0);
    assert(strcmp(hle_force_h_fr_FriendProfileImg.name, "_ZNK2nn7friends6Friend15GetProfileImageEPmPvm") == 0);
    assert(strcmp(hle_force_h_fr_ProfileImgUrl.name, "_ZNK2nn7friends7Profile18GetProfileImageUrlEPNS0_3UrlENS0_9ImageSizeE") == 0);
    assert(strcmp(hle_force_h_fr_NqInitNoUid.name, "_ZN2nn7friends17NotificationQueue10InitializeEv") == 0);
    assert(strcmp(hle_force_h_fr_NqFin.name, "_ZN2nn7friends17NotificationQueue8FinalizeEv") == 0);
    assert(strcmp(hle_force_h_fr_NqClear.name, "_ZN2nn7friends17NotificationQueue5ClearEv") == 0);
    assert(strcmp(hle_force_h_fr_OpenSessionNoUid.name, "_ZN2nn7friends28DeclareOpenOnlinePlaySessionEv") == 0);
    assert(strcmp(hle_force_h_fr_CloseSessionNoUid.name, "_ZN2nn7friends29DeclareCloseOnlinePlaySessionEv") == 0);
    assert(strcmp(hle_force_h_fr_UpInitNoUid.name, "_ZN2nn7friends12UserPresence10InitializeEv") == 0);

    puts("t_friends: OK");
    return 0;
}
