#include "ipipe.h"
#include "menu.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static void dump(const struct film_pipeline *p) {
    for (unsigned c = 0; c < 3; c++)
        for (unsigned i = 0; i < 3; i++) printf("%d ", p->matrix[c][i]);
    for (unsigned c = 0; c < 3; c++)
        for (unsigned i = 0; i < FILM_NODES; i++) printf("%u ", (unsigned)p->curve[c][i]);
    puts("");
}

static void compare_tables(struct film_plan plan, const struct film_pipeline *base,
                           unsigned shared) {
    uint16_t mix[9], tables[3*130], prior[3*130];
    struct film_pipeline expected;
    memcpy(mix, base->matrix, sizeof mix);
    for (unsigned c=0; c<3; c++) {
        memcpy(tables+130*c,base->curve[c],sizeof base->curve[c]);
        tables[130*c+129]=(uint16_t)(0xff00+c);
    }
    memcpy(prior,tables,sizeof tables);
    enum film_action action=film_capture(&plan,0,shared?1:3,base,&expected);
    assert(film_apply_tables(&plan,mix,tables,shared)==action);
    if (action!=FILM_SEPARATE_CURVES) {
        assert(!memcmp(mix,base->matrix,sizeof mix));
        assert(!memcmp(tables,prior,sizeof tables));
        return;
    }
    assert(!memcmp(mix,expected.matrix,sizeof mix));
    for (unsigned c=0; c<3; c++) {
        assert(!memcmp(tables+130*c,expected.curve[c],sizeof expected.curve[c]));
        assert(tables[130*c+129]==prior[130*c+129]);
    }
}

int main(int argc, char **argv) {
    struct film_pipeline base = {0}, out, snapshot;
    struct film_plan plan;
    struct film_menu menu;
    menu_init(&menu);
    for (unsigned c = 0; c < 3; ++c) {
        base.matrix[c][c] = 1024;
        for (unsigned i = 0; i < FILM_NODES; ++i)
            base.curve[c][i] = (uint16_t)((4095*i+64)/128);
    }
    snapshot = base;
    for (unsigned m = 0; m < MODE_COUNT; ++m) {
        if(m == RAW_JPEG) {
            assert(!film_select(&plan,RAW_JPEG));
        } else {
            assert(menu_key(&menu, MENU_ENTER) == REDRAW);
            for (unsigned k=0; k<COLOR_ROWS && menu.cursor!=m; ++k)
                assert(menu_key(&menu, MENU_DOWN) == REDRAW);
            assert(menu_plan(&menu, STILL, &plan) == 0);
            assert((unsigned)plan.mode == (m>ILTA ? m-1 : 0));
            assert(menu_key(&menu, MENU_OK) == ACCEPTED);
            assert(menu_plan(&menu, STILL, &plan) == 0);
        }
        assert((unsigned)plan.mode == m);
        assert(film_prepare(&plan, &base, &out) == 0);
        struct film_pipeline input = base, candidate;
        input.curve[1][0] = input.curve[2][0] = UINT16_MAX;
        compare_tables(plan,&input,1);
        compare_tables(plan,&input,0);
        compare_tables(plan,&base,0);
        memset(&candidate, 0x55, sizeof candidate);
        struct film_pipeline before = candidate;
        assert(film_capture(&plan, 1, 1, &input, &candidate) == FILM_ORIGINAL);
        assert(film_capture(&plan, 2, 1, &input, &candidate) == FILM_ORIGINAL);
        assert(film_capture(&plan, 0, 2, &input, &candidate) == FILM_INVALID);
        assert(memcmp(&before, &candidate, sizeof before) == 0);
        if (m < ILTA) {
            assert(film_capture(&plan, 0, 1, &input, &candidate) == FILM_ORIGINAL);
            assert(memcmp(&before, &candidate, sizeof before) == 0);
        } else {
            assert(film_capture(&plan, 0, 3, &input, &candidate) == FILM_INVALID);
            assert(memcmp(&before, &candidate, sizeof before) == 0);
            assert(film_capture(&plan, 0, 1, &input, &candidate) == FILM_SEPARATE_CURVES);
            assert(memcmp(&candidate, &out, sizeof out) == 0);
            assert(film_capture(&plan, 0, 3, &base, &candidate) == FILM_SEPARATE_CURVES);
            assert(memcmp(&candidate, &out, sizeof out) == 0);
        }
        assert(memcmp(&base, &snapshot, sizeof base) == 0);
        if (m < ILTA) assert(memcmp(&out, &base, sizeof base) == 0);
        for (unsigned c = 0; c < 3; ++c) {
            const int16_t *r = out.matrix[c];
            assert(r[0]+r[1]+r[2] == 1024);
            for (unsigned i = 1; i < FILM_NODES; i++)
                assert(out.curve[c][i-1] <= out.curve[c][i] && out.curve[c][i] <= 4095);
            if (m == HOPEA) {
                assert(memcmp(r, out.matrix[0], sizeof out.matrix[0]) == 0);
                assert(memcmp(out.curve[c], out.curve[0], sizeof out.curve[0]) == 0);
            }
        }
        if (argc == 2 && !strcmp(argv[1], "--dump")) dump(&out);
    }
    /* A noncommuting base with negative products and distinct channel curves. */
    base.matrix[0][1] = -101;
    base.matrix[1][2] = 77;
    base.curve[1][0] = 4095;
    assert(film_select(&plan, DIA) == 0);
    assert(film_prepare(&plan, &base, &out) == 0);
    for (unsigned i=ILTA; i<MODE_COUNT; i++) {
        struct film_plan test={i,0};
        compare_tables(test,&base,0);
        compare_tables(test,&base,1);
    }
    assert(out.matrix[0][1] == -258); /* floor(-1208*101/1024) - 138 */
    assert(out.matrix[0][2] == -57); /* floor(-138*77/1024) - 46 */
    assert(out.curve[1][0] == out.curve[1][128]);
    snapshot = out;
    assert(film_prepare(NULL, &base, &out) != 0);
    assert(film_prepare(&plan, NULL, &out) != 0);
    assert(film_prepare(&plan, &base, NULL) != 0);
    assert(film_prepare(&plan, &out, &out) != 0);
    assert(film_select(&plan,XTRA)==0);
    base.matrix[2][2] = INT16_MAX;
    compare_tables(plan,&base,0);
    assert(film_prepare(&plan, &base, &out) != 0);
    base.matrix[2][2] = INT16_MIN;
    assert(film_prepare(&plan, &base, &out) != 0);
    base.matrix[2][2] = 1024;
    base.curve[2][128] = 4096;
    compare_tables(plan,&base,0);
    assert(film_prepare(&plan, &base, &out) != 0);
    base.curve[2][128] = 4095;
    plan.mode = MODE_COUNT;
    assert(film_prepare(&plan, &base, &out) != 0);
    assert(memcmp(&snapshot, &out, sizeof out) == 0);
    if (argc == 1) printf("Pipeline tests passed, %zu bytes per settings block\n", sizeof out);
    return 0;
}
