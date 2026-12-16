"""refaudit - a-priori reference representability audit."""
from .core import AuditConfig, audit, normalise, summarise  # noqa: F401
from .thresholds import BANDS, THRESHOLDS  # noqa: F401
from .conformal import (  # noqa: F401
    empirical_coverage,
    exact_conformal_quantile,
    interpolated_quantile,
)

__version__ = "1.1.0"
