"""Decode PDF hexadecimal UTF-16 labels without changing the document or its pagination."""
import re
def page_label(value):
    match=re.fullmatch(r'<(FEFF[0-9a-fA-F]+)>',value)
    if match:
        return bytes.fromhex(match.group(1)).decode('utf-16')
    return value
