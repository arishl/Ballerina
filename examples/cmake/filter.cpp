#include "filter.h"

unsigned scale(unsigned value) {
    return value * FILTER_SCALE;
}

void filter(unsigned *values, unsigned count) {
    for (unsigned i = 0; i < count; ++i) {
        values[i] = scale(values[i]);
    }
}
