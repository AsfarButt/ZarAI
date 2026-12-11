"""Service boundary definitions. Implementations belong to Steps 02–04."""

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Generic, NewType, Protocol, TypeAlias, TypeVar

CropFormId = NewType('CropFormId', str)
DistrictId = NewType('DistrictId', str)
MarketId = NewType('MarketId', str)
LotId = NewType('LotId', str)
ScenarioId = NewType('ScenarioId', str)
SourceId = NewType('SourceId', str)
SeriesId = NewType('SeriesId', str)
EventId = NewType('EventId', str)
PlanId = NewType('PlanId', str)

JsonValue: TypeAlias = bool | int | str | float | list['JsonValue'] | dict[str, 'JsonValue'] | None
JsonObject: TypeAlias = dict[str, JsonValue]
T = TypeVar('T')


class DataClass(StrEnum):
    REAL = 'REAL'
    ESTIMATED = 'ESTIMATED'
    SIMULATED = 'SIMULATED'
    USER_REPORTED = 'USER_REPORTED'


class Status(StrEnum):
    OK = 'ok'
    NEEDS_INPUT = 'needs_input'
    UNSUPPORTED = 'unsupported'
    BLOCKED = 'blocked'
    ERROR = 'error'


class SupplyBasis(StrEnum):
    REGISTERED_COHORT = 'registered_cohort'
    OFFICIAL_REFERENCE = 'official_reference'
    NATIONAL_SIMULATION = 'national_simulation'


class ActionClass(StrEnum):
    READ = 'read'
    PROPOSAL = 'proposal'
    CONFIRMED_SIMULATION_WRITE = 'confirmed_simulation_write'
    EXPORT_LOCAL = 'export_local'


@dataclass(frozen=True)
class Provenance:
    source_id: SourceId
    data_class: DataClass
    as_of_or_period: str
    scope: str
    unit: str
    derivation: str | None = None
    input_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class ScenarioVersion:
    scenario_id: ScenarioId
    version: int


@dataclass(frozen=True)
class ToolResult(Generic[T]):
    status: Status
    input_version: str
    data: T | None = None
    sources: tuple[Provenance, ...] = ()
    assumptions: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    errors: tuple[str, ...] = ()
    scenario_version: ScenarioVersion | None = None


@dataclass(frozen=True)
class Confirmation:
    confirmation_id: EventId
    scenario_version: ScenarioVersion
    input_digest: str
    confirmed_at_utc: datetime


@dataclass(frozen=True)
class FarmerDraft:
    crop_id: CropFormId | None = None
    district_id: DistrictId | None = None
    season: str | None = None
    period: str | None = None
    acres: Decimal | None = None
    reported_harvest_kg: Decimal | None = None
    ambiguities: tuple[str, ...] = ()
    confirmed_fields: tuple[str, ...] = ()


@dataclass(frozen=True)
class YieldEstimate:
    estimated_kg: Decimal
    yield_kg_per_acre: Decimal
    reference_id: str
    scope: str
    period: str
    uncertainty_note: str


@dataclass(frozen=True)
class Review:
    outcome: str
    flags: tuple[str, ...]
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class MarketQuote:
    crop_id: CropFormId
    market_id: MarketId
    grade: str
    quote_basis: str
    as_of: date
    price_pkr_per_kg: Decimal
    observation_id: str
    stale: bool


@dataclass(frozen=True)
class ForecastRequest:
    series_id: SeriesId
    as_of: date
    horizon: int
    period_unit: str


@dataclass(frozen=True)
class PriceForecast:
    series_id: SeriesId
    model_id: str
    origin: date
    target: date
    price_pkr_per_kg: Decimal
    evaluated_interval: tuple[Decimal, Decimal] | None = None


@dataclass(frozen=True)
class SaleOption:
    quote: MarketQuote
    accepted_kg: Decimal
    acting_as: str
    transport_available: bool
    transport_pkr: Decimal
    other_cost_pkr: Decimal
    commission_rate: Decimal
    commission_base: str
    quality_deduction_pkr: Decimal
    payment_due_on: date


@dataclass(frozen=True)
class OptionResult:
    observation_id: str
    feasible: bool
    comparable_kg: Decimal | None
    net_pkr: Decimal | None
    reasons: tuple[str, ...] = ()


@dataclass(frozen=True)
class SaleComparison:
    options: tuple[OptionResult, ...]
    preferred_observation_id: str | None
    equivalent_pkr_per_kg: Decimal | None


