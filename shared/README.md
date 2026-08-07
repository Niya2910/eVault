# Shared

Shared libraries used across JusticeChain OS services.

## Modules

| Module | Status | Purpose |
|--------|--------|---------|
| `auth` | Placeholder | Authentication primitives |
| `config` | Implemented | Base/Dev/Prod configuration loaders |
| `constants` | Placeholder | Shared constants |
| `crypto` | Placeholder | Cryptographic utilities |
| `database` | Placeholder | DB connections & sessions |
| `dto` | Placeholder | Shared data transfer objects |
| `enums` | Placeholder | Shared enumerations |
| `errors` | Placeholder | Shared error types |
| `events` | Placeholder | Domain event contracts |
| `exceptions` | Placeholder | Shared exception hierarchy |
| `logging` | Implemented | Structured JSON logger |
| `middleware` | Placeholder | Reusable ASGI middleware |
| `models` | Placeholder | Shared domain models |
| `schemas` | Placeholder | Shared schemas |
| `security` | Placeholder | Security utilities |
| `telemetry` | Placeholder | Telemetry & tracing |
| `types` | Placeholder | Shared type definitions |
| `utils` | Placeholder | Generic utilities |
| `validators` | Placeholder | Validation utilities |

## Usage

```python
from shared.config import get_settings
from shared.logging import get_logger

settings = get_settings()
logger = get_logger(__name__)
```

Placeholder modules are package markers only; contents are defined in a later packet.