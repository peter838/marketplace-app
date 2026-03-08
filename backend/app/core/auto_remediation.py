"""
Automated Remediation System
Self-healing capabilities for common issues
"""
import asyncio
from typing import Dict, List, Optional, Callable, Any
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum

from app.core.logging import get_logger
from app.core.alerting import get_alerting, AlertSeverity

logger = get_logger(__name__)


class RemediationAction(Enum):
    """Types of remediation actions"""
    SCALE_UP = "scale_up"
    CLEAR_CACHE = "clear_cache"
    RESTART_WORKER = "restart_worker"
    FAILOVER_DB = "failover_db"
    BLOCK_IP = "block_ip"
    ENABLE_CIRCUIT_BREAKER = "enable_circuit_breaker"
    THROTTLE_TRAFFIC = "throttle_traffic"
    NOTIFY_TEAM = "notify_team"


@dataclass
class RemediationRule:
    """Rule for automated remediation"""
    name: str
    alert_pattern: str  # Regex to match alert names
    action: RemediationAction
    parameters: Dict[str, Any]
    enabled: bool = True
    max_executions_per_hour: int = 3
    requires_approval: bool = False


@dataclass
class RemediationExecution:
    """Record of a remediation execution"""
    id: str
    rule_name: str
    action: RemediationAction
    triggered_by: str
    timestamp: datetime
    status: str  # pending, executing, completed, failed
    result: Optional[str] = None
    approved_by: Optional[str] = None


