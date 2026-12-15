/*
 * kaia-idle: tell when the desktop goes idle, and when it comes back.
 *
 *     kaia-idle SECONDS
 *
 * Prints "idle" once nobody has touched the keyboard, mouse or anything else
 * for SECONDS, and "resumed" as soon as someone does, each on its own line, for
 * as long as the session lasts. It asks the compositor (ext-idle-notify-v1,
 * which KWin offers), so it sees what KWin sees, and it waits while anything
 * holds the screen awake through Wayland, as a playing video does. It exits
 * non-zero when the compositor goes away.
 *
 * Plasma on Wayland has no other way to ask: org.freedesktop.ScreenSaver's
 * GetSessionIdleTime answers "not supported on this platform".
 *
 * Built by ./install.sh maze:
 *     wayland-scanner client-header ext-idle-notify-v1.xml ext-idle-notify-v1.h
 *     wayland-scanner private-code ext-idle-notify-v1.xml ext-idle-notify-v1.c
 *     cc -O2 -o kaia-idle kaia-idle.c ext-idle-notify-v1.c -lwayland-client
 */
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wayland-client.h>

#include "ext-idle-notify-v1.h"

static struct wl_seat *seat;
static struct ext_idle_notifier_v1 *notifier;

static void global(void *data, struct wl_registry *registry, uint32_t name,
                   const char *interface, uint32_t version)
{
    (void)data;
    (void)version;
    if (!seat && strcmp(interface, wl_seat_interface.name) == 0)
        seat = wl_registry_bind(registry, name, &wl_seat_interface, 1);
    else if (!notifier && strcmp(interface, ext_idle_notifier_v1_interface.name) == 0)
        notifier = wl_registry_bind(registry, name, &ext_idle_notifier_v1_interface, 1);
}

static void global_remove(void *data, struct wl_registry *registry, uint32_t name)
{
    (void)data;
    (void)registry;
    (void)name;
}

static const struct wl_registry_listener registry_listener = {global, global_remove};

static void idled(void *data, struct ext_idle_notification_v1 *n)
{
    (void)data;
    (void)n;
    puts("idle");
    fflush(stdout);
}

static void resumed(void *data, struct ext_idle_notification_v1 *n)
{
    (void)data;
    (void)n;
    puts("resumed");
    fflush(stdout);
}

static const struct ext_idle_notification_v1_listener idle_listener = {idled, resumed};

int main(int argc, char **argv)
{
    char *end;
    long seconds;

    if (argc != 2) {
        fprintf(stderr, "usage: kaia-idle SECONDS\n");
        return 2;
    }
    errno = 0;
    seconds = strtol(argv[1], &end, 10);
    if (errno || *end || seconds < 1 || seconds > 4000000) {
        fprintf(stderr, "kaia-idle: SECONDS must be a whole number from 1 to 4000000\n");
        return 2;
    }

    struct wl_display *display = wl_display_connect(NULL);
    if (!display) {
        fprintf(stderr, "kaia-idle: no Wayland display to ask\n");
        return 1;
    }
    struct wl_registry *registry = wl_display_get_registry(display);
    wl_registry_add_listener(registry, &registry_listener, NULL);
    wl_display_roundtrip(display);
    if (!seat || !notifier) {
        fprintf(stderr, "kaia-idle: the compositor offers no %s\n",
                seat ? "ext-idle-notify-v1" : "seat");
        return 1;
    }

    /* Version 1's notification respects idle inhibitors: a playing video holds it off. */
    struct ext_idle_notification_v1 *n =
        ext_idle_notifier_v1_get_idle_notification(notifier, (uint32_t)(seconds * 1000), seat);
    ext_idle_notification_v1_add_listener(n, &idle_listener, NULL);

    while (wl_display_dispatch(display) != -1)
        ;
    fprintf(stderr, "kaia-idle: lost the compositor\n");
    return 1;
}
