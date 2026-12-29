from dataclasses import dataclass

@dataclass(frozen=True)
class Config:
    seed: int = 2027
    skus: int = 60
    sites: int = 3
    days: int = 365
    training_days: int = 84
    review_days: int = 7
    replications: int = 8
    holding_rate: float = 0.18  # illustrative annual cost of capital and storage
    stockout_penalty: float = 3.0  # illustrative BRL per newly delayed unit
    setup_cost: float = 30.0  # illustrative BRL per purchase order

    def __post_init__(self):
        if self.days <= self.training_days or self.training_days < 28:
            raise ValueError('Need at least 28 calibration days and a non-empty holdout.')
        if min(self.skus, self.sites, self.review_days, self.replications) < 1:
            raise ValueError('SKU, site, review period and replication counts must be positive.')
