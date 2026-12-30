#include "still.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

int main(void) {
    for (unsigned m = 0; m < MODE_COUNT; ++m) {
        struct film_still job = {0};
        struct film_menu menu = {m, (m+1)%MODE_COUNT, 1};
        uint8_t rgb[22], reference[22];
        for (unsigned i = 0; i < sizeof rgb; ++i) rgb[i] = (uint8_t)(i*11);
        memcpy(reference, rgb, sizeof rgb);
        struct film_rgb frame = {rgb+1, 19, 3, 2, 11, 1};
        assert(still_process(&job, &frame));
        assert(still_begin(&job, NULL));
        assert(!still_begin(&job, &menu));
        assert(still_begin(&job, &menu));
        assert(menu_key(&menu, MENU_OK) == ACCEPTED);
        assert((unsigned)job.plan.mode == (m==COLOR_BW ? NORMAL : m));
        assert(still_process(&job, &frame)); /* one byte short */
        frame.capacity = 20;
        frame.cpu_owned = 0;
        assert(still_process(&job, &frame));
        frame.cpu_owned = 1;
        frame.height = SIZE_MAX;
        assert(still_process(&job, &frame));
        frame.height = 2;
        frame.width = SIZE_MAX;
        assert(still_process(&job, &frame));
        frame.width = 3;
        frame.pitch = 8;
        assert(still_process(&job, &frame));
        frame.pitch = 11;
        assert(!memcmp(reference, rgb, sizeof rgb));
        assert(!film_row(&job.plan, reference+1, 3));
        assert(!film_row(&job.plan, reference+12, 3));
        assert(!still_process(&job, &frame));
        assert(job.state == STILL_STYLED);
        assert(still_process(&job, &frame));
        assert(still_begin(&job, &menu));
        assert(!memcmp(reference, rgb, sizeof rgb));
    }
    puts("RGB edit ownership, geometry, snapshot and replay tests passed");
    return 0;
}
