
# INVERSIO

Обращение логических схем: по схеме F: Bⁿ → Bᵐ строим обратную G: Bᵐ → Bⁿ такую, что G(F(X)) = X.

## Архитектура

### Слои

- **core/** — чистое ядро (boolean, circuit, synthesis). Не импортирует services, db, fastapi.
- **services/** — бизнес-логика, использует core.
- **routers/** — HTTP-слой FastAPI.
