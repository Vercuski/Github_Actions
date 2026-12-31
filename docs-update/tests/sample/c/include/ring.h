/**
 * @file ring.h
 * @brief Fixed-size ring buffer.
 */
#ifndef RING_H
#define RING_H

/** Maximum number of elements. */
#define RING_MAX 16 // power of two

/** A ring buffer of integers. */
typedef struct ring {
    int items[RING_MAX]; /**< Stored values. */
    int head;            /**< Next write position. */
} ring_t;

/**
 * Push a value.
 * @param r The ring to write to.
 * @param value The value to store.
 * @return 0 on success, -1 when @p r is NULL.
 */
int ring_push(ring_t *r, int value);

#endif
