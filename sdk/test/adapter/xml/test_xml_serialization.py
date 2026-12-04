# Copyright (c) 2026 the Eclipse BaSyx Authors
#
# This program and the accompanying materials are made available under the terms of the MIT License, available in
# the LICENSE file of this project.
#
# SPDX-License-Identifier: MIT
import io
import os
import unittest

from basyx.aas import model
from basyx.aas.adapter.xml import write_aas_xml_file, xml_serialization
from basyx.aas.examples.data import (
    example_aas,
    example_aas_mandatory_attributes,
    example_aas_missing_attributes,
    example_submodel_template,
)
from lxml import etree

from test._helper.test_helpers import REQUIRE_SCHEMAS

XML_SCHEMA_FILE = os.path.join(os.path.dirname(__file__), "../schemas/aasXMLSchema.xsd")


class XMLSerializationTest(unittest.TestCase):
    def test_serialize_object(self) -> None:
        test_object = model.Property(
            "test_id_short",
            model.datatypes.String,
            category="PARAMETER",
            description=model.MultiLanguageTextType(
                {"en-US": "Germany", "de": "Deutschland"}
            ),
        )
        xml_serialization.property_to_xml(
            test_object, xml_serialization.NS_AAS + "test_object"
        )
        # todo: is this a correct way to test it?

    def test_random_object_serialization(self) -> None:
        aas_identifier = "AAS1"
        submodel_key = (model.Key(model.KeyTypes.SUBMODEL, "SM1"),)
        submodel_identifier = submodel_key[0].get_identifier()
        assert submodel_identifier is not None
        submodel_reference = model.ModelReference(submodel_key, model.Submodel)
        submodel = model.Submodel(submodel_identifier)
        test_aas = model.AssetAdministrationShell(
            model.AssetInformation(global_asset_id="Test"),
            aas_identifier,
            submodel={submodel_reference},
        )

        test_data: model.DictIdentifiableStore[model.Identifiable] = (
            model.DictIdentifiableStore()
        )
        test_data.add(test_aas)
        test_data.add(submodel)

        test_file = io.BytesIO()
        write_aas_xml_file(file=test_file, data=test_data)

    def test_submodel_list_elements_idShort_ok(self) -> None:
        """Verify, that adding SE to a SML does not mess with their idShorts in any serialization"""
        prop1 = model.Property(id_short=None, value_type=model.datatypes.String, value="WithoutIdShort")
        prop2 = model.Property(id_short="exampleIdShort", value_type=model.datatypes.String, value="WithIdShort")
        sml = model.SubmodelElementList(
            id_short="exampleList",
            type_value_list_element=model.Property,
            value_type_list_element=model.datatypes.String,
            value=[prop1, prop2],
        )

        xml1 = xml_serialization.object_to_xml_element(prop1)
        xml2 = xml_serialization.object_to_xml_element(prop2)
        xml_sml = xml_serialization.object_to_xml_element(sml)

        self.assertIsNone(xml1.find(xml_serialization.NS_AAS + "idShort"))
        self.assertEqual("exampleIdShort", xml2.findtext(xml_serialization.NS_AAS + "idShort"))

        sml_items = xml_sml.find(xml_serialization.NS_AAS + "value")
        assert sml_items is not None
        self.assertIsNone(
            sml_items[0].find(xml_serialization.NS_AAS + "idShort")
        )
        self.assertEqual(
            "exampleIdShort",
            sml_items[1].findtext(xml_serialization.NS_AAS + "idShort"),
        )


class XMLSerializationSchemaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not os.path.exists(XML_SCHEMA_FILE):
            if REQUIRE_SCHEMAS:
                raise RuntimeError(
                    f"REQUIRE_SCHEMA_TESTS is set, but the XSD schema does not exist at {XML_SCHEMA_FILE}"
                )
            raise unittest.SkipTest(
                f"XSD schema does not exist at {XML_SCHEMA_FILE}, skipping test"
            )

    def test_random_object_serialization(self) -> None:
        aas_identifier = "AAS1"
        submodel_key = (model.Key(model.KeyTypes.SUBMODEL, "SM1"),)
        submodel_identifier = submodel_key[0].get_identifier()
        assert submodel_identifier is not None
        submodel_reference = model.ModelReference(submodel_key, model.Submodel)
        submodel = model.Submodel(
            submodel_identifier,
            semantic_id=model.ExternalReference(
                (
                    model.Key(
                        model.KeyTypes.GLOBAL_REFERENCE,
                        "http://example.org/TestSemanticId",
                    ),
                )
            ),
        )
        test_aas = model.AssetAdministrationShell(
            model.AssetInformation(global_asset_id="Test"),
            aas_identifier,
            submodel={submodel_reference},
        )
        # serialize object to xml
        test_data: model.DictIdentifiableStore[model.Identifiable] = (
            model.DictIdentifiableStore()
        )
        test_data.add(test_aas)
        test_data.add(submodel)

        test_file = io.BytesIO()
        write_aas_xml_file(file=test_file, data=test_data)

        # load schema
        aas_schema = etree.XMLSchema(file=XML_SCHEMA_FILE)

        # validate serialization against schema
        parser = etree.XMLParser(schema=aas_schema)
        test_file.seek(0)
        etree.parse(test_file, parser=parser)

    def test_full_example_serialization(self) -> None:
        data = example_aas.create_full_example()
        file = io.BytesIO()
        write_aas_xml_file(file=file, data=data)

        # load schema
        aas_schema = etree.XMLSchema(file=XML_SCHEMA_FILE)

        # validate serialization against schema
        parser = etree.XMLParser(schema=aas_schema)
        file.seek(0)
        etree.parse(file, parser=parser)

    def test_submodel_template_serialization(self) -> None:
        data: model.DictIdentifiableStore[model.Identifiable] = (
            model.DictIdentifiableStore()
        )
        data.add(example_submodel_template.create_example_submodel_template())
        file = io.BytesIO()
        write_aas_xml_file(file=file, data=data)

        # load schema
        aas_schema = etree.XMLSchema(file=XML_SCHEMA_FILE)

        # validate serialization against schema
        parser = etree.XMLParser(schema=aas_schema)
        file.seek(0)
        etree.parse(file, parser=parser)

    def test_full_empty_example_serialization(self) -> None:
        data = example_aas_mandatory_attributes.create_full_example()
        file = io.BytesIO()
        write_aas_xml_file(file=file, data=data)

        # load schema
        aas_schema = etree.XMLSchema(file=XML_SCHEMA_FILE)

        # validate serialization against schema
        parser = etree.XMLParser(schema=aas_schema)
        file.seek(0)
        etree.parse(file, parser=parser)

    def test_missing_serialization(self) -> None:
        data = example_aas_missing_attributes.create_full_example()
        file = io.BytesIO()
        write_aas_xml_file(file=file, data=data, pretty_print=True)

        # load schema
        aas_schema = etree.XMLSchema(file=XML_SCHEMA_FILE)

        # validate serialization against schema
        parser = etree.XMLParser(schema=aas_schema)
        file.seek(0)
        etree.parse(file, parser=parser)

    def test_concept_description(self) -> None:
        data: model.DictIdentifiableStore[model.Identifiable] = (
            model.DictIdentifiableStore()
        )
        data.add(example_aas.create_example_concept_description())
        file = io.BytesIO()
        write_aas_xml_file(file=file, data=data)

        # load schema
        aas_schema = etree.XMLSchema(file=XML_SCHEMA_FILE)

        # validate serialization against schema
        parser = etree.XMLParser(schema=aas_schema)
        file.seek(0)
        etree.parse(file, parser=parser)


def _texts(element: etree._Element, path: str) -> list:
    """Texts of the elements at the ``/``-separated path of AAS tags below *element*"""
    return [e.text for e in element.iterfind("/".join(xml_serialization.NS_AAS + tag for tag in path.split("/")))]


def _external_reference(value: str) -> model.ExternalReference:
    return model.ExternalReference((model.Key(model.KeyTypes.GLOBAL_REFERENCE, value),))


