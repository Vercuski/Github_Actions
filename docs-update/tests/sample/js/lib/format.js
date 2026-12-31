/**
 * Format a price.
 * @param {number} cents - Price in cents.
 * @returns {string} The formatted price.
 */
export function formatPrice(cents) {
  return `$${(cents / 100).toFixed(2)} // not a comment`;
}
