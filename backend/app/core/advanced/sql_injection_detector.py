"""
Advanced SQL Injection Detection

Provides comprehensive SQL injection detection using multiple techniques:
- Pattern matching for common SQLi patterns
- Semantic analysis for SQL structure detection
- Entropy analysis for obfuscated attacks
- Context-aware validation
"""
import re
import hashlib
from dataclasses import dataclass
from enum import Enum
from typing import List, Dict, Set, Optional, Tuple, Any
import math

from app.core.logging import get_logger

logger = get_logger(__name__)


class SQLiSeverity(str, Enum):
    """Severity levels for SQL injection detection."""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


class SQLiCategory(str, Enum):
    """Categories of SQL injection attacks."""
    UNION_BASED = "union_based"
    ERROR_BASED = "error_based"
    BOOLEAN_BLIND = "boolean_blind"
    TIME_BASED = "time_based"
    STACKED_QUERIES = "stacked_queries"
    OUT_OF_BAND = "out_of_band"
    COMMENT_BASED = "comment_based"
    ENCODED = "encoded"
    CONTEXT_BREAKING = "context_breaking"


@dataclass
class SQLiDetectionResult:
    """Result of SQL injection detection."""
    is_suspicious: bool
    severity: SQLiSeverity
    confidence: float  # 0.0 to 1.0
    category: Optional[SQLiCategory]
    matched_patterns: List[str]
    detected_keywords: List[str]
    risk_score: float  # 0.0 to 100.0
    explanation: str
    recommendation: str


