/**
 * A FIFO queue.
 */
export class Queue {
  #items = [];

  /**
   * Add an item.
   * @param {string} item - The item.
   * @returns {number} The new length.
   */
  push(item) {
    return this.#items.push(item);
  }
}