class AutomatedRemediation:
    """
    Self-healing system with automated responses
    
    Auto-Remediation Actions:
    - Scale up when CPU > 80% for 5 minutes
    - Clear cache when hit rate < 50%
    - Restart stuck workers
    - Failover to secondary DB on primary failure
    - Block IPs with suspicious patterns
    - Enable circuit breaker on failing dependencies
    """
    
    def __init__(self):
        self.rules: List[RemediationRule] = []
        self.executions: List[RemediationExecution] = []
        self.action_handlers: Dict[RemediationAction, Callable] = {}
        self._execution_counts: Dict[str, List[datetime]] = {}
        self._setup_default_rules()
        self._setup_action_handlers()
        
    def _setup_default_rules(self):
        """Setup default remediation rules"""
        self.rules = [
            RemediationRule(
                name="auto_scale_high_cpu",
                alert_pattern="cpu_usage_high",
                action=RemediationAction.SCALE_UP,
                parameters={"instances": 2},
                max_executions_per_hour=2
            ),
            RemediationRule(
                name="clear_low_cache_hit",
                alert_pattern="cache_hit_rate_low",
                action=RemediationAction.CLEAR_CACHE,
                parameters={"pattern": "*"},
                max_executions_per_hour=3
            ),
            RemediationRule(
                name="block_attack_ips",
                alert_pattern="waf_blocks_spike",
                action=RemediationAction.THROTTLE_TRAFFIC,
                parameters={"rate_limit": "10/minute"},
                max_executions_per_hour=1
            ),
            RemediationRule(
                name="enable_circuit_breaker_on_errors",
                alert_pattern="error_rate_spike",
                action=RemediationAction.ENABLE_CIRCUIT_BREAKER,
                parameters={"threshold": 0.05, "timeout": 30},
                max_executions_per_hour=2,
                requires_approval=True
            ),
        ]
    
    def _setup_action_handlers(self):
        """Setup action handlers"""
        self.action_handlers = {
            RemediationAction.SCALE_UP: self._handle_scale_up,
            RemediationAction.CLEAR_CACHE: self._handle_clear_cache,
            RemediationAction.RESTART_WORKER: self._handle_restart_worker,
            RemediationAction.FAILOVER_DB: self._handle_failover_db,
            RemediationAction.BLOCK_IP: self._handle_block_ip,
            RemediationAction.ENABLE_CIRCUIT_BREAKER: self._handle_circuit_breaker,
            RemediationAction.THROTTLE_TRAFFIC: self._handle_throttle,
            RemediationAction.NOTIFY_TEAM: self._handle_notify,
        }
    
    async def process_alert(self, alert_name: str, alert_data: Dict[str, Any]):
        """Process an alert and trigger remediation if needed"""
        import re
        
        for rule in self.rules:
            if not rule.enabled:
                continue
            
            if re.search(rule.alert_pattern, alert_name):
                # Check execution limits
                if not self._check_execution_limit(rule):
                    logger.warning(f"Remediation rule {rule.name} exceeded execution limit")
                    continue
                
                # Execute remediation
                await self._execute_remediation(rule, alert_name, alert_data)
    
    def _check_execution_limit(self, rule: RemediationRule) -> bool:
        """Check if rule can execute based on limits"""
        now = datetime.utcnow()
        hour_ago = now - timedelta(hours=1)
        
        if rule.name not in self._execution_counts:
            self._execution_counts[rule.name] = []
        
        # Clean old executions
        self._execution_counts[rule.name] = [
            t for t in self._execution_counts[rule.name] if t > hour_ago
        ]
        
        return len(self._execution_counts[rule.name]) < rule.max_executions_per_hour
    
    async def _execute_remediation(
        self, 
        rule: RemediationRule, 
        triggered_by: str,
        alert_data: Dict[str, Any]
    ):
        """Execute a remediation action"""
        execution_id = f"{rule.name}_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
        
        execution = RemediationExecution(
            id=execution_id,
            rule_name=rule.name,
            action=rule.action,
            triggered_by=triggered_by,
            timestamp=datetime.utcnow(),
            status="pending"
        )
        
        self.executions.append(execution)
        
        if rule.name in self._execution_counts:
            self._execution_counts[rule.name].append(datetime.utcnow())
        
        # Check if approval required
        if rule.requires_approval:
            execution.status = "awaiting_approval"
            logger.info(f"Remediation {execution_id} awaiting approval")
            return
        
        # Execute action
        await self._run_action(execution, rule.parameters)
    
    async def _run_action(self, execution: RemediationExecution, parameters: Dict[str, Any]):
        """Run the remediation action"""
        execution.status = "executing"
        
        handler = self.action_handlers.get(execution.action)
        if not handler:
            execution.status = "failed"
            execution.result = f"No handler for action: {execution.action}"
            logger.error(execution.result)
            return
        
        try:
            result = await handler(parameters)
            execution.status = "completed"
            execution.result = result
            logger.info(f"Remediation {execution.id} completed: {result}")
        except Exception as e:
            execution.status = "failed"
            execution.result = str(e)
            logger.error(f"Remediation {execution.id} failed: {e}")
    
    async def approve_remediation(self, execution_id: str, approved_by: str) -> bool:
        """Approve a pending remediation"""
        for execution in self.executions:
            if execution.id == execution_id and execution.status == "awaiting_approval":
                execution.approved_by = approved_by
                
                # Find rule to get parameters
                for rule in self.rules:
                    if rule.name == execution.rule_name:
                        await self._run_action(execution, rule.parameters)
                        return True
        return False
    
    # Action handlers
    async def _handle_scale_up(self, parameters: Dict[str, Any]) -> str:
        """Scale up infrastructure"""
        instances = parameters.get("instances", 1)
        # Integration with cloud provider would go here
        logger.info(f"Scaling up by {instances} instances")
        return f"Scaled up by {instances} instances"
    
    async def _handle_clear_cache(self, parameters: Dict[str, Any]) -> str:
        """Clear cache"""
        pattern = parameters.get("pattern", "*")
        # Integration with cache would go here
        logger.info(f"Clearing cache with pattern: {pattern}")
        return f"Cache cleared with pattern: {pattern}"
    
    async def _handle_restart_worker(self, parameters: Dict[str, Any]) -> str:
        """Restart worker process"""
        worker_id = parameters.get("worker_id", "unknown")
        logger.info(f"Restarting worker: {worker_id}")
        return f"Worker {worker_id} restarted"
    
    async def _handle_failover_db(self, parameters: Dict[str, Any]) -> str:
        """Failover database"""
        target = parameters.get("target", "secondary")
        logger.info(f"Failing over to {target} database")
        return f"Database failover to {target} completed"
    
    async def _handle_block_ip(self, parameters: Dict[str, Any]) -> str:
        """Block an IP address"""
        ip = parameters.get("ip")
        if not ip:
            raise ValueError("IP address required")
        logger.info(f"Blocking IP: {ip}")
        return f"IP {ip} blocked"
    
    async def _handle_circuit_breaker(self, parameters: Dict[str, Any]) -> str:
        """Enable circuit breaker"""
        threshold = parameters.get("threshold", 0.05)
        timeout = parameters.get("timeout", 30)
        logger.info(f"Enabling circuit breaker: threshold={threshold}, timeout={timeout}s")
        return f"Circuit breaker enabled"
    
    async def _handle_throttle(self, parameters: Dict[str, Any]) -> str:
        """Throttle traffic"""
        rate_limit = parameters.get("rate_limit", "100/minute")
        logger.info(f"Throttling traffic to {rate_limit}")
        return f"Traffic throttled to {rate_limit}"
    
    async def _handle_notify(self, parameters: Dict[str, Any]) -> str:
        """Notify team"""
        message = parameters.get("message", "Alert triggered")
        channel = parameters.get("channel", "slack")
        logger.info(f"Notifying team via {channel}: {message}")
        return f"Notification sent to {channel}"
    
    def add_rule(self, rule: RemediationRule):
        """Add a remediation rule"""
        self.rules.append(rule)
    
    def get_pending_approvals(self) -> List[RemediationExecution]:
        """Get remediations awaiting approval"""
        return [e for e in self.executions if e.status == "awaiting_approval"]
    
    def get_recent_executions(self, hours: int = 24) -> List[RemediationExecution]:
        """Get recent remediation executions"""
        cutoff = datetime.utcnow() - timedelta(hours=hours)
        return [e for e in self.executions if e.timestamp > cutoff]
    
    def get_stats(self) -> Dict[str, Any]:
        """Get remediation statistics"""
        recent = self.get_recent_executions(24)
        return {
            "total_rules": len(self.rules),
            "enabled_rules": sum(1 for r in self.rules if r.enabled),
            "total_executions_24h": len(recent),
            "completed": len([e for e in recent if e.status == "completed"]),
            "failed": len([e for e in recent if e.status == "failed"]),
            "pending_approval": len(self.get_pending_approvals()),
        }


# Global remediation instance
_remediation: Optional[AutomatedRemediation] = None


def get_remediation() -> AutomatedRemediation:
    """Get or create global remediation instance"""
    global _remediation
    if _remediation is None:
        _remediation = AutomatedRemediation()
    return _remediation
