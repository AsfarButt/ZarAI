"""Bounded five-agent coordinator over the existing authoritative service contracts."""
from dataclasses import asdict,is_dataclass
from datetime import datetime,timezone
import inspect
from time import perf_counter
from uuid import uuid4
from core.contracts import Status,ToolResult
from services.valuation import input_digest
from storage.database import DEFAULT_DB


def canonical(value):
    if is_dataclass(value):return canonical(asdict(value))
    if isinstance(value,dict):return {key:canonical(item) for key,item in value.items()}
    if isinstance(value,(list,tuple)):return [canonical(item) for item in value]
    return value


class MasterOrchestrator:
    states=('draft','needs_input','ready','running','review','blocked','confirmed','committed','stale','error')
    def __init__(self):
        from agents.farmer import FarmerAgent,VerificationAgent,MarketAgent
        from agents.government import TradeAgent,StabilizationAgent
        from services import croptrace,trade_execution,distribution,policy_reports
        from services.farmer_input import validate_farmer_input
        self.agents=dict(farmer=FarmerAgent(),verification=VerificationAgent(),market=MarketAgent(),
                         trade=TradeAgent(),stabilization=StabilizationAgent())
        self.registry={
            ('farmer','compare'):(self.agents['farmer'].compare,'proposal'),
            ('farmer','counteroffer'):(self.agents['farmer'].counteroffer,'read'),
            ('farmer','record_sale'):(croptrace.record_sale,'confirmed_simulation_write'),
            ('verification','validate'):(validate_farmer_input,'read'),
            ('verification','check'):(croptrace.get_lot,'read'),
            ('verification','register'):(croptrace.register_lot,'confirmed_simulation_write'),
            ('verification','review'):(croptrace.review_lot,'confirmed_simulation_write'),
            ('verification','correct'):(croptrace.correct_harvest,'confirmed_simulation_write'),
            ('market','lookup'):(self.agents['market'].lookup,'read'),
            ('market','forecast'):(self.agents['market'].forecast,'read'),
            ('trade','propose'):(self.agents['trade'].propose,'proposal'),
            ('trade','approve'):(trade_execution.approve_simulated_plan,'confirmed_simulation_write'),
            ('trade','event'):(trade_execution.record_trade_event,'confirmed_simulation_write'),
            ('stabilization','fund'):(trade_execution.get_fund_balance,'read'),
            ('stabilization','reconcile'):(distribution.reconcile_distribution,'read'),
            ('stabilization','allocate'):(distribution.confirm_subsidy_allocation,'confirmed_simulation_write'),
            ('stabilization','deliver'):(distribution.record_distribution,'confirmed_simulation_write'),
            ('stabilization','cancel'):(distribution.cancel_allocation,'confirmed_simulation_write'),
            ('stabilization','report'):(policy_reports.export_policy_report,'export_local'),
        }
        self.trace=[];self.state='draft';self.calls=0;self.input_version=None

    def begin(self,context):
        version=input_digest(canonical(context))
        self.state='stale' if self.input_version and self.input_version!=version else 'draft'
        self.input_version=version;self.calls=0
        return version

    def dispatch(self,agent,operation,args,*,confirmed_digest=None,db=DEFAULT_DB):
        started=perf_counter();key=(agent,operation);trace_id='TRACE_'+uuid4().hex
        action='read';version='invalid';self.state='ready'
        try:
            if not isinstance(args,dict):raise TypeError('Named structured arguments required')
            version=input_digest(canonical(args))
            if key not in self.registry:
                result=ToolResult(Status.UNSUPPORTED,version,errors=('Operation is outside the tool allowlist.',))
            elif self.calls>=12:
                result=ToolResult(Status.BLOCKED,version,errors=('Decision tool limit reached; start a new decision.',))
            else:
                function,action=self.registry[key]
                if any(name in args for name in ('db','confirmed')):
                    raise TypeError('Database and confirmation are controlled by the coordinator')
                if action=='confirmed_simulation_write' and confirmed_digest!=version:
                    self.state='stale' if confirmed_digest else 'blocked'
                    result=ToolResult(Status.BLOCKED,version,errors=('Confirm the unchanged current action and values.',))
                else:
                    kwargs=dict(args);signature=inspect.signature(function)
                    if 'db' in signature.parameters:kwargs['db']=db
                    if action=='confirmed_simulation_write':kwargs['confirmed']=True;self.state='confirmed'
                    signature.bind(**kwargs)
                    self.state='running';self.calls+=1
                    result=function(**kwargs)
                    if not isinstance(result,ToolResult):raise TypeError('Tool returned an invalid response envelope')
        except TypeError:
            result=ToolResult(Status.NEEDS_INPUT,version,errors=('Missing or incompatible tool arguments; correct the fields.',))
        except (ValueError,KeyError):
            result=ToolResult(Status.BLOCKED,version,errors=('Invalid input or unavailable scenario; review the selected values.',))
        except Exception:
            result=ToolResult(Status.ERROR,version,errors=('Local tool failed safely. Review inputs or retry this read manually.',))
        if result.status==Status.OK:self.state='committed' if action=='confirmed_simulation_write' else 'review'
        elif self.state!='stale':self.state={'needs_input':'needs_input','error':'error'}.get(str(result.status),'blocked')
        self.trace.append(dict(trace_id=trace_id,agent=agent,tool=operation,action_class=action,
            at_utc=datetime.now(timezone.utc).isoformat(),runtime_ms=round((perf_counter()-started)*1000,3),
            status=str(result.status),input_version=version,scenario_id=args.get('scenario_id') if isinstance(args,dict) else None,
            result_version=result.input_version,source_ids=[str(getattr(source,'source_id',source)) for source in result.sources],errors=list(result.errors)))
        self.trace=self.trace[-12:]
        return result