@dataclass(frozen=True)
class SaleRequest:
    sale_id: EventId
    lot_id: LotId
    accepted_kg: Decimal
    unit_price_pkr_per_kg: Decimal
    buyer_category: str
    payment_due_on: date
    terms: JsonObject = field(default_factory=dict)


@dataclass(frozen=True)
class SaleReceipt:
    sale_id: EventId
    lot_id: LotId
    inventory_event_id: EventId
    sold_kg: Decimal
    remaining_kg: Decimal
    paid_or_due_minor_pkr: int


@dataclass(frozen=True)
class AnnualScope:
    version: ScenarioVersion
    supply_basis: SupplyBasis
    start: date
    end: date


@dataclass(frozen=True)
class AnnualBalance:
    scope: AnnualScope
    crop_id: CropFormId
    current_supply_t: Decimal
    domestic_requirement_t: Decimal
    protected_reserve_t: Decimal
    safe_export_t: Decimal
    import_need_t: Decimal


@dataclass(frozen=True)
class TradeFlow:
    offer_id: str
    crop_id: CropFormId
    direction: str
    tonnes: Decimal


@dataclass(frozen=True)
class TradePlan:
    plan_id: PlanId
    scope: AnnualScope
    solver_status: str
    proposed: tuple[TradeFlow, ...]
    unmet_by_form_t: dict[CropFormId, Decimal]
    import_financing_minor_pkr: int
    import_fx_minor_usd: int
    validation: Review


@dataclass(frozen=True)
class SubsidyAllocation:
    arrival_event_id: EventId
    distribution_event_id: EventId | None
    eligible_kg: Decimal
    allocated_kg: Decimal
    subsidy_pkr_per_kg: Decimal
    effective_landed_pkr_per_kg: Decimal
    available_after_minor_pkr: int


class FarmerTools(Protocol):
    def parse_farmer_input(self, text: str, expected_slot: str, catalogue_version: str) -> ToolResult[FarmerDraft]: ...
    def validate_farmer_input(self, draft: FarmerDraft, catalogue_version: str) -> ToolResult[FarmerDraft]: ...
    def estimate_crop_yield(self, crop: CropFormId, district: DistrictId, season: str,
                            period: str, acres: Decimal) -> ToolResult[YieldEstimate]: ...
    def check_crop_registration(self, lot: LotId, reference_id: str | None,
                                scenario: ScenarioVersion) -> ToolResult[Review]: ...
    def get_market_prices(self, crop: CropFormId, market: MarketId, as_of: date,
                          grade: str, quote_basis: str) -> ToolResult[tuple[MarketQuote, ...]]: ...
    def forecast_market_price(self, request: ForecastRequest) -> ToolResult[PriceForecast]: ...
    def compare_sale_options(self, lot: LotId, confirmed_kg: Decimal,
                             options: tuple[SaleOption, ...], scenario: ScenarioVersion) -> ToolResult[SaleComparison]: ...
    def assess_buyer_offer(self, comparison: SaleComparison, constraints: JsonObject) -> ToolResult[SaleComparison]: ...
    def generate_counteroffer(self, comparison: SaleComparison, constraints: JsonObject) -> ToolResult[Decimal]: ...
    def record_sale(self, sale: SaleRequest, confirmation: Confirmation) -> ToolResult[SaleReceipt]: ...
    def generate_urdu_report(self, validated: ToolResult[SaleComparison | SaleReceipt]) -> ToolResult[str]: ...


class PolicyTools(Protocol):
    def aggregate_crop_balance(self, scope: AnnualScope) -> ToolResult[tuple[AnnualBalance, ...]]: ...
    def optimize_trade_plan(self, scope: AnnualScope, offer_ids: tuple[str, ...]) -> ToolResult[TradePlan]: ...
    def validate_policy_plan(self, original_inputs_digest: str, plan: TradePlan) -> ToolResult[Review]: ...
    def allocate_subsidy(self, scope: AnnualScope, arrival: EventId,
                         target_kg: Decimal, ceilings: JsonObject) -> ToolResult[SubsidyAllocation]: ...
    def record_distribution(self, allocation: EventId, delivered_kg: Decimal,
                            confirmation: Confirmation) -> ToolResult[SubsidyAllocation]: ...
    def export_policy_report(self, validated: ToolResult[TradePlan]) -> ToolResult[str]: ...
