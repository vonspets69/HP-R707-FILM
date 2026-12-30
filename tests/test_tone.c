/* Include the module for a white-box test of its internal arithmetic. */
#include "../firmware/film.c"
#include <assert.h>
#include <stdio.h>
int main(void) {
    unsigned checks = 0;
    for (size_t p=0; p<sizeof palettes/sizeof palettes[0]; p++) {
        for (unsigned c=0;c<3;c++) {
            const uint8_t *v=palettes[p].curve[c];
            for (int i=0;i<6;i++) {
                assert(v[i+1]>=v[i]);
                int width=knots[i+1]-knots[i];
                for(int x=knots[i];x<=knots[i+1];x++) {
                    int expected=v[i]+((x-knots[i])*(v[i+1]-v[i])+width/2)/width;
                    assert(tone(v,x)==expected);
                    checks++;
                }
            }
        }
    }
    printf("%u tone checks passed\n", checks);
    return 0;
}
