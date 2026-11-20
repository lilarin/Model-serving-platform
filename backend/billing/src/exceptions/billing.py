class BillingError(Exception):
    pass


class ReservationConflict(BillingError):
    pass


class WalletNotFound(BillingError):
    pass


class ReservationNotFound(BillingError):
    pass


class UsageExceedsReservation(BillingError):
    pass
