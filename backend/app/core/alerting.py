"""
Real-Time Alerting System
Intelligent alerting with anomaly detection
"""
import json
import asyncio
from typing import Dict, List, Optional, Callable, Any
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from enum import Enum
import statistics

from app.core.logging import get_logger
from app.core.config import settings

logger = get_logger(__name__)


class AlertSeverity(Enum):
    """Alert severity levels"""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class AlertChannel(Enum):
    """Alert notification channels"""
    SLACK = "slack"
    EMAIL = "email"
    PAGERDUTY = "pagerduty"
    WEBHOOK = "webhook"
    LOG = "log"


@dataclass
class AlertRule:
    """Alert rule definition"""
    name: str
    metric: str
    condition: str  # >, <, ==, !=, >=, <=
    threshold: float
    duration: int  # seconds the condition must persist
    severity: AlertSeverity
    channels: List[AlertChannel]
    message_template: str
    enabled: bool = True
    cooldown: int = 300  # seconds between alerts
    auto_resolve: bool = True


@dataclass
class Alert:
    """Alert instance"""
    id: str
    rule_name: str
    severity: AlertSeverity
    message: str
    metric_value: float
    threshold: float
    timestamp: datetime = field(default_factory=datetime.utcnow)
    resolved: bool = False
    resolved_at: Optional[datetime] = None
    acknowledged: bool = False
    acknowledged_by: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


class MetricsCollector:
    """Collect and analyze metrics for alerting"""
    
    def __init__(self, window_size: int = 3600):
        self.window_size = window_size  # Keep last hour of data
        self.metrics: Dict[str, List[tuple]] = {}  # metric_name -> [(timestamp, value)]
        self._lock = asyncio.Lock()
        
    async def record(self, metric_name: str, value: float):
        """Record a metric value"""
        async with self._lock:
            if metric_name not in self.metrics:
                self.metrics[metric_name] = []
            
            now = datetime.utcnow()
            self.metrics[metric_name].append((now, value))
            
            # Clean old data
            cutoff = now - timedelta(seconds=self.window_size)
            self.metrics[metric_name] = [
                (t, v) for t, v in self.metrics[metric_name] if t > cutoff
            ]
    
    async def get_current_value(self, metric_name: str) -> Optional[float]:
        """Get most recent value for a metric"""
        async with self._lock:
            if metric_name not in self.metrics or not self.metrics[metric_name]:
                return None
            return self.metrics[metric_name][-1][1]
    
    async def get_average(self, metric_name: str, seconds: int = 300) -> Optional[float]:
        """Get average value over time period"""
        async with self._lock:
            if metric_name not in self.metrics:
                return None
            
            cutoff = datetime.utcnow() - timedelta(seconds=seconds)
            values = [v for t, v in self.metrics[metric_name] if t > cutoff]
            
            if not values:
                return None
            return statistics.mean(values)
    
    async def get_percentile(self, metric_name: str, percentile: float, seconds: int = 300) -> Optional[float]:
        """Get percentile value over time period"""
        async with self._lock:
            if metric_name not in self.metrics:
                return None
            
            cutoff = datetime.utcnow() - timedelta(seconds=seconds)
            values = sorted([v for t, v in self.metrics[metric_name] if t > cutoff])
            
            if not values:
                return None
            
            index = int(len(values) * percentile / 100)
            return values[min(index, len(values) - 1)]
    
    async def check_condition(self, metric_name: str, condition: str, threshold: float, seconds: int = 120) -> bool:
        """Check if condition is met for specified duration"""
        async with self._lock:
            if metric_name not in self.metrics:
                return False
            
            cutoff = datetime.utcnow() - timedelta(seconds=seconds)
            values = [v for t, v in self.metrics[metric_name] if t > cutoff]
            
            if not values:
                return False
            
            avg_value = statistics.mean(values)
            
            if condition == ">":
                return avg_value > threshold
            elif condition == "<":
                return avg_value < threshold
            elif condition == ">=":
                return avg_value >= threshold
            elif condition == "<=":
                return avg_value <= threshold
            elif condition == "==":
                return avg_value == threshold
            elif condition == "!=":
                return avg_value != threshold
            
            return False


