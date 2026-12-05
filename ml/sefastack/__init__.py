"""SefaStack V1 - a lean pipeline that trains an honest win/loss trade filter.

The package is pure and testable: every stage (validate, split, train, report,
export) is a plain function with no web dependency, so it runs identically from
the command line and from the worker.
"""

__version__ = "1.0.0"
__feature_version__ = "v4"
