"""The strict run (``CONTRACT_STRICT``, set by ``scripts/consumer_contract.py``).

A skip is a failure, and the mediavocab models refuse unknown fields, so a
field that a consumer passes and a change renamed turns a test red.
"""
import os
import typing

import pytest
from pydantic import BaseModel

import mediavocab.models
import mediavocab.text.compare


def _models_in(annotation):
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        yield annotation
    for argument in typing.get_args(annotation):
        yield from _models_in(argument)


def forbid_unknown_fields() -> None:
    """Rebuild each mediavocab model after the models that it embeds."""
    done = set()

    def rebuild(model):
        if model in done or not model.__module__.startswith("mediavocab."):
            return
        done.add(model)
        for field in model.model_fields.values():
            for embedded in _models_in(field.annotation):
                rebuild(embedded)
        model.model_config = {**model.model_config, "extra": "forbid"}
        model.model_rebuild(force=True)

    for module in (mediavocab.models, mediavocab.text.compare):
        for value in vars(module).values():
            if isinstance(value, type) and issubclass(value, BaseModel) and value is not BaseModel:
                rebuild(value)


# At import time: a consumer that embeds a model must see the strict schema.
if os.environ.get("CONTRACT_STRICT"):
    forbid_unknown_fields()


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    if os.environ.get("CONTRACT_STRICT") and report.skipped:
        report.outcome = "failed"
        report.longrepr = f"skipped in a strict run: {report.longrepr}"
    return report
