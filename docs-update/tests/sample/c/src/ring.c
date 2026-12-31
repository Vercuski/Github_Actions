/**
 * @file ring.c
 * @brief Ring buffer implementation.
 */
#include "ring.h"

int ring_push(ring_t *r, int value) {
    if (!r) return -1;
    r->items[r->head] = value;
    r->head = (r->head + 1) % RING_MAX;
    return 0;
}
