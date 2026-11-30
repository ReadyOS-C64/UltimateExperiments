#include "step.h"

#if defined(LOCAL_CALL)
#include "step.c"
#endif

int main(void)
{
    unsigned int state = 12345;
    unsigned int remaining = 5000;

    do {
#if defined(INLINE_STEP)
        state = state + state;
        if (state >= 16381)
            state -= 16381;
#else
        state = step(state);
#endif
    } while (--remaining != 0);

    /* The two bytes can also be read at the BASIC prompt after RUN. */
    *(volatile unsigned char *)0xc000 = (unsigned char)state;
    *(volatile unsigned char *)0xc001 = (unsigned char)(state >> 8);
    return 0;
}
