class CatalogDeploymentNotFound(LookupError):
    pass


class CatalogDeploymentAmbiguous(LookupError):
    pass


class CatalogRuntimeUnavailable(RuntimeError):
    pass


class TokenizationError(RuntimeError):
    pass
