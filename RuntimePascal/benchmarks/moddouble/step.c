#include "step.h"

#if defined(LOCAL_CALL)
static
#endif
KEEP_CALL unsigned int step(unsigned int value)
{
    unsigned int doubled = value + value;

    if (doubled >= 16381)
        doubled -= 16381;
    return doubled;
}