class XMLSerializationOrderTest(unittest.TestCase):
    """
    Collections that are unordered according to the specification must be serialized in a canonical order, so that
    serializing the same data always yields the same document, independent of the hash seed.
    """

    VALUES = ["x2", "x1", "x0"]
    SORTED = sorted(VALUES)

    def test_extensions_sorted_by_name_ok(self) -> None:
        submodel = model.Submodel("urn:sm", extension=[model.Extension(v) for v in self.VALUES])
        elm = xml_serialization.submodel_to_xml(submodel)
        self.assertEqual(self.SORTED, _texts(elm, "extensions/extension/name"))

    def test_extension_refers_to_sorted_ok(self) -> None:
        extension = model.Extension("e", refers_to=[
            model.ModelReference((model.Key(model.KeyTypes.SUBMODEL, v),), model.Submodel) for v in self.VALUES])
        elm = xml_serialization.extension_to_xml(extension)
        self.assertEqual(self.SORTED, _texts(elm, "refersTo/reference/keys/key/value"))

    def test_supplemental_semantic_ids_sorted_ok(self) -> None:
        submodel = model.Submodel(
            "urn:sm", supplemental_semantic_id=[_external_reference(v) for v in self.VALUES])
        elm = xml_serialization.submodel_to_xml(submodel)
        self.assertEqual(self.SORTED, _texts(elm, "supplementalSemanticIds/reference/keys/key/value"))

    def test_qualifiers_sorted_by_type_ok(self) -> None:
        submodel = model.Submodel(
            "urn:sm", qualifier=[model.Qualifier(v, model.datatypes.String) for v in self.VALUES])
        elm = xml_serialization.submodel_to_xml(submodel)
        self.assertEqual(self.SORTED, _texts(elm, "qualifiers/qualifier/type"))

    def test_embedded_data_specifications_and_value_list_sorted_ok(self) -> None:
        content = model.DataSpecificationIEC61360(
            model.PreferredNameTypeIEC61360({"en": "name"}),
            value_list={model.ValueReferencePair(v, _external_reference(v)) for v in self.VALUES},
        )
        submodel = model.Submodel("urn:sm", embedded_data_specifications=[
            model.EmbeddedDataSpecification(_external_reference(v), content) for v in self.VALUES])
        elm = xml_serialization.submodel_to_xml(submodel)
        eds = "embeddedDataSpecifications/embeddedDataSpecification/"
        self.assertEqual(self.SORTED, _texts(elm, eds + "dataSpecification/keys/key/value"))
        # all three EmbeddedDataSpecifications share the same content
        self.assertEqual(self.SORTED * 3, _texts(elm, eds + "dataSpecificationContent/dataSpecificationIec61360/"
                                                            "valueList/valueReferencePairs/valueReferencePair/value"))

    def test_lang_string_sets_sorted_by_language_ok(self) -> None:
        prop = model.Property("prop", model.datatypes.String,
                              description=model.MultiLanguageTextType({"fr": "t", "en": "t", "de": "t"}))
        elm = xml_serialization.property_to_xml(prop)
        self.assertEqual(["de", "en", "fr"], _texts(elm, "description/langStringTextType/language"))

    def test_asset_information_specific_asset_ids_sorted_ok(self) -> None:
        info = model.AssetInformation(specific_asset_id=[model.SpecificAssetId(v, "v") for v in self.VALUES])
        elm = xml_serialization.asset_information_to_xml(info)
        self.assertEqual(self.SORTED, _texts(elm, "specificAssetIds/specificAssetId/name"))

    def test_concept_description_is_case_of_sorted_ok(self) -> None:
        cd = model.ConceptDescription("urn:cd", is_case_of={_external_reference(v) for v in self.VALUES})
        elm = xml_serialization.concept_description_to_xml(cd)
        self.assertEqual(self.SORTED, _texts(elm, "isCaseOf/reference/keys/key/value"))

    def test_asset_administration_shell_submodels_sorted_ok(self) -> None:
        aas = model.AssetAdministrationShell(
            model.AssetInformation(global_asset_id="urn:asset"), "urn:aas",
            submodel={model.ModelReference((model.Key(model.KeyTypes.SUBMODEL, v),), model.Submodel)
                      for v in self.VALUES})
        elm = xml_serialization.asset_administration_shell_to_xml(aas)
        self.assertEqual(self.SORTED, _texts(elm, "submodels/reference/keys/key/value"))

    def test_submodel_elements_sorted_by_id_short_ok(self) -> None:
        submodel = model.Submodel("urn:sm", submodel_element=[
            model.SubmodelElementCollection(v, value=[model.Property(p, model.datatypes.String) for p in self.VALUES])
            for v in self.VALUES])
        elm = xml_serialization.submodel_to_xml(submodel)
        smc = "submodelElements/submodelElementCollection/"
        self.assertEqual(self.SORTED, _texts(elm, smc + "idShort"))
        self.assertEqual(self.SORTED * 3, _texts(elm, smc + "value/property/idShort"))

    def test_submodel_element_list_keeps_order_ok(self) -> None:
        # SubmodelElementList.value is ordered according to the specification
        sml = model.SubmodelElementList("sml", model.Property, value=[
            model.Property(None, model.datatypes.String, v) for v in self.VALUES],
            value_type_list_element=model.datatypes.String)
        elm = xml_serialization.submodel_element_list_to_xml(sml)
        self.assertEqual(self.VALUES, _texts(elm, "value/property/value"))

    def test_annotations_sorted_by_id_short_ok(self) -> None:
        are = model.AnnotatedRelationshipElement(
            "are", _external_reference("a"), _external_reference("b"),
            annotation=[model.Property(v, model.datatypes.String) for v in self.VALUES])
        elm = xml_serialization.annotated_relationship_element_to_xml(are)
        self.assertEqual(self.SORTED, _texts(elm, "annotations/property/idShort"))

    def test_operation_variables_sorted_by_id_short_ok(self) -> None:
        operation = model.Operation("op", input_variable=[model.Property(v, model.datatypes.String)
                                                          for v in self.VALUES])
        elm = xml_serialization.operation_to_xml(operation)
        self.assertEqual(self.SORTED, _texts(elm, "inputVariables/operationVariable/value/property/idShort"))

    def test_entity_statements_and_specific_asset_ids_sorted_ok(self) -> None:
        entity = model.Entity(
            "entity", model.EntityType.SELF_MANAGED_ENTITY,
            statement=[model.Property(v, model.datatypes.String) for v in self.VALUES],
            specific_asset_id=[model.SpecificAssetId(v, "v") for v in self.VALUES])
        elm = xml_serialization.entity_to_xml(entity)
        self.assertEqual(self.SORTED, _texts(elm, "statements/property/idShort"))
        self.assertEqual(self.SORTED, _texts(elm, "specificAssetIds/specificAssetId/name"))

    def test_object_store_identifiables_sorted_by_id_ok(self) -> None:
        store: model.DictIdentifiableStore[model.Identifiable] = model.DictIdentifiableStore(
            [model.Submodel(v) for v in self.VALUES])
        elm = xml_serialization.object_store_to_xml_element(store)
        self.assertEqual(self.SORTED, _texts(elm, "submodels/submodel/id"))
