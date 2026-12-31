#ifndef V9_ROLL_H
#define V9_ROLL_H
typedef struct {
    unsigned recipe;
    unsigned char frames, used, active, status;
    unsigned shots, mean;
} Roll;
enum { ROLL_EMPTY, ROLL_READY, ROLL_SAVING, ROLL_END, ROLL_CHECK };
extern unsigned remaining;
extern volatile Roll roll;
extern unsigned char roll_error;
void roll_trace(const char *, unsigned, unsigned);
void roll_menu_trace(void);
int roll_open(void);
int roll_load(unsigned recipe, unsigned frames);
int roll_mode(int on);
int roll_rewind(void);
void analog_feedback(void);
#endif
