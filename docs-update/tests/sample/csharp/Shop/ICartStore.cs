namespace Shop;

/// <summary>Persists carts.</summary>
public interface ICartStore
{
    /// <summary>Saves a cart.</summary>
    /// <param name="id">The cart identifier.</param>
    /// <param name="cancellationToken">Cancels the save.</param>
    Task SaveAsync(Guid id, CancellationToken cancellationToken);
}