class SQLInjectionDetector:
    """
    Advanced SQL injection detector with multiple detection techniques.
    
    Features:
    - Pattern-based detection for known attack signatures
    - Semantic analysis for SQL structure detection
    - Entropy analysis for detecting encoded/obfuscated attacks
    - Context-aware validation
    - Machine learning-ready feature extraction
    """
    
    # Critical patterns - immediate threat
    CRITICAL_PATTERNS: Dict[str, List[str]] = {
        SQLiCategory.UNION_BASED: [
            r"union\s+select",
            r"union\s+all\s+select",
            r"union\s+distinct\s+select",
        ],
        SQLiCategory.STACKED_QUERIES: [
            r";\s*drop\s+",
            r";\s*delete\s+from\s+",
            r";\s*insert\s+into\s+",
            r";\s*update\s+\w+\s+set\s+",
            r";\s*exec\s*\(",
            r";\s*execute\s*\(",
        ],
        SQLiCategory.CONTEXT_BREAKING: [
            r"'\s*or\s*['\"\d]\s*=\s*['\"\d]",
            r"\"\s*or\s*['\"\d]\s*=\s*['\"\d]",
            r"'\s*and\s*['\"\d]\s*=\s*['\"\d]",
            r"\d\s*or\s*\d\s*=\s*\d",
            r"'\s*--",
            r"\"\s*--",
            r"'\s*/\*",
            r"\"\s*/\*",
        ],
    }
    
    # High-risk patterns
    HIGH_PATTERNS: Dict[str, List[str]] = {
        SQLiCategory.ERROR_BASED: [
            r"'\s*and\s*\w+\s*=\s*\w+",
            r"\"\s*and\s*\w+\s*=\s*\w+",
            r"'\s*or\s*\w+\s*=\s*\w+",
            r"\"\s*or\s*\w+\s*=\s*\w+",
            r"'\s*and\s*\d+\s*=\s*\d+",
        ],
        SQLiCategory.TIME_BASED: [
            r"waitfor\s+delay\s*['\"]",
            r"benchmark\s*\(",
            r"pg_sleep\s*\(",
            r"sleep\s*\(\s*\d+",
            r"dbms_pipe\.receive_message",
        ],
        SQLiCategory.BOOLEAN_BLIND: [
            r"and\s*\d+\s*=\s*\d+",
            r"or\s*\d+\s*=\s*\d+",
            r"and\s*\w+\s*like\s*['\"]",
            r"or\s*\w+\s*like\s*['\"]",
        ],
    }
    
    # Medium-risk patterns
    MEDIUM_PATTERNS: Dict[str, List[str]] = {
        SQLiCategory.COMMENT_BASED: [
            r"--\s*$",
            r"/\*.*\*/",
            r"#\s*$",
        ],
        SQLiCategory.ENCODED: [
            r"%27",  # URL encoded '
            r"%22",  # URL encoded "
            r"%3B",  # URL encoded ;
            r"%2D%2D",  # URL encoded --
            r"char\s*\(\s*\d+",
            r"chr\s*\(\s*\d+",
        ],
    }
    
    # SQL keywords that indicate potential injection
    SQL_KEYWORDS: Set[str] = {
        "select", "insert", "update", "delete", "drop", "create", "alter",
        "exec", "execute", "union", "join", "where", "from", "into",
        "values", "table", "database", "schema", "grant", "revoke",
        "truncate", "replace", "merge", "call", "declare", "set",
        "cast", "convert", "substring", "ascii", "char", "chr",
        "waitfor", "delay", "benchmark", "sleep", "pg_sleep",
    }
    
    # Dangerous functions
    DANGEROUS_FUNCTIONS: Set[str] = {
        "load_file", "into outfile", "into dumpfile", "xp_cmdshell",
        "sp_oamethod", "sp_oacreate", "bulk insert", "bcp",
    }
    
    def __init__(self):
        self._compiled_critical: Dict[str, List[re.Pattern]] = {}
        self._compiled_high: Dict[str, List[re.Pattern]] = {}
        self._compiled_medium: Dict[str, List[re.Pattern]] = {}
        self._compile_patterns()
    
    def _compile_patterns(self) -> None:
        """Compile regex patterns for performance."""
        for category, patterns in self.CRITICAL_PATTERNS.items():
            self._compiled_critical[category] = [
                re.compile(p, re.IGNORECASE | re.MULTILINE) for p in patterns
            ]
        
        for category, patterns in self.HIGH_PATTERNS.items():
            self._compiled_high[category] = [
                re.compile(p, re.IGNORECASE | re.MULTILINE) for p in patterns
            ]
        
        for category, patterns in self.MEDIUM_PATTERNS.items():
            self._compiled_medium[category] = [
                re.compile(p, re.IGNORECASE | re.MULTILINE) for p in patterns
            ]
    
    def analyze(self, input_value: str, context: str = "generic") -> SQLiDetectionResult:
        """
        Analyze input for SQL injection patterns.
        
        Args:
            input_value: The input string to analyze
            context: Context of the input (e.g., "search", "id", "email")
            
        Returns:
            SQLiDetectionResult with analysis results
        """
        if not input_value or len(input_value) < 2:
            return SQLiDetectionResult(
                is_suspicious=False,
                severity=SQLiSeverity.NONE,
                confidence=0.0,
                category=None,
                matched_patterns=[],
                detected_keywords=[],
                risk_score=0.0,
                explanation="Input too short to analyze",
                recommendation="No action needed",
            )
        
        # Normalize input for analysis
        normalized = self._normalize_input(input_value)
        
        # Run detection techniques
        pattern_result = self._detect_patterns(normalized)
        semantic_result = self._semantic_analysis(normalized)
        entropy_result = self._entropy_analysis(input_value)
        context_result = self._context_analysis(normalized, context)
        
        # Combine results
        matched_patterns = pattern_result["patterns"]
        detected_keywords = semantic_result["keywords"]
        
        # Calculate risk score
        risk_score = self._calculate_risk_score(
            pattern_result,
            semantic_result,
            entropy_result,
            context_result,
        )
        
        # Determine severity
        severity = self._determine_severity(risk_score, matched_patterns)
        
        # Determine category
        category = self._determine_category(matched_patterns)
        
        # Generate explanation and recommendation
        explanation = self._generate_explanation(
            severity, matched_patterns, detected_keywords, risk_score
        )
        recommendation = self._generate_recommendation(severity, context)
        
        is_suspicious = severity in (SQLiSeverity.CRITICAL, SQLiSeverity.HIGH, SQLiSeverity.MEDIUM)
        
        result = SQLiDetectionResult(
            is_suspicious=is_suspicious,
            severity=severity,
            confidence=min(risk_score / 100.0, 1.0),
            category=category,
            matched_patterns=matched_patterns,
            detected_keywords=detected_keywords,
            risk_score=risk_score,
            explanation=explanation,
            recommendation=recommendation,
        )
        
        if is_suspicious:
            logger.warning(
                "Potential SQL injection detected",
                severity=severity.value,
                risk_score=risk_score,
                category=category.value if category else None,
                context=context,
                input_length=len(input_value),
            )
        
        return result
    
    def _normalize_input(self, input_value: str) -> str:
        """Normalize input for analysis."""
        # URL decode
        import urllib.parse
        try:
            decoded = urllib.parse.unquote(input_value)
            # Double decode for double encoding
            decoded = urllib.parse.unquote(decoded)
        except:
            decoded = input_value
        
        # Lowercase for case-insensitive matching
        normalized = decoded.lower()
        
        # Replace common obfuscations
        replacements = [
            ("/**/", " "),  # Comments to spaces
            ("/*", " "),
            ("*/", " "),
            ("+", " "),     # Plus to space
            ("%20", " "),   # URL space
        ]
        
        for old, new in replacements:
            normalized = normalized.replace(old, new)
        
        return normalized
    
    def _detect_patterns(self, normalized: str) -> Dict[str, Any]:
        """Detect SQL injection patterns."""
        matched_patterns = []
        severity_scores = []
        
        # Check critical patterns
        for category, patterns in self._compiled_critical.items():
            for pattern in patterns:
                if pattern.search(normalized):
                    matched_patterns.append(f"CRITICAL:{category.value}:{pattern.pattern}")
                    severity_scores.append(100)
        
        # Check high patterns
        for category, patterns in self._compiled_high.items():
            for pattern in patterns:
                if pattern.search(normalized):
                    matched_patterns.append(f"HIGH:{category.value}:{pattern.pattern}")
                    severity_scores.append(75)
        
        # Check medium patterns
        for category, patterns in self._compiled_medium.items():
            for pattern in patterns:
                if pattern.search(normalized):
                    matched_patterns.append(f"MEDIUM:{category.value}:{pattern.pattern}")
                    severity_scores.append(50)
        
        return {
            "patterns": matched_patterns,
            "severity_scores": severity_scores,
            "max_severity": max(severity_scores) if severity_scores else 0,
        }
    
    def _semantic_analysis(self, normalized: str) -> Dict[str, Any]:
        """Analyze SQL semantics."""
        found_keywords = []
        
        # Tokenize
        tokens = re.findall(r'\b\w+\b', normalized)
        
        # Check for SQL keywords
        for token in tokens:
            if token in self.SQL_KEYWORDS:
                found_keywords.append(token)
        
        # Check for dangerous functions
        dangerous_found = []
        for func in self.DANGEROUS_FUNCTIONS:
            if func in normalized:
                dangerous_found.append(func)
        
        # Check for SQL structure indicators
        structure_score = 0
        if "select" in normalized and "from" in normalized:
            structure_score += 30
        if "insert" in normalized and "into" in normalized:
            structure_score += 30
        if "update" in normalized and "set" in normalized:
            structure_score += 30
        if "delete" in normalized and "from" in normalized:
            structure_score += 30
        
        return {
            "keywords": found_keywords,
            "dangerous_functions": dangerous_found,
            "structure_score": structure_score,
            "keyword_count": len(found_keywords),
        }
    
    def _entropy_analysis(self, input_value: str) -> Dict[str, Any]:
        """Analyze entropy for obfuscation detection."""
        if len(input_value) < 10:
            return {"entropy": 0, "is_obfuscated": False, "score": 0}
        
        # Calculate Shannon entropy
        entropy = self._calculate_entropy(input_value)
        
        # High entropy may indicate encoding/obfuscation
        is_obfuscated = entropy > 4.5
        
        # Check for common encoding patterns
        encoding_indicators = 0
        if re.search(r'%[0-9a-fA-F]{2}', input_value):
            encoding_indicators += 1
        if re.search(r'\\x[0-9a-fA-F]{2}', input_value):
            encoding_indicators += 1
        if re.search(r'\\u[0-9a-fA-F]{4}', input_value):
            encoding_indicators += 1
        if re.search(r'(?:[A-Za-z0-9+/]{4}){2,}(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?', input_value):
            encoding_indicators += 1
        
        score = 0
        if is_obfuscated:
            score += 20
        score += encoding_indicators * 10
        
        return {
            "entropy": entropy,
            "is_obfuscated": is_obfuscated,
            "encoding_indicators": encoding_indicators,
            "score": score,
        }
    
    def _calculate_entropy(self, s: str) -> float:
        """Calculate Shannon entropy of a string."""
        if not s:
            return 0.0
        
        prob = [float(s.count(c)) / len(s) for c in dict.fromkeys(list(s))]
        entropy = -sum([p * math.log2(p) for p in prob])
        return entropy
    
    def _context_analysis(self, normalized: str, context: str) -> Dict[str, Any]:
        """Analyze input in context."""
        context_risk = 0
        
        # Different contexts have different risk profiles
        if context == "id":
            # IDs should be numeric or UUID-like
            if re.search(r"[^a-zA-Z0-9\-_]", normalized):
                context_risk += 30
        
        elif context == "search":
            # Search can have more variety but still limited
            if len(normalized) > 200:
                context_risk += 10
        
        elif context == "email":
            # Emails have specific format
            if not re.match(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$", normalized):
                context_risk += 20
        
        return {
            "context": context,
            "context_risk": context_risk,
        }
    
    def _calculate_risk_score(
        self,
        pattern_result: Dict,
        semantic_result: Dict,
        entropy_result: Dict,
        context_result: Dict,
    ) -> float:
        """Calculate overall risk score."""
        score = 0.0
        
        # Pattern matches (highest weight)
        score += pattern_result["max_severity"] * 0.4
        
        # Semantic analysis
        score += min(semantic_result["structure_score"], 50) * 0.3
        score += min(semantic_result["keyword_count"] * 10, 30) * 0.1
        
        # Entropy analysis
        score += entropy_result["score"] * 0.1
        
        # Context analysis
        score += context_result["context_risk"] * 0.1
        
        return min(score, 100.0)
    
    def _determine_severity(self, risk_score: float, matched_patterns: List[str]) -> SQLiSeverity:
        """Determine severity from risk score."""
        # Check for critical patterns first
        if any("CRITICAL:" in p for p in matched_patterns):
            return SQLiSeverity.CRITICAL
        
        if risk_score >= 80:
            return SQLiSeverity.CRITICAL
        elif risk_score >= 60:
            return SQLiSeverity.HIGH
        elif risk_score >= 40:
            return SQLiSeverity.MEDIUM
        elif risk_score >= 20:
            return SQLiSeverity.LOW
        else:
            return SQLiSeverity.NONE
    
    def _determine_category(self, matched_patterns: List[str]) -> Optional[SQLiCategory]:
        """Determine attack category from matched patterns."""
        categories = []
        
        for pattern in matched_patterns:
            parts = pattern.split(":")
            if len(parts) >= 2:
                try:
                    category = SQLiCategory(parts[1])
                    categories.append(category)
                except ValueError:
                    pass
        
        # Return most severe category
        priority = [
            SQLiCategory.STACKED_QUERIES,
            SQLiCategory.UNION_BASED,
            SQLiCategory.CONTEXT_BREAKING,
            SQLiCategory.ERROR_BASED,
            SQLiCategory.TIME_BASED,
            SQLiCategory.BOOLEAN_BLIND,
            SQLiCategory.OUT_OF_BAND,
            SQLiCategory.ENCODED,
            SQLiCategory.COMMENT_BASED,
        ]
        
        for cat in priority:
            if cat in categories:
                return cat
        
        return categories[0] if categories else None
    
    def _generate_explanation(
        self,
        severity: SQLiSeverity,
        matched_patterns: List[str],
        detected_keywords: List[str],
        risk_score: float,
    ) -> str:
        """Generate human-readable explanation."""
        if severity == SQLiSeverity.NONE:
            return "No SQL injection patterns detected."
        
        parts = [f"Risk score: {risk_score:.1f}/100"]
        
        if matched_patterns:
            parts.append(f"Matched {len(matched_patterns)} suspicious patterns")
        
        if detected_keywords:
            parts.append(f"Detected SQL keywords: {', '.join(detected_keywords[:5])}")
        
        return "; ".join(parts)
    
    def _generate_recommendation(self, severity: SQLiSeverity, context: str) -> str:
        """Generate security recommendation."""
        recommendations = {
            SQLiSeverity.CRITICAL: "BLOCK: Potential SQL injection attack detected. Block request and alert security team.",
            SQLiSeverity.HIGH: "REVIEW: Suspicious input detected. Require additional verification or CAPTCHA.",
            SQLiSeverity.MEDIUM: "MONITOR: Unusual input patterns. Log for analysis and consider rate limiting.",
            SQLiSeverity.LOW: "LOG: Minor anomalies detected. Include in security logs.",
            SQLiSeverity.NONE: "ALLOW: No action needed.",
        }
        
        return recommendations.get(severity, "Review input manually.")
    
    def sanitize(self, input_value: str, context: str = "generic") -> str:
        """
        Sanitize input by removing dangerous patterns.
        
        Note: This is a last resort. Use parameterized queries instead.
        """
        result = input_value
        
        # Remove SQL comments
        result = re.sub(r"/\*.*?\*/", "", result, flags=re.DOTALL)
        result = re.sub(r"--.*?$", "", result, flags=re.MULTILINE)
        result = re.sub(r"#.*?$", "", result, flags=re.MULTILINE)
        
        # Escape single quotes (but this is dangerous - use parameterized queries!)
        # result = result.replace("'", "''")
        
        # Remove dangerous keywords (aggressive)
        for keyword in self.SQL_KEYWORDS:
            result = re.sub(rf"\b{keyword}\b", "", result, flags=re.IGNORECASE)
        
        # Remove null bytes
        result = result.replace("\x00", "")
        
        # Remove control characters
        result = "".join(char for char in result if ord(char) >= 32 or char in "\t\n\r")
        
        return result.strip()


# Global instance
sqli_detector = SQLInjectionDetector()
