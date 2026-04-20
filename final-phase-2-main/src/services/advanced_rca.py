import re
from collections import Counter


# 🔬 Advanced RCA Analysis
def advanced_log_analysis(log_data):
    structured = log_data.get("structured", [])

    error_messages = []
    components = []

    for log in structured:
        if log.log_level == "ERROR":
            msg = str(log)
            error_messages.append(msg)

            match = re.search(r"Component=([A-Za-z]+)", msg)
            if match:
                components.append(match.group(1))

    error_count = len(error_messages)
    component_count = Counter(components)

    keywords = ["timeout", "connection", "database", "memory", "failed"]
    pattern_counts = {k: 0 for k in keywords}

    for msg in error_messages:
        for k in keywords:
            if k in msg.lower():
                pattern_counts[k] += 1

    anomaly = error_count > 10

    return {
        "total_errors": error_count,
        "component_distribution": dict(component_count),
        "pattern_analysis": pattern_counts,
        "anomaly_detected": anomaly
    }


# 🤖 Dynamic Fix Generator
def generate_dynamic_fixes(patterns):
    fixes = []

    if patterns.get("timeout", 0) > 0:
        fixes.append("Check server response time and increase timeout settings.")

    if patterns.get("connection", 0) > 0:
        fixes.append("Verify network connectivity and ensure endpoints are reachable.")

    if patterns.get("database", 0) > 0:
        fixes.append("Check database connections, query performance, and connection pool.")

    if patterns.get("memory", 0) > 0:
        fixes.append("Monitor memory usage and increase allocation if required.")

    if patterns.get("failed", 0) > 0:
        fixes.append("Investigate failed operations and check retry mechanisms.")

    if not fixes:
        fixes.append("Perform general system health check and review logs.")

    return fixes