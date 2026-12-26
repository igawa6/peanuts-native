/* The touchscreen of a leased panel, read straight from its input device: no compositor delivers input for a panel it leased away. lease_touch.c does it
 * with dslease (linux/third_party/dslease, MIT). */
#ifndef PN_LEASE_TOUCH_H
#define PN_LEASE_TOUCH_H

#include <stdbool.h>

/* A finger at nx, ny (0..1 over the device's axes, as the panel scans out) went down or moved (down true), or was lifted (down false) */
typedef void (*lease_touch_fn)(bool down, float nx, float ny);

/* Starts the reading thread. device: an evdev device name, or "auto" (bottom_touchscreen, the AYN Thor's). The device is grabbed (EVIOCGRAB) so the
 * compositor stops seeing its events. A device that is missing is looked for again every 2 s. */
bool lease_touch_start(const char *device, lease_touch_fn fn);
void lease_touch_stop(void);

#endif
