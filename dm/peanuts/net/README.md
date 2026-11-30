# dm/peanuts/net: online play on Nextendo Network

Games go online on [Nextendo Network](https://nextendo.network), the community replacement for Nintendo's online
services. Off unless `PN_ONLINE=1` is in the host's environment, which only the launcher writes, and then only for a game build it is verified
on: `g_verified` in `pn_net.c`, by main's build ID (today Mario Kart 8 Deluxe 4.0.1 and Animal Crossing: New Horizons 3.0.3).
Any other game stays offline with a
`[RED]` line until it is tried with `PN_ONLINE_UNVERIFIED=1` and added there. Off, every network call keeps
upstream's offline answers (`dm/host/hle_net.c`, `hle_offline.c`, `hle_account.c`). Upstream's local wireless over IP (`DM_COOP`,
`hle_coop.c`) replaces the same socket calls, so with `DM_COOP` set online play stays off for the run (a `[RED]` line says so).

## How

The online hooks are their own table (the `pnforce` section, `PN_FORCE` / `PN_FORCE_BIG` in `pn_net.h`), which
`dm/host/loader.c`'s `force_lookup` asks before upstream's `swforce` (one `PEANUTS` hook). The game's own network
code is left as the rewriter leaves it; what changes is the system it calls.

| File | What it serves |
|---|---|
| `pn_net.c` | nifm (the network is up, the phone's address), the SDK's socket calls on Android's sockets, the resolver with Nextendo's DNS redirect (both forms of `addrinfo`, below), nsd's server names, pctl's communication with others (allowed, as on a console without parental controls; upstream refuses it offline) |
| `pn_ssl.c` | `nn::ssl` and the `nnssl*` C interface on Mbed TLS (`dm/peanuts/third_party/mbedtls`), with the server certificate buffer and ALPN that the SDK's libcurl uses |
| `pn_npns.c` | `npns:u`, push notifications, as a console whose push channel never delivers anything (a host session of upstream's `hle_sf.c`: `sf_new_session`) |
| `pn_trust.c`, `pn_nextendo_ca.h` | which server certificates a connection trusts (below); Nextendo Network's published root CA |
| `pn_account.c` | the network service account as the Nextendo account (PID, id_token with the game's installed version in `tv`); the error applet on the host stack |
| `pn_friends.c` | the friends calls a game makes around online play: they succeed and change nothing |
| `pn_mbedtls_config.h` | Mbed TLS's threading, for the library and this folder alike |

The SDK's socket API (Mario Kart 8 Deluxe's SDK 4.4, on musl) mixes numberings: socket option levels and names and
`sockaddr` are FreeBSD's, but error numbers, `fcntl`'s `O_NONBLOCK`, poll events and `MSG_*` flags are Linux's. The
host replaces the SDK's client functions, so it speaks the game's side of that API, not the bsd service's behind it
(which yuzu / Eden / Lemon emulate). See the comment at the top of `pn_net.c`.

The SDK has two forms of `addrinfo`. The C library's `struct addrinfo` has BSD's order (`ai_canonname` at +0x18, `ai_addr` at
+0x20); `nn::socket::AddrInfo`, which the typed `GetAddrInfo` overload fills, has `ai_addr` at +0x18 and `ai_canonname` at +0x20, and a
one-byte family. Animal Crossing's Pia reads the typed form (`main+0x1270f0`); filled in BSD's order, it took the host name for the
address and its NAT check sent to `49.45.37.46` ("1-%." of `nncs1-%.n.n.srv.nintendo.net`), failing with 2618-0201.

## Servers and certificates

The DNS redirect sends Nintendo's online hosts to Nextendo Network's server, `51.178.29.194`, and the NAT check's second host
(`nncs2-*.n.n.srv.nintendo.net`) to its second server, `164.132.111.120`. Both are Nextendo Network's: they are the addresses its
official Switch client [Prelude-Nextendo](https://git.nextendo.network/NextendoNetwork/Prelude-Nextendo) uses
(`source/nextendo_config.h`: `NEXTENDO_SERVER_IP_DEFAULT`, and `NEXTENDO_SERVER_IP_NNCSD2`, the OVH server that runs Nextendo's
[NAT-check responder](https://git.nextendo.network/NextendoNetwork/nextendo-nncs)), and the certificates they present are
Nextendo's. `PN_NEXTENDO_SERVER` and `PN_NEXTENDO_NAT` replace them.

Every TLS connection verifies the server's certificate, with its host name (`pn_trust.c`):

- **A connection to an address of the redirect** trusts Nextendo Network's root CA (`pn_nextendo_ca.h`: `romfs/sd/rootCA.pem` of
  Prelude-Nextendo, the certificate Nextendo publishes for its clients; SHA-256 fingerprint `A6:54:C0:EF:…:C6:6D:49`, as Nextendo's
  [integration guide](https://wiki.nextendo.network/integration) lists `nextendo-network-ca.pem`). Its account, `znc` and NAT-check servers
  present certificates that CA issued for their names, and so do the NEX secure servers (`*.s.n.srv.nintendo.net`). Some of Nextendo's
  game services still present a self-signed certificate with no host name (`CN=nintendo-private-server`), under none of the guide's roots.
  A redirected connection to such a host, and to that host alone, takes it by the public key pinned to it (SHA-256 of the
  SubjectPublicKeyInfo; more with `PN_NEXTENDO_PIN`): `770551f1…74b8` for Mario Kart 8 Deluxe's `g2b309e01-lp1.s.n.srv.nintendo.net`
  (on both addresses), `02baa0f9…b925` for Animal Crossing: New Horizons' island services `api.hac.lp1.acbaa.srv.nintendo.net` (checked
  2026-11-16; ACNHRecomp pins the same key). The pin forgives only what a self-signed server cannot avoid (an issuer no CA vouches for, no
  host name in it): an expired certificate, or one not valid yet, still fails. Nothing else is accepted there: another self-signed key, the
  pinned key for another host, a wrong name or an expired certificate fails.
- **Any other connection** trusts the phone's system CAs (`/apex/com.android.conscrypt/cacerts`, else
  `/system/etc/security/cacerts`), and neither Nextendo's CA nor the pins.

A refused certificate fails the handshake, and the log says what it was checked against and why. The game's own verification
settings are not taken (the certificates it expects are Nintendo's, which none of these servers present).

## Credits

The DNS redirect, the token layout and the ssl fixes follow citron-nextendo and
[Lemon](https://github.com/Ghael-V/Lemon-Project) (GPL-3.0-or-later). Ryujinx-Nextendo (PolyForm Shield) is a
reference only; none of its code is here. Prelude-Nextendo (PolyForm Shield) gives Nextendo's root CA certificate and its
two server addresses: Nextendo's public data for its clients, not its code (none of that is here either).

## The account (sign-in)

The host takes the signed-in Nextendo account from `PN_NEXTENDO_PID` and `PN_NEXTENDO_TOKEN`, which only the launcher writes. Without them
online play stays off for the run (a `[RED]` line says so), even with `PN_ONLINE=1`.

The launcher's side is `dev.peanuts.online.Nextendo`, with no UI of its own (Play together, contract 2: the frontend builds Settings › Online on it):

- **`status(context, titleId)`** says whether a start of the title can go online, and why not (`OnlineStatus`): no Nextendo application in this
  build, signed out, the game not verified, verified at another version (the version it needs), the installed build not known yet, the
  application or the account's access suspended, Discord not linked, or no game token with 4 hours left. It reads only what is stored.
- **`signIn`** opens nextendo.network in the browser: OAuth 2.0 Authorization Code with PKCE (the password is only ever typed there), a loopback
  redirect on a free port picked at each sign-in, and the scopes `game.matchmaking identity`: the game token needs the first, the account's name
  the second. **`signOut`** forgets the account and revokes its refresh token. **`CONSENT`** is the text the frontend shows before the first
  online start.
- **`prepare`**, before an online start in the launcher's process: a new game token when the kept one has less than 12 hours left. **`envLines`**
  gives the start `PN_ONLINE=1` and the account only when `status` is available, so never with less than 4 hours left on the game token: the
  start is then offline. Only the launcher's process refreshes; the game's process (`:game`) reads what it stored. Every refresh runs under one
  lock, because each one replaces the refresh token. A 429 is honoured: nothing is asked again before its `Retry-After`.

- **The country** (`country`, `PN_NEXTENDO_COUNTRY`): an ISO 3166-1 alpha-2 code, the one chosen or else the phone's, for the flag Mario Kart 8
  Deluxe shows by a player's name (`pn_account.c` answers `LoadCachedNintendoAccountInfo` with it). It goes to verified builds only, with the
  account. The player's name is not online play's: games take it from Settings › Users (`DM_USERS`, `hle_account.c`) online and offline.

The refresh token and the game token are kept in the app's own files, encrypted with a key in the Android Keystore, and never logged.

The build carries no Nextendo application of its own; each builder registers one on [nextendo.network/developers](https://nextendo.network/developers)
(the portal needs a verified e-mail address and a linked Discord account): a **public application (desktop / mobile, PKCE)**, with the redirect
`http://127.0.0.1/callback` (Nextendo does not compare a loopback redirect's port) and the scopes `game.matchmaking` and `identity`. Then build
with its public client ID: `./gradlew apk -PnxApp=peanuts -PnxNextendoClientId=nxc_... ...`. A build without one cannot sign in
(`NO_APPLICATION`).

The id_token (`pn_account.c`) carries the game's installed version in its `tv` claim: the profile's display version for this
exact main, as `GetDisplayVersion` answers it, and no claim for a build the profile does not know. Nextendo's servers check it
and refuse any version but the one they serve the game at ([integration guide](https://wiki.nextendo.network/integration),
"Per-game requirements").

## Settings

`PN_ONLINE*` and `PN_NEXTENDO_*` are the launcher's alone (Play together, `peanuts/docs/PLAY-TOGETHER.md`, contract 3): a line that names one in `env.txt`,
`env-<id>.txt`, Settings › Advanced, Link Play or a game's own lines is refused at the start (`GameActivity.guard`, `dev.peanuts.online.OnlineEnv`), so no file a
game or a pack brings can start networking or stand in for the account. `PN_NET_TRACE` is a diagnostic switch and may come from `env.txt`.

| Key | Meaning |
|---|---|
| `PN_ONLINE=1` | online on, for the verified game builds |
| `PN_ONLINE_UNVERIFIED=1` | with `PN_ONLINE=1`: online on for any game, to try one that is not verified yet |
| `PN_NET_TRACE=1` | every socket and ssl call on the game's connections, with its result and the game's call site |
| `PN_NEXTENDO_SERVER`, `PN_NEXTENDO_NAT` | the redirect's addresses (default: Nextendo Network's) |
| `PN_NEXTENDO_PIN` | more pinned server keys, each for one host: `host=key`, comma-separated (the key: SHA-256 of the SubjectPublicKeyInfo, 64 hex digits), for a Nextendo server whose self-signed key changed |
| `PN_NEXTENDO_PID`, `PN_NEXTENDO_TOKEN` | the signed-in account, from the launcher; never logged |
| `PN_NEXTENDO_COUNTRY` | the account's country, an ISO 3166-1 alpha-2 code (`US`, `GB`, ...): Mario Kart 8 Deluxe's flag |

## Status

- 2026-11-13: Mario Kart 8 Deluxe 4.0.1 on the AYN Thor reaches Nextendo's login server: DNS redirect, TCP 443,
  TLS 1.3 (certificate `CN=nintendo-private-server`; not verified then, see 2026-11-16), the WebSocket upgrade (`101 Switching
  Protocols`) and the login exchange. Without a signed-in account the server turns the login away (error
  2306-0805). Next: sign-in (a Nextendo client ID for Peanuts), then matchmaking and Pia's peer-to-peer.
- 2026-11-13: signed in (with the launcher's sign-in that follows this change), Mario Kart 8 Deluxe logs in and reaches its
  online menu: the game-server session stays up, and Pia's NAT check gets its answers from both of Nextendo's
  responders (UDP, `MSG_DONTWAIT` as FreeBSD's 0x80).
- 2026-11-13: with the friends calls answered (`pn_friends.c`: `DeclareOpenOnlinePlaySession`, `AddPlayHistory`, ...;
  upstream's failures showed "An error has occurred" at character select), Mario Kart 8 Deluxe joins a Worldwide room and
  finishes a race against other players over Pia's peer-to-peer (about 750 KB each way). Mii heads draw nothing (the
  host's MiiModel stand-in, as offline).
- 2026-11-16: server certificates are verified (`pn_trust.c`, above). Checked on the PC against the live servers with the same code
  and Mbed TLS build: 14 of 14 cases as expected (Nextendo's account, `znc` and NAT-check hosts by its CA, Mario Kart's game server
  by its pinned key on both addresses; a wrong name, another self-signed key, an untrusted root and an expired certificate refused;
  Nextendo's CA and the pin refused off the redirect; github.com by the system's CAs). The AYN Thor's Android 13 store
  (`/system/etc/security/cacerts`, 125 certificates) parses whole.
- 2026-11-16, on the AYN Thor with Mario Kart 8 Deluxe 4.0.1 on Peanuts Native 0.1.3: three online runs (Turnip Gen8 V39 twice,
  the system driver once) each verify Nextendo's account server (`api-lp1.znc.srv.nintendo.net`) by its CA and the game server
  (`g2b309e01-lp1.s.n.srv.nintendo.net`) by its pinned key, log in, and join Worldwide rooms with 8 to 10 other players
  (0.5 to 1.6 MB of Pia traffic in). No certificate was refused. With Online play off (Turnip, 65 s of play at 60 fps) the log
  has no line of this folder's and no `[RED]` line that a run from before it lacks.
- 2026-11-16, on the AYN Thor with Animal Crossing: New Horizons 3.0.3 (Happy Home Paradise, Turnip Gen8 V39), on a copy of an
  island past its first day: it signs in, registers the island with its island services (`api.hac.lp1.acbaa.srv.nintendo.net`,
  `POST /api/v1/lands`, 200), logs in on its game server (`g2ee2e300-lp1.s.n.srv.nintendo.net`, the CA's `*.s.n.srv.nintendo.net`
  on 443 and 60007), passes Pia's NAT check, and hosts: Orville gives a Dodo Code. Five things stood in the way, each fixed for every
  game: pctl refused communication with others ("enable Communicate with Others in Parental Controls"); the SDK's libcurl gave
  the ssl connection a certificate buffer and an ALPN list, whose calls reached the SDK's own code and failed (2219-1035 before
  a byte was sent; `GetServerCertDetail` reads the certificate's size from the SDK's Connection object, which this handshake never
  fills, so it is answered here too); once online the game connects to `npns:u` itself and aborted on upstream's "not registered";
  the typed `addrinfo` above; and the island services' own self-signed key, pinned. Mario Kart 8 Deluxe 4.0.1 online again
  afterwards: the same sign-in, NAT check and races (5.7 MB of Pia traffic each way), and the same `[RED]` lines as before.
- Open (Animal Crossing): visiting another island is not tested (it needs another player). Nextendo has no push server, so
  best-friend messages and requests show only when the game reads its lists again. The network service account ID is the
  Nextendo PID; ACNHRecomp gives the account's `baasUserID` (`nsa` of `/api/me`), which friend lists match on. The SDK's libcurl
  calls a non-blocking `DoHandshake` in a loop without polling: about 57,000 calls (0.4 s) for one handshake to
  `api-lp1.znc.srv.nintendo.net`.
- Open: a Poll that mixes the game's sockets with upstream's eventfds reports nothing for the eventfds; ssl calls on
  a connection after its Destroy fail (`cn_id`), which Mario Kart only does while tearing down.
