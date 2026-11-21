// ============================================================================
// NexusBridge Gateway Application Interfaces
// ============================================================================
// Owner: SHIVAM ITCS · Clean Architecture contracts for Gateway operations
// ============================================================================

using NexusBridge.Gateway.Domain.Tenants;

namespace NexusBridge.Gateway.Application.Interfaces;

public interface ITenantRepository
{
    Task<Tenant?> GetByIdAsync(Guid id, CancellationToken ct = default);
    Task<PhoneNumber?> ResolvePhoneNumberAsync(string e164Number, CancellationToken ct = default);
    Task<IEnumerable<ConnectorConfig>> GetConnectorsAsync(Guid tenantId, CancellationToken ct = default);
}

public interface ICache
{
    Task<string?> GetAsync(string key, CancellationToken ct = default);
    Task SetAsync(string key, string value, TimeSpan? ttl = null, CancellationToken ct = default);
}

public interface IMessagingBus
{
    Task PublishEventAsync<T>(string topic, T message, CancellationToken ct = default);
}
