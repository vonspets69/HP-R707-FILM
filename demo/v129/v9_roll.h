#ifndef V9_ROLL_H
#define V9_ROLL_H
typedef struct {unsigned recipe; signed char fx[8]; unsigned short name[16]; unsigned check;} Film;
extern Film film;
extern unsigned char opt[8];
int load_card(unsigned);
typedef struct {
    unsigned recipe;
    unsigned char frames, used, active, status;
    unsigned shots, mean;
} Roll;
enum { ROLL_EMPTY, ROLL_READY, ROLL_SAVING, ROLL_END, ROLL_CHECK };
extern unsigned remaining;
extern volatile Roll roll;
extern unsigned char roll_error;


int roll_open(void);
int roll_load(unsigned recipe, unsigned frames);
int roll_mode(int on);

void analog_feedback(void);
#endif

void plot_hist(void*);

int busy129(void);
void glass129(void*);
