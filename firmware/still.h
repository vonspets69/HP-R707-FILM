#ifndef R707_STILL_H
#define R707_STILL_H
#include "menu.h"

/* One job per isolated, unstyled edit buffer. Serialize calls externally. */
enum still_state { STILL_EMPTY, STILL_READY, STILL_BUSY, STILL_STYLED, STILL_FAILED };
struct film_still {
    enum still_state state;
    struct film_plan plan;
};
struct film_rgb {
    uint8_t *rgb;
    size_t capacity, width, height, pitch;
    unsigned cpu_owned;
};

int still_begin(struct film_still *job, const struct film_menu *menu);
int still_process(struct film_still *job, const struct film_rgb *frame);
#endif