class RealTimeAlerting:
    """
    Real-time alerting system with anomaly detection
    
    Alert Types:
    - Error rate spikes
    - Latency degradation
    - Traffic anomalies
    - Security incidents
    - Infrastructure issues
    
    Channels:
    - Slack for immediate response
    - PagerDuty for critical issues
    - Email for summaries
    - Webhook for custom integrations
    """
    
    def __init__(self):
        self.metrics = MetricsCollector()
        self.rules: List[AlertRule] = []
        self.active_alerts: Dict[str, Alert] = {}
        self.alert_history: List[Alert] = []
        self.handlers: Dict[AlertChannel, Callable] = {}
        self._last_alert_time: Dict[str, datetime] = {}
        self._setup_default_rules()
        self._setup_default_handlers()
        
    def _setup_default_rules(self):
        """Setup default alert rules"""
        self.rules = [
            AlertRule(
                name="error_rate_spike",
                metric="error_rate",
                condition=">",
                threshold=0.01,  # 1% error rate
                duration=120,  # 2 minutes
                severity=AlertSeverity.ERROR,
                channels=[AlertChannel.SLACK, AlertChannel.LOG],
                message_template="Error rate is {metric_value:.2%} (threshold: {threshold:.2%})"
            ),
            AlertRule(
                name="high_latency_p95",
                metric="latency_p95",
                condition=">",
                threshold=500,  # 500ms
                duration=300,  # 5 minutes
                severity=AlertSeverity.WARNING,
                channels=[AlertChannel.SLACK, AlertChannel.LOG],
                message_template="P95 latency is {metric_value:.0f}ms (threshold: {threshold:.0f}ms)"
            ),
            AlertRule(
                name="critical_latency_p99",
                metric="latency_p99",
                condition=">",
                threshold=1000,  # 1 second
                duration=180,  # 3 minutes
                severity=AlertSeverity.ERROR,
                channels=[AlertChannel.SLACK, AlertChannel.PAGERDUTY, AlertChannel.LOG],
                message_template="P99 latency is {metric_value:.0f}ms (threshold: {threshold:.0f}ms)"
            ),
            AlertRule(
                name="traffic_anomaly_high",
                metric="requests_per_minute",
                condition=">",
                threshold=10000,  # 10k requests/min
                duration=60,  # 1 minute
                severity=AlertSeverity.WARNING,
                channels=[AlertChannel.SLACK, AlertChannel.LOG],
                message_template="High traffic: {metric_value:.0f} req/min (threshold: {threshold:.0f})"
            ),
            AlertRule(
                name="traffic_anomaly_low",
                metric="requests_per_minute",
                condition="<",
                threshold=10,  # 10 requests/min
                duration=300,  # 5 minutes
                severity=AlertSeverity.WARNING,
                channels=[AlertChannel.SLACK, AlertChannel.LOG],
                message_template="Low traffic detected: {metric_value:.0f} req/min"
            ),
            AlertRule(
                name="waf_blocks_spike",
                metric="waf_blocks_per_minute",
                condition=">",
                threshold=100,  # 100 blocks/min
                duration=120,  # 2 minutes
                severity=AlertSeverity.ERROR,
                channels=[AlertChannel.SLACK, AlertChannel.LOG],
                message_template="WAF blocking {metric_value:.0f} requests/min - possible attack"
            ),
            AlertRule(
                name="db_connection_pool_high",
                metric="db_connections_used_percent",
                condition=">",
                threshold=80,  # 80% pool usage
                duration=180,  # 3 minutes
                severity=AlertSeverity.WARNING,
                channels=[AlertChannel.SLACK, AlertChannel.LOG],
                message_template="DB connection pool at {metric_value:.0f}% capacity"
            ),
            AlertRule(
                name="cache_hit_rate_low",
                metric="cache_hit_rate",
                condition="<",
                threshold=0.5,  # 50% hit rate
                duration=300,  # 5 minutes
                severity=AlertSeverity.WARNING,
                channels=[AlertChannel.SLACK, AlertChannel.LOG],
                message_template="Cache hit rate is {metric_value:.1%} (threshold: {threshold:.1%})"
            ),
        ]
    
    def _setup_default_handlers(self):
        """Setup default alert handlers"""
        self.handlers = {
            AlertChannel.LOG: self._handle_log_alert,
            AlertChannel.SLACK: self._handle_slack_alert,
            AlertChannel.EMAIL: self._handle_email_alert,
            AlertChannel.PAGERDUTY: self._handle_pagerduty_alert,
            AlertChannel.WEBHOOK: self._handle_webhook_alert,
        }
    
    async def record_metric(self, metric_name: str, value: float):
        """Record a metric for alerting"""
        await self.metrics.record(metric_name, value)
    
    async def check_alerts(self):
        """Check all alert rules and trigger if needed"""
        for rule in self.rules:
            if not rule.enabled:
                continue
            
            # Check cooldown
            last_alert = self._last_alert_time.get(rule.name)
            if last_alert and (datetime.utcnow() - last_alert).seconds < rule.cooldown:
                continue
            
            # Check condition
            condition_met = await self.metrics.check_condition(
                rule.metric, rule.condition, rule.threshold, rule.duration
            )
            
            if condition_met:
                # Check if already alerting
                if rule.name in self.active_alerts:
                    continue
                
                # Get current value for message
                current_value = await self.metrics.get_current_value(rule.metric) or 0
                
                # Create and send alert
                await self._trigger_alert(rule, current_value)
            else:
                # Auto-resolve if condition clears
                if rule.auto_resolve and rule.name in self.active_alerts:
                    await self._resolve_alert(rule.name)
    
    async def _trigger_alert(self, rule: AlertRule, metric_value: float):
        """Trigger an alert"""
        alert_id = f"{rule.name}_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
        
        message = rule.message_template.format(
            metric_value=metric_value,
            threshold=rule.threshold
        )
        
        alert = Alert(
            id=alert_id,
            rule_name=rule.name,
            severity=rule.severity,
            message=message,
            metric_value=metric_value,
            threshold=rule.threshold
        )
        
        self.active_alerts[rule.name] = alert
        self.alert_history.append(alert)
        self._last_alert_time[rule.name] = datetime.utcnow()
        
        # Send to all channels
        for channel in rule.channels:
            handler = self.handlers.get(channel)
            if handler:
                try:
                    await handler(alert)
                except Exception as e:
                    logger.error(f"Failed to send alert to {channel}: {e}")
        
        logger.warning(f"Alert triggered: {rule.name} - {message}")
    
    async def _resolve_alert(self, rule_name: str):
        """Resolve an active alert"""
        if rule_name not in self.active_alerts:
            return
        
        alert = self.active_alerts.pop(rule_name)
        alert.resolved = True
        alert.resolved_at = datetime.utcnow()
        
        logger.info(f"Alert resolved: {rule_name}")
    
    async def acknowledge_alert(self, alert_id: str, acknowledged_by: str):
        """Acknowledge an alert"""
        for alert in self.active_alerts.values():
            if alert.id == alert_id:
                alert.acknowledged = True
                alert.acknowledged_by = acknowledged_by
                logger.info(f"Alert {alert_id} acknowledged by {acknowledged_by}")
                return True
        return False
    
    # Alert handlers
    async def _handle_log_alert(self, alert: Alert):
        """Log alert"""
        log_func = {
            AlertSeverity.INFO: logger.info,
            AlertSeverity.WARNING: logger.warning,
            AlertSeverity.ERROR: logger.error,
            AlertSeverity.CRITICAL: logger.critical,
        }.get(alert.severity, logger.warning)
        
        log_func(f"ALERT [{alert.severity.value.upper()}] {alert.rule_name}: {alert.message}")
    
    async def _handle_slack_alert(self, alert: Alert):
        """Send alert to Slack"""
        # Implementation would use Slack webhook
        # For now, just log
        logger.info(f"Would send to Slack: {alert.message}")
    
    async def _handle_email_alert(self, alert: Alert):
        """Send alert via email"""
        logger.info(f"Would send email: {alert.message}")
    
    async def _handle_pagerduty_alert(self, alert: Alert):
        """Send alert to PagerDuty"""
        if alert.severity in [AlertSeverity.ERROR, AlertSeverity.CRITICAL]:
            logger.info(f"Would page on-call: {alert.message}")
    
    async def _handle_webhook_alert(self, alert: Alert):
        """Send alert to custom webhook"""
        logger.info(f"Would send webhook: {alert.message}")
    
    def add_rule(self, rule: AlertRule):
        """Add a custom alert rule"""
        self.rules.append(rule)
    
    def remove_rule(self, rule_name: str) -> bool:
        """Remove an alert rule"""
        for i, rule in enumerate(self.rules):
            if rule.name == rule_name:
                self.rules.pop(i)
                return True
        return False
    
    def get_active_alerts(self) -> List[Alert]:
        """Get all active alerts"""
        return list(self.active_alerts.values())
    
    def get_alert_history(self, hours: int = 24) -> List[Alert]:
        """Get alert history"""
        cutoff = datetime.utcnow() - timedelta(hours=hours)
        return [a for a in self.alert_history if a.timestamp > cutoff]
    
    def get_stats(self) -> Dict[str, Any]:
        """Get alerting statistics"""
        return {
            "total_rules": len(self.rules),
            "enabled_rules": sum(1 for r in self.rules if r.enabled),
            "active_alerts": len(self.active_alerts),
            "total_alerts_24h": len(self.get_alert_history(24)),
            "metrics_tracked": len(self.metrics.metrics),
        }


# Global alerting instance
_alerting: Optional[RealTimeAlerting] = None


def get_alerting() -> RealTimeAlerting:
    """Get or create global alerting instance"""
    global _alerting
    if _alerting is None:
        _alerting = RealTimeAlerting()
    return _alerting


async def record_alert_metric(metric_name: str, value: float):
    """Utility function to record a metric for alerting"""
    await get_alerting().record_metric(metric_name, value)
