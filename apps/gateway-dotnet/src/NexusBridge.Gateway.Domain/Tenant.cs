// ============================================================================
// NexusBridge Domain Entities — Multi-Tenant Architecture & Enterprise Identity
// ============================================================================
// Owner: SHIVAM ITCS · NexusBridge V3 / AuroraDesk V3
// ============================================================================

namespace NexusBridge.Gateway.Domain.Tenants;

public enum TenantStatus
{
    Active,
    Suspended,
    Provisioning
}

public class Tenant
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string Name { get; set; } = string.Empty;
    public string Domain { get; set; } = string.Empty;
    public TenantStatus Status { get; set; } = TenantStatus.Active;
    public string DefaultPersonaSlug { get; set; } = "dental-frontdesk";
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
}

public class PhoneNumber
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid TenantId { get; set; }
    public string Number { get; set; } = string.Empty; // E.164 format (+15551234567)
    public string PersonaSlug { get; set; } = string.Empty;
    public bool IsActive { get; set; } = true;
    public string Provider { get; set; } = "twilio";
}

public class ConnectorConfig
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid TenantId { get; set; }
    public string Type { get; set; } = "graph"; // graph | dataverse
    public string ClientId { get; set; } = string.Empty;
    public string TenantDirectoryId { get; set; } = string.Empty;
    public bool IsEnabled { get; set; } = true;
}
