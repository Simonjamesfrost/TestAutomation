"""
Converts page routes and titles into valid Java class names and field names.

Examples:
    route_to_class_name("/login")                 → "LoginPage"
    route_to_class_name("/veeva/accounts/list")   → "VeevaAccountsListPage"
    route_to_class_name("/")                      → "HomePage"
    label_to_field_name("First Name")             → "firstName"
    label_to_field_name("[data-testid='submit']") → "submit"
"""

from __future__ import annotations

import re


def route_to_class_name(route: str, title: str = "") -> str:
    """Produce a PascalCase Java class name from a route path."""
    clean = route.strip("/")

    if not clean:
        # Use title for root/home page if available
        clean = title or "Home"

    # Split on / - . _ and capitalise each segment
    segments = re.split(r"[/\-._]+", clean)
    pascal = "".join(s.capitalize() for s in segments if s)

    # Strip any remaining non-alphanumeric characters
    pascal = re.sub(r"[^A-Za-z0-9]", "", pascal)

    # Ensure starts with uppercase letter
    if pascal and pascal[0].isdigit():
        pascal = "Page" + pascal

    return (pascal or "Unknown") + "Page"


def label_to_field_name(label: str) -> str:
    """
    Convert an element label or locator string into a camelCase Java field name.
    Strips selector syntax, splits on non-alphanumeric, camelCases.
    """
    # Strip common CSS selector chars and attribute syntax
    clean = re.sub(r"[\[\]'\"=#.*>~+:()]", " ", label)
    # Remove known prefixes
    clean = re.sub(r"(data-testid|data-qa|aria-label|role)\s*", "", clean, flags=re.IGNORECASE)
    # Split and filter
    parts = [p for p in re.split(r"[^A-Za-z0-9]+", clean) if p]
    if not parts:
        return "element"
    camel = parts[0].lower() + "".join(p.capitalize() for p in parts[1:])
    # Ensure doesn't start with digit
    if camel[0].isdigit():
        camel = "el" + camel
    return camel


def java_filename(class_name: str) -> str:
    return f"{class_name}.java"
