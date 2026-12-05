# Copyright (c) 2026 the Eclipse BaSyx Authors
#
# This program and the accompanying materials are made available under the terms of the MIT License, available in
# the LICENSE file of this project.
#
# SPDX-License-Identifier: MIT
"""
.. _adapter.yaml:

Module for serializing and deserializing AAS objects to and from YAML.

YAML is not a serialization format of the AAS specification. This module writes the data of the JSON format
(see :mod:`basyx.aas.adapter.json`) as YAML, in the same canonical order, e.g. for files that are edited by hand or
tracked with version control. Other AAS tools may not be able to read these files.

The module needs the optional dependency PyYAML (``pip install basyx-python-sdk[yaml]``).

When reading, plain scalars are read as strings, except ``true`` and ``false`` where the JSON format expects booleans.
So ``value: 5``, ``value: 2024-01-01`` or ``value: yes`` are read as the strings the JSON format contains.
"""
import contextlib
import io
import json
from typing import IO, ContextManager, Set, get_args

import yaml

from basyx.aas import model

from . import _generic
from .json import object_store_to_json, read_aas_json_file_into


class _StringLoader(yaml.SafeLoader):
    """
    A SafeLoader that reads all plain scalars as strings, since the JSON format stores all values as strings
    """


_StringLoader.yaml_implicit_resolvers = {}

_BOOLEANS = {"true": True, "false": False}


def _restore_booleans(data: object, is_level_type: bool = False) -> None:
    """
    Convert the strings ``true`` and ``false`` back to booleans where the JSON format expects booleans: in
    ``orderRelevant`` and in the values of ``levelType``

    :param data: Data read with :class:`_StringLoader`, changed in place
    :param is_level_type: Whether *data* is the value of ``levelType``
    """
    if isinstance(data, list):
        for item in data:
            _restore_booleans(item)
    elif isinstance(data, dict):
        for key, value in data.items():
            if (is_level_type or key == "orderRelevant") and isinstance(value, str) and value in _BOOLEANS:
                data[key] = _BOOLEANS[value]
            else:
                _restore_booleans(value, key == "levelType")


def read_aas_yaml_file_into(
    object_store: model.AbstractObjectStore, file: _generic.PathOrIO, **kwargs
) -> Set[model.Identifier]:
    """
    Read an AAS YAML file into a given ObjectStore. The YAML data is read like the JSON format.

    :param object_store: The :class:`ObjectStore <basyx.aas.model.provider.AbstractObjectStore>` in which the
                         identifiable objects should be stored
    :param file: A filename or file-like object to read the YAML-serialized data from
    :param kwargs: Keyword arguments passed to
                   :meth:`~basyx.aas.adapter.json.json_deserialization.read_aas_json_file_into`, e.g. ``failsafe``
    :raises yaml.YAMLError: The file is not valid YAML
    :raises: The errors of :meth:`~basyx.aas.adapter.json.json_deserialization.read_aas_json_file_into`
    :return: A set of :class:`Identifiers <basyx.aas.model.base.Identifier>` that were added to object_store
    """
    cm: ContextManager[IO]
    if isinstance(file, get_args(_generic.Path)):
        cm = open(file, "rb")  # type: ignore[arg-type]
    else:
        # mypy seems to have issues narrowing the type due to get_args()
        cm = contextlib.nullcontext(file)  # type: ignore[arg-type]
    with cm as fp:
        data = yaml.load(fp, Loader=_StringLoader)
    _restore_booleans(data)
    # shortcut: goes through a JSON string to reuse the JSON decoder, so it needs memory for both;
    # parse the data directly, if large YAML files become a use case
    return read_aas_json_file_into(object_store, io.StringIO(json.dumps(data)), **kwargs)


def read_aas_yaml_file(file: _generic.PathOrIO, failsafe: bool = True, **kwargs) -> model.DictIdentifiableStore:
    """
    A wrapper of :meth:`read_aas_yaml_file_into`, that reads all objects in an empty
    :class:`~basyx.aas.model.provider.DictIdentifiableStore`.

    :param file: A filename or file-like object to read the YAML-serialized data from
    :param failsafe: If ``True``, the document is parsed in a failsafe way: Missing attributes and elements are logged
        instead of causing exceptions. Defect objects are skipped.
    :param kwargs: Keyword arguments passed to :meth:`read_aas_yaml_file_into`
    :return: A :class:`~basyx.aas.model.provider.DictIdentifiableStore` containing all AAS objects from the YAML file
    """
    identifiable_store: model.DictIdentifiableStore = model.DictIdentifiableStore()
    read_aas_yaml_file_into(identifiable_store, file, failsafe=failsafe, **kwargs)
    return identifiable_store


def write_aas_yaml_file(file: _generic.PathOrIO, data: model.AbstractObjectStore, **kwargs) -> None:
    """
    Write a set of AAS objects to a YAML file, with the data and order of the JSON format.

    :param file: A filename or file-like object to write the YAML-serialized data to
    :param data: :class:`ObjectStore <basyx.aas.model.provider.AbstractObjectStore>` which contains different objects of
                 the AAS metamodel which should be serialized to a YAML file
    :param kwargs: Keyword arguments passed to :meth:`~basyx.aas.adapter.json.json_serialization.object_store_to_json`,
                   e.g. ``stripped``
    """
    yaml_string = yaml.safe_dump(json.loads(object_store_to_json(data, **kwargs)), sort_keys=False,
                                 allow_unicode=True)
    cm: ContextManager[IO]
    if isinstance(file, get_args(_generic.Path)):
        cm = open(file, "w", encoding="utf-8")  # type: ignore[arg-type]
    else:
        # mypy seems to have issues narrowing the type due to get_args()
        cm = contextlib.nullcontext(file)  # type: ignore[arg-type]
    with cm as fp:
        # only TextIO has the attribute encoding
        fp.write(yaml_string if hasattr(fp, "encoding") else yaml_string.encode("utf-8"))
