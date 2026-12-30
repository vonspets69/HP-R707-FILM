#include "film.h"
#include <assert.h>
#include <stdio.h>
int main(void) {
    struct film_plan p;
    assert(film_select(&p, MODE_COUNT) == -1);
    assert(film_select(NULL, NORMAL) == -1);
    for (unsigned mode=0; mode<MODE_COUNT; ++mode) {
        assert(film_select(&p,mode)==0);
        assert(p.keep_raw == (mode==RAW_JPEG));
        assert(film_row(&p,NULL,1)==-1);
        assert(film_row(&p,NULL,0)==0);
        for (int r=0;r<=255;r+=17) for (int g=0;g<=255;g+=17)
        for (int b=0;b<=255;b+=17) {
            uint8_t v[3] = {r,g,b};
            assert(film_row(&p,v,1)==0);
            if(mode<ILTA) assert(v[0]==r && v[1]==g && v[2]==b);
            if(mode==HOPEA) assert(v[0]==v[1] && v[1]==v[2]);
            printf("%u %u %u\n",(unsigned)v[0],(unsigned)v[1],(unsigned)v[2]);
        }
    }
    return 0;
}
