#include "still.h"

int still_begin(struct film_still *job, const struct film_menu *menu) {
    if (!job || job->state != STILL_EMPTY || menu_plan(menu, STILL, &job->plan))
        return -1;
    job->state = STILL_READY;
    return 0;
}

int still_process(struct film_still *job, const struct film_rgb *frame) {
    if (!job || job->state != STILL_READY || !frame || !frame->rgb ||
        frame->cpu_owned != 1 || !frame->height || !frame->width ||
        frame->width > SIZE_MAX / 3 || (unsigned)job->plan.mode >= MODE_COUNT)
        return -1;
    size_t active = frame->width * 3;
    if (frame->pitch < active || frame->capacity < active ||
        (frame->height > 1 && frame->height - 1 > (frame->capacity - active) / frame->pitch))
        return -1;
    job->state = STILL_BUSY;
    if (job->plan.mode >= ILTA) {
        for (size_t y = 0; y < frame->height; ++y) {
            if (film_row(&job->plan, frame->rgb + y * frame->pitch, frame->width)) {
                job->state = STILL_FAILED;
                return -1;
            }
        }
    }
    job->state = STILL_STYLED;
    return 0;
}
