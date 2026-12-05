# Copyright (c) 2026 the Eclipse BaSyx Authors
#
# This program and the accompanying materials are made available under the terms of the MIT License, available in
# the LICENSE file of this project.
#
# SPDX-License-Identifier: MIT
import io
import json
import os
import tempfile
import unittest
from typing import IO, Iterable

import yaml
from basyx.aas import model
from basyx.aas.adapter.json import object_store_to_json
from basyx.aas.adapter.yaml import read_aas_yaml_file, read_aas_yaml_file_into, write_aas_yaml_file
from basyx.aas.examples.data import (
    example_aas,
    example_aas_mandatory_attributes,
    example_aas_missing_attributes,
    example_submodel_template,
)
from basyx.aas.examples.data._helper import AASDataChecker

SUBMODEL_YAML = """\
submodels:
- id: urn:sm
  modelType: Submodel
  submodelElements:
  - idShort: {id_short}
    modelType: Property
    valueType: {value_type}
    value: {value}
"""


def _property_value(value_type: str, value: str) -> object:
    store = read_aas_yaml_file(
        io.StringIO(SUBMODEL_YAML.format(id_short="p", value_type=value_type, value=value)), failsafe=False)
    submodel = store.get_item("urn:sm")
    assert isinstance(submodel, model.Submodel)
    prop = submodel.get_referable("p")
    assert isinstance(prop, model.Property)
    return prop.value


class YAMLSerializationDeserializationTest(unittest.TestCase):
    def test_example_serialization_deserialization(self) -> None:
        # test with TextIO and BinaryIO, which should both be supported
        files: Iterable[IO] = (io.StringIO(), io.BytesIO())
        for file in files:
            with self.subTest(file=type(file).__name__):
                write_aas_yaml_file(file, example_aas.create_full_example())
                file.seek(0)
                store = read_aas_yaml_file(file, failsafe=False)
                example_aas.check_full_example(AASDataChecker(raise_immediately=True), store)

    def test_other_examples_serialization_deserialization(self) -> None:
        template_store: model.DictIdentifiableStore[model.Identifiable] = model.DictIdentifiableStore(
            [example_submodel_template.create_example_submodel_template()])
        for module, data in ((example_aas_mandatory_attributes, example_aas_mandatory_attributes.create_full_example()),
                             (example_aas_missing_attributes, example_aas_missing_attributes.create_full_example())):
            with self.subTest(module=module.__name__):
                file = io.StringIO()
                write_aas_yaml_file(file, data)
                file.seek(0)
                module.check_full_example(  # type: ignore[attr-defined]
                    AASDataChecker(raise_immediately=True), read_aas_yaml_file(file, failsafe=False))
        file = io.StringIO()
        write_aas_yaml_file(file, template_store)
        file.seek(0)
        checker = AASDataChecker(raise_immediately=True)
        checker.check_identifiable_store(read_aas_yaml_file(file, failsafe=False), template_store)

    def test_path_serialization_deserialization(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            filename = os.path.join(tmpdir, "data.yaml")
            write_aas_yaml_file(filename, example_aas.create_full_example())
            store: model.DictIdentifiableStore[model.Identifiable] = model.DictIdentifiableStore()
            ids = read_aas_yaml_file_into(store, filename, failsafe=False)
        self.assertEqual({obj.id for obj in store}, ids)
        example_aas.check_full_example(AASDataChecker(raise_immediately=True), store)

    def test_same_data_as_json(self) -> None:
        # YAML holds the same data as JSON, in the same canonical order
        data = example_aas.create_full_example()
        file = io.StringIO()
        write_aas_yaml_file(file, data)
        json_data = json.loads(object_store_to_json(data))
        yaml_data = yaml.safe_load(file.getvalue())
        self.assertEqual(json_data, yaml_data)
        self.assertEqual(list(json_data), list(yaml_data))


class YAMLDeserializationTest(unittest.TestCase):
    def test_plain_scalars_read_as_strings(self) -> None:
        # YAML would turn these into int, date, bool and None, but the AAS JSON format stores them as strings
        for value_type, value in (("xs:int", "5"), ("xs:date", "2024-01-01"), ("xs:boolean", "true"),
                                  ("xs:string", "yes"), ("xs:string", "null"), ("xs:double", "1.5")):
            with self.subTest(value=value):
                self.assertEqual(
                    model.datatypes.from_xsd(value, model.datatypes.XSD_TYPE_CLASSES[value_type]),
                    _property_value(value_type, value))

    def test_booleans_read_as_booleans(self) -> None:
        yaml_data = """\
submodels:
- id: urn:sm
  modelType: Submodel
  submodelElements:
  - idShort: list
    modelType: SubmodelElementList
    orderRelevant: false
    typeValueListElement: Property
    valueTypeListElement: xs:string
"""
        submodel = read_aas_yaml_file(io.StringIO(yaml_data), failsafe=False).get_item("urn:sm")
        assert isinstance(submodel, model.Submodel)
        sml = submodel.get_referable("list")
        assert isinstance(sml, model.SubmodelElementList)
        self.assertFalse(sml.order_relevant)

    def test_failsafe(self) -> None:
        yaml_data = SUBMODEL_YAML.format(id_short="p", value_type="xs:unknown", value="5")
        with self.assertLogs(level="WARNING"):
            store = read_aas_yaml_file(io.StringIO(yaml_data), failsafe=True)
        submodel = store.get_item("urn:sm")
        assert isinstance(submodel, model.Submodel)
        self.assertEqual(0, len(submodel.submodel_element))
        with self.assertRaises(KeyError):
            read_aas_yaml_file(io.StringIO(yaml_data), failsafe=False)
