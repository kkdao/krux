// Compiles uhashlib's sha2.c as it is.
//
// sha2.h gives its digest arguments a length and sha2.c does not. Both
// mean the same to the compiler, and current GCC only objects to the
// spelling, so that one warning is off for this file alone.
#pragma GCC diagnostic ignored "-Warray-parameter"
#include "sha2.c"
