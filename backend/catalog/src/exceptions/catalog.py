class CatalogDeploymentNotFound(LookupError):
    pass


class CatalogRuntimeUnavailable(RuntimeError):
    pass


class TokenizationError(RuntimeError):
    pass
