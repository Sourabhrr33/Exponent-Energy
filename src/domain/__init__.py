"""Domain layer: pure business concepts with no framework dependencies.

Nothing in this package imports Streamlit, pandas, pydantic or the scheduler.
The dependency arrow points *inward*: scheduler, services and UI depend on the
domain; the domain depends on nothing but the standard library.
"""
