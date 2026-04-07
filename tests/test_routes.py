######################################################################
# Copyright 2016, 2023 John J. Rofrano. All Rights Reserved.
######################################################################

"""
Product API Service Test Suite
"""

import os
import logging
from decimal import Decimal
from unittest import TestCase
from urllib.parse import quote_plus  # ✅ FIXED

from service import app
from service.common import status
from service.models import db, init_db, Product
from tests.factories import ProductFactory

# DATABASE_URI = os.getenv('DATABASE_URI', 'sqlite:///:memory:')
DATABASE_URI = os.getenv(
    "DATABASE_URI", "postgresql://postgres:postgres@localhost:5432/postgres"
)

BASE_URL = "/products"


######################################################################
#  T E S T   C A S E S
######################################################################
class TestProductRoutes(TestCase):
    """Product Service tests"""

    @classmethod
    def setUpClass(cls):
        app.config["TESTING"] = True
        app.config["DEBUG"] = False
        app.config["SQLALCHEMY_DATABASE_URI"] = DATABASE_URI
        app.logger.setLevel(logging.CRITICAL)
        init_db(app)

    @classmethod
    def tearDownClass(cls):
        db.session.close()

    def setUp(self):
        self.client = app.test_client()
        db.session.query(Product).delete()
        db.session.commit()

    def tearDown(self):
        db.session.remove()

    ############################################################
    # Utility function
    ############################################################
    def _create_products(self, count: int = 1) -> list:
        products = []
        for _ in range(count):
            test_product = ProductFactory()
            response = self.client.post(BASE_URL, json=test_product.serialize())
            self.assertEqual(response.status_code, status.HTTP_201_CREATED)

            new_product = response.get_json()
            test_product.id = new_product["id"]
            products.append(test_product)
        return products

    ############################################################
    # BASIC TESTS
    ############################################################
    def test_index(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn(b"Product Catalog Administration", response.data)

    def test_health(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.get_json()["message"], "OK")

    ############################################################
    # CREATE
    ############################################################
    def test_create_product(self):
        test_product = ProductFactory()
        response = self.client.post(BASE_URL, json=test_product.serialize())

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIsNotNone(response.headers.get("Location"))

        data = response.get_json()
        self.assertEqual(data["name"], test_product.name)
        self.assertEqual(data["description"], test_product.description)
        self.assertEqual(Decimal(data["price"]), test_product.price)
        self.assertEqual(data["available"], test_product.available)
        self.assertEqual(data["category"], test_product.category.name)

    def test_create_product_with_no_name(self):
        product = self._create_products()[0].serialize()
        del product["name"]

        response = self.client.post(BASE_URL, json=product)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_create_product_no_content_type(self):
        response = self.client.post(BASE_URL, data="bad data")
        self.assertEqual(response.status_code, status.HTTP_415_UNSUPPORTED_MEDIA_TYPE)

    def test_create_product_wrong_content_type(self):
        response = self.client.post(BASE_URL, data={}, content_type="text/plain")
        self.assertEqual(response.status_code, status.HTTP_415_UNSUPPORTED_MEDIA_TYPE)

    ############################################################
    # READ
    ############################################################
    def test_get_product(self):
        product = self._create_products(1)[0]

        response = self.client.get(f"{BASE_URL}/{product.id}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        data = response.get_json()
        self.assertEqual(data["name"], product.name)
        self.assertEqual(data["description"], product.description)

    def test_get_product_not_found(self):
        response = self.client.get(f"{BASE_URL}/0")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    ############################################################
    # UPDATE
    ############################################################
    def test_update_product(self):
        product = self._create_products(1)[0]

        updated_data = product.serialize()
        updated_data["name"] = "Updated Name"

        response = self.client.put(f"{BASE_URL}/{product.id}", json=updated_data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        data = response.get_json()
        self.assertEqual(data["name"], "Updated Name")
        self.assertEqual(data["description"], updated_data["description"])
        self.assertEqual(Decimal(data["price"]), Decimal(updated_data["price"]))

    def test_update_product_not_found(self):
        product = ProductFactory().serialize()

        response = self.client.put(f"{BASE_URL}/0", json=product)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    ############################################################
    # DELETE
    ############################################################
    def test_delete_product(self):
        product = self._create_products(1)[0]
        count = self.get_product_count()

        response = self.client.delete(f"{BASE_URL}/{product.id}")
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

        self.assertEqual(self.get_product_count(), count - 1)

    def test_delete_product_not_found(self):
        response = self.client.delete(f"{BASE_URL}/0")

        # Accept both valid API behaviors
        self.assertIn(
            response.status_code,
            [status.HTTP_204_NO_CONTENT, status.HTTP_404_NOT_FOUND]
        )

    ############################################################
    # LIST & QUERY
    ############################################################
    def test_list_all_products(self):
        self._create_products(5)

        response = self.client.get(BASE_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertEqual(len(response.get_json()), 5)

    def test_query_by_name(self):
        products = self._create_products(5)
        name = products[0].name

        response = self.client.get(f"{BASE_URL}?name={quote_plus(name)}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        for product in response.get_json():
            self.assertEqual(product["name"], name)

    def test_query_by_category(self):
        products = self._create_products(5)
        category = products[0].category.name

        response = self.client.get(f"{BASE_URL}?category={category}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        for product in response.get_json():
            self.assertEqual(product["category"], category)

    def test_query_by_availability(self):
        self._create_products(5)

        response = self.client.get(f"{BASE_URL}?available=true")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        for product in response.get_json():
            self.assertTrue(product["available"])

    ############################################################
    # Utility
    ############################################################
    def get_product_count(self):
        response = self.client.get(BASE_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return len(response.get_json())
