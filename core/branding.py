"""Current public identity; historical technical identifiers remain unchanged."""

PRODUCT_NAME = 'ZarAI'
SIMULATION_NOTICE = 'DEMONSTRATION / SIMULATED — NOT AN OFFICIAL GOVERNMENT DOCUMENT'


def spreadsheet_safe(value):
    """Prevent spreadsheet formula execution without changing numeric values."""
    if isinstance(value, str) and value.lstrip().startswith(('=', '+', '-', '@')):
        return "'" + value
    return value
