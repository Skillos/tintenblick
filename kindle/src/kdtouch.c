/*
 * kdtouch – liest Berührungen vom Kindle-Touchscreen und gibt pro Tipp eine Zeile aus:
 *     tap <x> <y>        (x, y normiert auf 0..1000, Hochformat)
 *     swipe left|right
 *
 * Optionen:  -s  X/Y tauschen   -x  X spiegeln   -y  Y spiegeln   -v  Rohdaten auf stderr
 *            -d /dev/input/eventN  Gerät fest vorgeben (sonst automatisch gesucht)
 *
 * Statisch für ARMv7 gebaut (siehe build.sh), keine Abhängigkeiten auf dem Kindle.
 */
#include <fcntl.h>
#include <linux/input.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>

/* Kernel-Layout von struct input_event auf 32-Bit-ARM (unabhängig von der time_t-Größe der libc) */
struct kev {
    uint32_t sec, usec;
    uint16_t type, code;
    int32_t value;
};

#define BITS_PER_LONG (sizeof(long) * 8)
#define NLONGS(x) (((x) + BITS_PER_LONG - 1) / BITS_PER_LONG)
static int test_bit(int bit, const unsigned long *arr) {
    return (arr[bit / BITS_PER_LONG] >> (bit % BITS_PER_LONG)) & 1;
}

static int open_touch(const char *forced, int *xcode, int *ycode) {
    char path[32];
    for (int i = forced ? -1 : 0; i < 16; i++) {
        const char *p = path;
        if (forced) p = forced; else snprintf(path, sizeof path, "/dev/input/event%d", i);
        int fd = open(p, O_RDONLY);
        if (fd < 0) { if (forced) return -1; continue; }
        unsigned long absbits[NLONGS(ABS_CNT)];
        memset(absbits, 0, sizeof absbits);
        if (ioctl(fd, EVIOCGBIT(EV_ABS, sizeof absbits), absbits) >= 0) {
            if (test_bit(ABS_MT_POSITION_X, absbits)) { *xcode = ABS_MT_POSITION_X; *ycode = ABS_MT_POSITION_Y; return fd; }
            if (test_bit(ABS_X, absbits)) { *xcode = ABS_X; *ycode = ABS_Y; return fd; }
        }
        close(fd);
        if (forced) return -1;
    }
    return -1;
}

static long now_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec * 1000L + ts.tv_nsec / 1000000L;
}

int main(int argc, char **argv) {
    int swap = 0, flipx = 0, flipy = 0, verbose = 0;
    const char *dev = NULL;
    for (int i = 1; i < argc; i++) {
        if (!strcmp(argv[i], "-s")) swap = 1;
        else if (!strcmp(argv[i], "-x")) flipx = 1;
        else if (!strcmp(argv[i], "-y")) flipy = 1;
        else if (!strcmp(argv[i], "-v")) verbose = 1;
        else if (!strcmp(argv[i], "-d") && i + 1 < argc) dev = argv[++i];
    }
    int xc, yc;
    int fd = open_touch(dev, &xc, &yc);
    if (fd < 0) { fprintf(stderr, "kdtouch: kein Touchscreen gefunden\n"); return 1; }

    struct input_absinfo ax, ay;
    if (ioctl(fd, EVIOCGABS(xc), &ax) < 0 || ioctl(fd, EVIOCGABS(yc), &ay) < 0) {
        fprintf(stderr, "kdtouch: Achsen nicht lesbar\n");
        return 1;
    }
    if (verbose) fprintf(stderr, "kdtouch: x %d..%d  y %d..%d\n", ax.minimum, ax.maximum, ay.minimum, ay.maximum);

    int x = -1, y = -1, sx = -1, sy = -1, down = 0;
    long last_emit = 0;
    struct kev ev;
    setvbuf(stdout, NULL, _IOLBF, 0);

    while (read(fd, &ev, sizeof ev) == (ssize_t)sizeof ev) {
        if (verbose) fprintf(stderr, "type %u code %u value %d\n", ev.type, ev.code, ev.value);
        int up = 0;
        if (ev.type == EV_ABS) {
            if (ev.code == xc) { x = ev.value; if (down && sx < 0) sx = x; }
            else if (ev.code == yc) { y = ev.value; if (down && sy < 0) sy = y; }
            else if (ev.code == ABS_MT_TRACKING_ID) {
                if (ev.value >= 0) { down = 1; sx = sy = -1; } else if (down) up = 1;
            }
        } else if (ev.type == EV_KEY && ev.code == BTN_TOUCH) {
            if (ev.value) { if (!down) { down = 1; sx = sy = -1; } } else if (down) up = 1;
        }
        if (!up) continue;
        down = 0;
        if (x < 0 || y < 0) continue;
        long t = now_ms();
        if (t - last_emit < 350) continue; /* Prellen unterdrücken */
        last_emit = t;

        int rx = ax.maximum > ax.minimum ? (int)((long)(x - ax.minimum) * 1000 / (ax.maximum - ax.minimum)) : 0;
        int ry = ay.maximum > ay.minimum ? (int)((long)(y - ay.minimum) * 1000 / (ay.maximum - ay.minimum)) : 0;
        int rsx = sx < 0 ? rx : (int)((long)(sx - ax.minimum) * 1000 / (ax.maximum - ax.minimum));
        int rsy = sy < 0 ? ry : (int)((long)(sy - ay.minimum) * 1000 / (ay.maximum - ay.minimum));
        if (swap) { int a = rx; rx = ry; ry = a; a = rsx; rsx = rsy; rsy = a; }
        if (flipx) { rx = 1000 - rx; rsx = 1000 - rsx; }
        if (flipy) { ry = 1000 - ry; rsy = 1000 - rsy; }

        int dx = rx - rsx;
        if (dx > 250) printf("swipe right\n");
        else if (dx < -250) printf("swipe left\n");
        else printf("tap %d %d\n", rx, ry);
    }
    return 0;
}
