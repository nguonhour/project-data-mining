"""Parameterized PostgreSQL analytics query contracts for the RetailInsight API."""

from .queries import QueryContract, by_dimension, date_status, summary

__all__ = ["QueryContract", "by_dimension", "date_status", "summary"]
