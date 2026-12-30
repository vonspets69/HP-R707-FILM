#include "uyvy.h"

/* Fixed point BT.601, scale 16384. Round only once for shared chroma. */
static uint8_t quantize(int32_t v, int lo, int hi, unsigned shift) {
    if (v <= 0) return (uint8_t)lo;
    int32_t n = (v + (1 << (shift - 1))) >> shift;
    return (uint8_t)(n < lo ? lo : n > hi ? hi : n);
}

static void pair(const struct film_plan *plan, uint8_t *p, int video) {
    int32_t u = p[0]-128, v = p[2]-128;
    int32_t dr = (video ? 26149 : 22970)*v;
    int32_t dg = (video ? -6419 : -5638)*u - (video ? 13320 : 11700)*v;
    int32_t db = (video ? 33050 : 29032)*u;
    uint8_t rgb[6];
    for (unsigned i=0; i<2; ++i) {
        int32_t y = video ? 19077*(p[2*i+1]-16) : 16384*p[2*i+1];
        rgb[3*i] = quantize(y+dr,0,255,14);
        rgb[3*i+1] = quantize(y+dg,0,255,14);
        rgb[3*i+2] = quantize(y+db,0,255,14);
    }
    film_row(plan,rgb,2);
    for (unsigned i=0; i<2; ++i) {
        int32_t r=rgb[i*3], g=rgb[i*3+1], b=rgb[i*3+2];
        int32_t y = video ? 262144+4207*r+8260*g+1604*b
                          : 4899*r+9617*g+1868*b;
        p[2*i+1] = quantize(y,video?16:0,video?235:255,14);
    }
    int32_t r=rgb[0]+rgb[3], g=rgb[1]+rgb[4], b=rgb[2]+rgb[5];
    int32_t cb = video ? -2428*r-4768*g+7196*b : -2765*r-5427*g+8192*b;
    int32_t cr = video ? 7196*r-6026*g-1170*b : 8192*r-6860*g-1332*b;
    p[0] = quantize((128<<15)+cb,video?16:0,video?240:255,15);
    p[2] = quantize((128<<15)+cr,video?16:0,video?240:255,15);
}

int film_uyvy(const struct film_plan *plan, uint8_t *frame, size_t capacity,
              size_t width, size_t height, size_t pitch, enum film_range range) {
    if (!plan || (unsigned)plan->mode >= MODE_COUNT || !frame ||
        (range != FILM_FULL && range != FILM_VIDEO) ||
        !width || width%2 || width>SIZE_MAX/2 || !height) return -1;
    size_t bytes = width*2;
    if (pitch < bytes || capacity < bytes ||
        height-1 > (capacity-bytes)/pitch) return -1;
    if (plan->mode==NORMAL || plan->mode==RAW_JPEG) return 0;
    for (size_t y=0;y<height;++y)
        for (size_t x=0;x<bytes;x+=4) pair(plan,frame+y*pitch+x,range==FILM_VIDEO);
    return 0;
}
