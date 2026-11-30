#if defined(__OSCAR64C__)
#define KEEP_CALL __noinline
#else
#define KEEP_CALL
#endif

#if defined(LOCAL_CALL)
static KEEP_CALL unsigned int step(unsigned int value);
#elif !defined(INLINE_STEP)
KEEP_CALL unsigned int step(unsigned int value);
#endif
