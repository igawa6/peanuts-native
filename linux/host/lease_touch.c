/* The leased panel's touchscreen (lease_touch.h), on dslease's evdev reader and its thread (linux/third_party/dslease, MIT): the device found by its
 * name and grabbed, each change of the first finger handed on, the device looked for again every 2 s while it is missing (across a suspend). */
#include "lease_touch.h"

#include <dslease.h>
#include <string.h>

static struct {
    lease_touch_fn fn;
    struct dsl_touch_thread *thread;
} T;

static void on_point(const struct dsl_touch_point *point, void *data) {
    (void)data;
    T.fn(point->down, point->x, point->y);
}

bool lease_touch_start(const char *device, lease_touch_fn fn) {
    T.fn = fn;
    T.thread = dsl_touch_thread_start(strcmp(device, "auto") ? device : "bottom_touchscreen", on_point, NULL);
    return T.thread != NULL;
}

void lease_touch_stop(void) {
    dsl_touch_thread_stop(T.thread);
    T.thread = NULL;
}
