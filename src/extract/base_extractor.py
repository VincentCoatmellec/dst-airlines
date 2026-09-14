""" Base Module for API Extractors
This module defines the BaseExtractor class, 
which serves as a template for all API extractors in the project"""
import logging

import requests
import certifi
from abc import ABC, abstractmethod

from src.config.database import db

# Logging configuration
logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


class BaseExtractor(ABC):
    """ Mother class for all API extractors."""

    def __init__(self):
        self.session = requests.Session()
        self.headers = {}
        self.SessionLocal = db.SessionLocal

    def fetch(self, url: str, params: dict) -> dict:
        """ This method performs a GET request to the specified URL

        Args:
            url: API URL
            params: parameters for the API request

        Returns:
            JSON response from the API

        Raises:
            Exception: If the request fails
        """
        logger.info(f"Requesting data from {url} with params {params}")

        response = self.session.get(
            url,
            headers=self.headers,
            params=params,
            verify=certifi.where())

        if response.status_code == 200:
            logger.info("Request successful!")
            return response.json()
        else:
            logger.error(f"API Error : {response.status_code}")
            raise Exception(
                f"API Error : {response.status_code}\n{response.text}")

    def post(self, url: str, payload: dict) -> dict:
        """ This method performs a POST request with a JSON body to the
        specified URL (some APIs, e.g. Event Registry, require POST for
        search queries instead of GET query params).

        Args:
            url: API URL
            payload: JSON body for the POST request

        Returns:
            JSON response from the API

        Raises:
            Exception: If the request fails
        """
        logger.info(f"Posting data to {url}")

        response = self.session.post(
            url,
            headers=self.headers,
            json=payload,
            verify=certifi.where())

        if response.status_code == 200:
            logger.info("Request successful!")
            return response.json()
        else:
            logger.error(f"API Error : {response.status_code}")
            raise Exception(
                f"API Error : {response.status_code}\n{response.text}")

    @abstractmethod
    def extract(self) -> dict:
        """Abstract method to be implemented in each child class."""
        pass
