namespace Shop;

/// <summary>A shopping cart. See <see cref="ICartStore"/>.</summary>
/// <typeparam name="TItem">The item type.</typeparam>
public class Cart<TItem> where TItem : notnull
{
    private readonly List<TItem> _items = [];

    /// <summary>Adds an item.</summary>
    /// <param name="item">The item to add.</param>
    /// <returns>The number of items in the cart.</returns>
    public int Add(TItem item)
    {
        _items.Add(item);
        return _items.Count;
    }
}
