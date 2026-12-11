"""Allowlisted tool dispatch with observed results and explicit write confirmation."""

from core.contracts import Status, ToolResult
from services.valuation import compare_sale_options, generate_counteroffer, input_digest


class FarmerAgent:
    def __init__(self):
        self.trace = []
        self.last_valuation = None

    def compare(self, offers, as_of, *, provisional=False):
        result = compare_sale_options(offers, as_of, provisional=provisional)
        self.trace.append({'tool': 'compare_sale_options', 'status': str(result.status),
                           'input_version': result.input_version, 'data': result.data,
                           'errors': list(result.errors)})
        self.last_valuation = result
        self.trace = self.trace[-12:]
        return result

    def counteroffer(self):
        if self.last_valuation is None:
            return ToolResult(Status.NEEDS_INPUT, 'step02', errors=('Compare confirmed offers first.',))
        result = generate_counteroffer(self.last_valuation)
        self.trace.append({'tool': 'generate_counteroffer', 'status': str(result.status), 'data': result.data})
        return result

    def record_sale(self, payload, confirmed_digest, *, db):
        from services.croptrace import record_sale

        digest = input_digest(payload)
        if confirmed_digest != digest:
            return ToolResult(Status.BLOCKED, digest, errors=('Sale inputs changed. Confirm the new terms.',))
        result = record_sale(**payload, confirmed=True, db=db)
        self.trace.append({'tool': 'record_sale', 'status': str(result.status),
                           'input_version': result.input_version, 'data': result.data, 'errors': list(result.errors)})
        return result


class VerificationAgent:
    def check(self, scenario_id, lot_id, *, db):
        from services.croptrace import get_lot

        result = get_lot(scenario_id, lot_id, db=db)
        return {'tool': 'get_lot', 'result': result, 'next_action': 'explicit_simulated_officer_review'}


class MarketAgent:
    def lookup(self, crop_id, market_id, as_of, grade, quote_basis, *, db):
        from models.market import get_market_prices

        return get_market_prices(crop_id, market_id, as_of, grade, quote_basis, db=db)

    def forecast(self, series_id, as_of, *, db):
        from models.market import forecast_market_price

        return forecast_market_price(series_id, as_of, db=db)
