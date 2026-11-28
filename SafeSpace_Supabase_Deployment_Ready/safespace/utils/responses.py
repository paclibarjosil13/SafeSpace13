"""Consistent JSON responses and the ApiError exception used for all error paths."""
from flask import jsonify


class ApiError(Exception):
    def __init__(self, status, message, details=None):
        super().__init__(message)
        self.status, self.message, self.details = status, message, details


def ok(data=None, message=None, status=200):
    body = {"success": True}
    if message:
        body["message"] = message
    if data is not None:
        body["data"] = data
    return jsonify(body), status


def fail(status, message, details=None):
    body = {"success": False, "message": message}
    if details:
        body["errors"] = details
    return jsonify(body), status
