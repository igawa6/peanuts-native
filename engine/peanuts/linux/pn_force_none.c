// Peanuts Native on aarch64 Linux (linux/host/CMakeLists.txt): loader.c's online hook (pn_force_lookup) without the online host. Android compiles
// engine/peanuts/net and Mbed TLS for Online on Nextendo Network; the Linux host has no online play, so every name keeps its offline implementation,
// as engine/host/tests/t_pn_force_none.c answers for the host tests
#include <stddef.h>
void *pn_force_lookup(const char *name);
void *pn_force_lookup(const char *name) { (void)name; return NULL; }
