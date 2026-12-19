import importlib
import os
import sys
from typing import Any

__all__ = ["ReferenceLoadError", "load_reference"]


class ReferenceLoadError(Exception):
    def __init__(self, reference: str, reason: str) -> None:
        super().__init__(f"tystio/viewer/loader.py: {reference}: {reason}")
        self.reference = reference
        self.reason = reason


def load_reference(reference: str, *, expected: str) -> Any:
    module_name, separator, attribute_path = reference.partition(":")
    if not separator or not module_name or not attribute_path:
        raise ReferenceLoadError(reference, f"expected {expected}")
    working_directory = os.getcwd()
    if working_directory not in sys.path:
        sys.path.insert(0, working_directory)
    try:
        value: Any = importlib.import_module(module_name)
        for attribute in attribute_path.split("."):
            value = getattr(value, attribute)
    except (ImportError, AttributeError) as error:
        raise ReferenceLoadError(reference, str(error)) from error
    except Exception as error:
        raise ReferenceLoadError(
            reference, f"loading raised {type(error).__name__}: {error}"
        ) from error
    return value
