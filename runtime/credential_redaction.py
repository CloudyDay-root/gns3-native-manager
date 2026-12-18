import re

REDACTED = "[REDACTED]"

PATTERNS = (
    (
        re.compile(
            r'(?i)(\b(?:access_token|refresh_token|'
            r'auth_token|token|api_key|password|'
            r'client_secret)\s*=\s*)'
            r'[^&\s"\'<>]+'
        ),
        r'\g<1>[REDACTED]'
    ),
    (
        re.compile(
            r'(?i)(\bBearer\s+)'
            r'[A-Za-z0-9._~+/=-]+'
        ),
        r'\g<1>[REDACTED]'
    ),
    (
        re.compile(
            r'\beyJ[A-Za-z0-9_-]+'
            r'\.[A-Za-z0-9_-]+'
            r'\.[A-Za-z0-9_-]+'
        ),
        REDACTED
    ),
    (
        re.compile(
            r'(?i)(\b(?:gns3_session|'
            r'session_token|session_id)\s*=\s*)'
            r'[^;\s"\'<>]+'
        ),
        r'\g<1>[REDACTED]'
    ),
    (
        re.compile(
            r'''(?i)(["'](?:password|token|'''
            r'''access_token|refresh_token|'''
            r'''auth_token|api_key|client_secret)'''
            r'''["']\s*:\s*["'])([^"']*)(["'])'''
        ),
        r'\g<1>[REDACTED]\g<3>'
    ),
)

def redact(value):
    text = str(value)

    for pattern, replacement in PATTERNS:
        text = pattern.sub(replacement, text)

    return text
