"""Market-level endpoints. Save as backend/routes/market.py, then register in
main.py next to the other routers:

    from routes import scanner, analysis, watchlist, journal, market
    ...
    app.include_router(market.router, prefix="/api/market", tags=["Market"])
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import get_db
from market_regime import get_market_regime

router = APIRouter()


@router.get("/regime")
def market_regime(refresh: bool = False, db: Session = Depends(get_db)):
    """Today's market regime (BULL / BEAR / CAUTION) from SPY vs its 200-day SMA.

    ?refresh=true forces a recompute instead of serving today's cache.
    """
    return get_market_regime(db, force=refresh)
