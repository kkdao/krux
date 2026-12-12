// Compiles bitcoin-core's secp256k1.c as it is.
//
// The library is one file that includes the rest, and it declares helpers
// it then leaves out for this field size, so that one warning is off for
// this file alone.
#pragma GCC diagnostic ignored "-Wunused-function"
#include "src/secp256k1.c"
